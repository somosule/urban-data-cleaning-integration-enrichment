"""Phase 2: clean the 311 data. Owner: Patrick (P2).

Public functions (see docs/data_contract.md):
    drop_unused_columns(df)        drop the 8 unused columns (20 to 12)
    drop_information_requests(df)  drop Information Requests (518,841 to 233,365 rows)
    standardize_columns(df)        snake_case column names
    normalize_complaint_types(df)  complaint_type from service_type; flag Service Not Needed
    clean_coordinates(df)          invalid, zero, swapped and outside-city points become missing
    clean_addresses(df)            the '-' placeholder becomes missing
    clean_zip_codes(df)            5-digit text; non-191 codes become missing
    add_district(df)               spatial join to council districts
    deduplicate(df)                same complaint_type, address and Eastern-time day; keep earliest
    flag_close_outliers(df)        auto_closed and close_outlier flags (IQR rule)
    handle_missing(df)             per-column strategy; writes missing_values_311.csv
    add_date_columns(df)           Eastern time, days_to_close, month, weekday, hour
    run()                          run the stage and save CLEAN_311
"""

from pathlib import Path
import re

import numpy as np
import pandas as pd

try:
    import geopandas as gpd
except ImportError:
    gpd = None

from .config import (
    ACQ_311,
    CLEAN_311,
    CITY_LIMITS,
    COUNCIL_DISTRICTS,
    LOCAL_TZ,
    PHILLY_ZIP_PREFIX,
    TABLES,
)
from .utils import log_shape, stage_timer


_UNUSED_COLUMNS = {
    "objectid",
    "subject",
    "service_code",
    "service_notice",
    "updated_datetime",
    "expected_datetime",
    "media_url",
    "gdb_geomattr_data",
}


def _snake_case(name):
    name = str(name).strip()
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    name = re.sub(r"[^0-9A-Za-z]+", "_", name)
    return name.strip("_").lower()


def _to_numeric(series):
    return pd.to_numeric(series.astype("string").str.strip().str.replace(",", "", regex=False), errors="coerce")


def _copy(df):
    return df.copy()


def drop_unused_columns(df):
    """Drop the 8 unused columns (20 to 12)."""
    result = _copy(df)
    keep = [column for column in result.columns if _snake_case(column) not in _UNUSED_COLUMNS]
    return result.loc[:, keep]


def drop_information_requests(df):
    """Drop Information Requests (518,841 to 233,365 rows)."""
    result = _copy(df)
    if "service_name" not in result.columns:
        return result
    service_name = result["service_name"].astype("string").str.strip()
    return result.loc[~service_name.str.casefold().eq("information request")].copy()


def standardize_columns(df):
    """Snake_case column names."""
    result = _copy(df)
    result.columns = [_snake_case(column) for column in result.columns]
    return result


def normalize_complaint_types(df):
    """Complaint_type from service_type; flag Service Not Needed."""
    result = _copy(df)
    if "service_type" in result.columns:
        complaint = result["service_type"].astype("string").str.strip()
        result["complaint_type"] = complaint
    elif "complaint_type" not in result.columns:
        result["complaint_type"] = pd.NA
    else:
        result["complaint_type"] = result["complaint_type"].astype("string").str.strip()

    if "service_type" in result.columns:
        result = result.drop(columns=["service_type"])

    complaint = result["complaint_type"].astype("string").str.strip().str.casefold()
    result["is_service_not_needed"] = complaint.eq("service not needed").fillna(False).astype(bool)
    return result


def clean_coordinates(df):
    """Invalid, zero, swapped and outside-city points become missing."""
    result = _copy(df)
    for column in ("lat", "lon"):
        if column not in result.columns:
            result[column] = np.nan
        result[column] = _to_numeric(result[column])

    lat = result["lat"]
    lon = result["lon"]

    missing = lat.isna() | lon.isna()
    zero = lat.eq(0) | lon.eq(0)
    swapped = lat.lt(20) & lon.gt(20)
    invalid = missing | zero | swapped

    valid_mask = ~invalid
    valid_mask &= lat.between(39.0, 41.5, inclusive="both") & lon.between(-76.5, -73.5, inclusive="both")

    if gpd is not None and CITY_LIMITS.exists():
        try:
            city = gpd.read_file(CITY_LIMITS)
            city = city.to_crs("EPSG:4326")
            points = gpd.GeoDataFrame(
                geometry=gpd.points_from_xy(
                    result.loc[valid_mask, "lon"],
                    result.loc[valid_mask, "lat"],
                ),
                index=result.loc[valid_mask].index,
                crs="EPSG:4326",
            )
            if len(points):
                inside = gpd.sjoin(points, city[["geometry"]], how="left", predicate="within")
                valid_mask.loc[inside.index] &= inside["index_right"].notna().to_numpy()
        except (OSError, ValueError, RuntimeError):
            valid_mask &= lat.between(39.86, 40.14, inclusive="both") & lon.between(-75.28, -74.95, inclusive="both")
    else:
        valid_mask &= lat.between(39.86, 40.14, inclusive="both") & lon.between(-75.28, -74.95, inclusive="both")

    result.loc[~valid_mask, ["lat", "lon"]] = np.nan
    result["has_location"] = valid_mask
    return result


def clean_addresses(df):
    """The '-' placeholder becomes missing."""
    result = _copy(df)
    if "address" not in result.columns:
        result["address"] = pd.NA
        return result

    address = result["address"].astype("string").str.strip()
    address = address.replace({"": pd.NA, "-": pd.NA, "nan": pd.NA})
    result["address"] = address
    return result


def clean_zip_codes(df):
    """5-digit text; non-191 codes become missing."""
    result = _copy(df)
    if "zipcode" not in result.columns:
        result["zipcode"] = pd.NA
        return result

    zipcode = result["zipcode"].astype("string").str.strip()
    zipcode = zipcode.str.replace(r"\.0$", "", regex=True)
    zipcode = zipcode.str.extract(r"^(\d{5})(?:-\d{4})?$", expand=False)
    invalid = zipcode.isna() | ~zipcode.str.startswith(PHILLY_ZIP_PREFIX)
    zipcode = zipcode.mask(invalid)
    result["zipcode"] = zipcode
    return result


def add_district(df):
    """Spatial join to council districts."""
    result = _copy(df)
    if "district" not in result.columns:
        result["district"] = pd.NA

    if gpd is None or not COUNCIL_DISTRICTS.exists():
        return result

    try:
        districts = gpd.read_file(COUNCIL_DISTRICTS).to_crs("EPSG:4326")
        district_column = next(
            (column for column in districts.columns if _snake_case(column) == "district"),
            None,
        )
        if district_column is None:
            district_column = next(
                (column for column in districts.columns if "district" in _snake_case(column)),
                None,
            )
        if district_column is None:
            district_column = "geometry"

        lat = _to_numeric(result["lat"]) if "lat" in result.columns else pd.Series(np.nan, index=result.index)
        lon = _to_numeric(result["lon"]) if "lon" in result.columns else pd.Series(np.nan, index=result.index)
        valid = lat.notna() & lon.notna()
        if not valid.any():
            return result

        points = gpd.GeoDataFrame(
            {"_row": result.index[valid].to_numpy()},
            geometry=gpd.points_from_xy(lon.loc[valid], lat.loc[valid]),
            crs="EPSG:4326",
        )
        joined = gpd.sjoin(points, districts[["geometry", district_column]], how="left", predicate="within")
        values = joined.drop_duplicates("_row").set_index("_row")[district_column]
        for row_id, district in values.items():
            if pd.notna(district):
                result.loc[row_id, "district"] = district
    except (OSError, ValueError, RuntimeError, KeyError):
        return result

    return result


def deduplicate(df):
    """Same complaint_type, address and Eastern-time day; keep earliest."""
    result = _copy(df)
    if "requested_datetime" not in result.columns:
        return result

    requested = pd.to_datetime(result["requested_datetime"], errors="coerce", utc=True)
    requested_eastern = requested.dt.tz_convert(LOCAL_TZ)
    complaint = (
        result["complaint_type"].astype("string").str.strip().str.casefold()
        if "complaint_type" in result.columns
        else pd.Series(pd.NA, index=result.index, dtype="string")
    )
    address = (
        result["address"].astype("string").str.strip().str.casefold()
        if "address" in result.columns
        else pd.Series(pd.NA, index=result.index, dtype="string")
    )

    day = requested_eastern.dt.date
    keys = pd.DataFrame({
        "_complaint": complaint,
        "_address": address,
        "_day": day,
        "_requested": requested,
        "_order": np.arange(len(result)),
    }, index=result.index)
    keys = keys[
        keys["_complaint"].notna()
        & keys["_address"].notna()
        & keys["_day"].notna()
        & keys["_requested"].notna()
    ]
    keep = keys.sort_values(["_requested", "_order"]).drop_duplicates(
        ["_complaint", "_address", "_day"],
        keep="first",
    ).index
    missing_key = result.index.difference(keys.index)
    keep_index = result.index[result.index.isin(set(keep).union(set(missing_key)))]
    return result.loc[keep_index].copy()


def flag_close_outliers(df):
    """Auto_closed and close_outlier flags (IQR rule)."""
    result = _copy(df)
    requested = pd.to_datetime(result["requested_datetime"], errors="coerce", utc=True) if "requested_datetime" in result.columns else pd.Series(pd.NaT, index=result.index)
    closed = pd.to_datetime(result["closed_datetime"], errors="coerce", utc=True) if "closed_datetime" in result.columns else pd.Series(pd.NaT, index=result.index)
    seconds = (closed - requested).dt.total_seconds()

    result["auto_closed"] = seconds.between(-60, 60, inclusive="both")
    valid_close = seconds.dropna()
    if len(valid_close):
        q1 = valid_close.quantile(0.25)
        q3 = valid_close.quantile(0.75)
        threshold = q3 + 3 * (q3 - q1)
        result["close_outlier"] = seconds.gt(threshold)
    else:
        result["close_outlier"] = False
    result["close_outlier"] = result["close_outlier"].fillna(False).astype(bool)
    result["auto_closed"] = result["auto_closed"].fillna(False).astype(bool)
    return result


def handle_missing(df):
    """Per-column strategy; writes missing_values_311.csv."""
    result = _copy(df)

    strategies = {
        "status": "fill: Unknown",
        "status_notes": "fill: Unknown",
        "service_name": "fill: Unknown",
        "agency_responsible": "fill: Unknown",
        "complaint_type": "fill: Unknown",
        "address": "preserve missing",
        "zipcode": "preserve missing",
        "lat": "preserve missing",
        "lon": "preserve missing",
        "district": "derive spatially; preserve missing",
        "closed_datetime": "preserve missing for open requests",
        "requested_datetime": "preserve missing",
    }

    missing_rows = []
    for column in result.columns:
        missing_count = int(result[column].isna().sum())
        missing_pct = 100 * missing_count / len(result) if len(result) else 0.0
        missing_rows.append({
            "column": column,
            "missing_count": missing_count,
            "missing_pct": round(missing_pct, 2),
            "strategy": strategies.get(column, "preserve missing"),
        })

    TABLES.mkdir(parents=True, exist_ok=True)
    missing_path = TABLES / "missing_values_311.csv"
    pd.DataFrame(missing_rows).to_csv(missing_path, index=False)

    for column in ("status", "status_notes", "service_name", "agency_responsible", "complaint_type"):
        if column in result.columns:
            result[column] = result[column].astype("string").str.strip().fillna("Unknown")

    if "address" in result.columns:
        result["address"] = result["address"].astype("string").str.strip().replace({"": pd.NA, "-": pd.NA})

    if "zipcode" in result.columns:
        result["zipcode"] = result["zipcode"].astype("string")
    if "lat" in result.columns:
        result["lat"] = _to_numeric(result["lat"])
    if "lon" in result.columns:
        result["lon"] = _to_numeric(result["lon"])

    if {"lat", "lon", "has_location"}.issubset(result.columns):
        result["has_location"] = result["lat"].notna() & result["lon"].notna()

    return result


def add_date_columns(df):
    """Eastern time, days_to_close, month, weekday, hour."""
    result = _copy(df)

    requested = pd.Series(pd.NaT, index=result.index, dtype="datetime64[ns, UTC]")
    closed = pd.Series(pd.NaT, index=result.index, dtype="datetime64[ns, UTC]")
    if "requested_datetime" in result.columns:
        requested = pd.to_datetime(result["requested_datetime"], errors="coerce", utc=True)
    if "closed_datetime" in result.columns:
        closed = pd.to_datetime(result["closed_datetime"], errors="coerce", utc=True)

    requested_eastern = requested.dt.tz_convert(LOCAL_TZ)
    closed_eastern = closed.dt.tz_convert(LOCAL_TZ)
    result["requested_datetime"] = requested_eastern
    result["closed_datetime"] = closed_eastern
    result["days_to_close"] = (closed - requested).dt.total_seconds().div(86400)
    result["month"] = requested_eastern.dt.month_name()
    result["weekday"] = requested_eastern.dt.day_name()
    result["hour"] = requested_eastern.dt.hour
    return result


def run():
    """Run the stage and save CLEAN_311."""
    with stage_timer("clean_311"):
        if ACQ_311.exists():
            df = pd.read_pickle(ACQ_311)
        else:
            raw_311 = Path(__file__).resolve().parents[1] / "data" / "raw" / "311_requests_2025.csv.gz"
            df = pd.read_csv(raw_311, compression="gzip", dtype=str)

        df = log_shape(df, "311", "acquired")
        df = log_shape(drop_unused_columns(df), "311", "drop_unused")
        df = drop_unused_columns(df)
        df = log_shape(df, "311", "unused_columns_removed")

        df = log_shape(drop_information_requests(df), "311", "drop_information_requests")
        df = drop_information_requests(df)
        df = log_shape(df, "311", "information_requests_removed")

        df = standardize_columns(df)
        df = log_shape(df, "311", "standardize_columns")
        df = normalize_complaint_types(df)
        df = log_shape(df, "311", "normalize_complaint_types")
        df = clean_coordinates(df)
        df = log_shape(df, "311", "clean_coordinates")
        df = clean_addresses(df)
        df = log_shape(df, "311", "clean_addresses")
        df = clean_zip_codes(df)
        df = log_shape(df, "311", "clean_zip_codes")
        df = add_district(df)
        df = log_shape(df, "311", "add_district")
        df = deduplicate(df)
        df = log_shape(df, "311", "deduplicate")
        df = flag_close_outliers(df)
        df = log_shape(df, "311", "flag_close_outliers")
        df = handle_missing(df)
        df = log_shape(df, "311", "handle_missing")
        df = add_date_columns(df)
        df = log_shape(df, "311", "add_date_columns")

        output_columns = [
            "service_request_id",
            "complaint_type",
            "service_name",
            "agency_responsible",
            "status",
            "status_notes",
            "requested_datetime",
            "closed_datetime",
            "days_to_close",
            "month",
            "weekday",
            "hour",
            "address",
            "zipcode",
            "lat",
            "lon",
            "district",
            "has_location",
            "is_service_not_needed",
            "auto_closed",
            "close_outlier",
        ]
        existing_columns = [column for column in output_columns if column in df.columns]
        df = df.loc[:, existing_columns]

        CLEAN_311.parent.mkdir(parents=True, exist_ok=True)
        df.to_pickle(CLEAN_311)
        log_shape(df, "311", "final")


if __name__ == "__main__":
    run()
