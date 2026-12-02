"""Phase 2: clean the 311 data. Owner: Patrick (P2).

Public functions (see docs/data_contract.md):
    drop_unused_columns(df)        drop the 8 unused columns (20 to 12)
    drop_information_requests(df)  drop Information Requests (518,841 to 233,365 rows)
    standardize_columns(df)        snake_case column names
    normalize_complaint_types(df)  complaint_type from service_type; flag Service Not Needed
    clean_coordinates(df)          invalid, zero, swapped and outside-city points become missing
    clean_addresses(df)            the '-' placeholder becomes missing
    clean_zip_codes(df)            5-digit text; non-191 codes become missing
    add_district(df)               spatial join to ZIP codes, council districts and neighbourhoods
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
    BOUNDARY_COLUMN_RENAMES,
    CLEAN_311,
    CITY_LIMITS,
    COUNCIL_DISTRICTS,
    LOCAL_TZ,
    NEIGHBORHOODS,
    PHILLY_ZIP_PREFIX,
    TABLES,
    ZIP_BOUNDARIES,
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

    if gpd is None:
        raise ImportError("geopandas is required to validate 311 coordinates against City Limits")
    if not CITY_LIMITS.exists():
        raise FileNotFoundError(f"City Limits boundary not found: {CITY_LIMITS}")

    city = gpd.read_file(CITY_LIMITS).to_crs("EPSG:4326")
    candidate_positions = np.flatnonzero(~invalid)
    valid_mask = pd.Series(False, index=result.index, dtype=bool)
    if len(candidate_positions):
        points = gpd.GeoDataFrame(
            {"_row": candidate_positions},
            geometry=gpd.points_from_xy(lon.iloc[candidate_positions], lat.iloc[candidate_positions]),
            crs="EPSG:4326",
        )
        inside = gpd.sjoin(points, city[["geometry"]], how="left", predicate="within")
        inside_positions = inside.loc[inside["index_right"].notna(), "_row"].to_numpy(dtype=int)
        valid_mask.iloc[inside_positions] = True

    result.loc[~valid_mask, ["lat", "lon"]] = np.nan
    result["has_location"] = valid_mask.to_numpy()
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
    if "zipcode" in result.columns:
        zipcode = result.pop("zipcode")
    elif "zipcode_typed" in result.columns:
        zipcode = result["zipcode_typed"]
    else:
        zipcode = pd.Series(pd.NA, index=result.index, dtype="string")

    zipcode = zipcode.astype("string").str.strip()
    zipcode = zipcode.str.replace(r"\.0$", "", regex=True)
    zipcode = zipcode.str.extract(r"^(\d{5})(?:-\d{4})?$", expand=False)
    invalid = zipcode.isna() | ~zipcode.str.startswith(PHILLY_ZIP_PREFIX)
    result["zipcode_typed"] = zipcode.mask(invalid)
    return result


def _read_boundary(path):
    if gpd is None:
        raise ImportError("geopandas is required for 311 spatial joins")
    if not path.exists():
        raise FileNotFoundError(f"Boundary file not found: {path}")
    return gpd.read_file(path).rename(columns=BOUNDARY_COLUMN_RENAMES).to_crs("EPSG:4326")


def _join_boundary(points, boundary, value_column):
    if value_column not in boundary.columns:
        raise ValueError(f"Boundary is missing required column {value_column!r}")
    joined = gpd.sjoin(
        points[["_row", "geometry"]],
        boundary[[value_column, "geometry"]],
        how="left",
        predicate="within",
    )
    return joined.drop_duplicates("_row").set_index("_row")[value_column]


def add_district(df):
    """Assign ZIP codes, council districts and neighbourhoods by location (D04, D16, C1).

    Points in no polygon keep a missing value: flagged, never guessed (C6).
    """
    result = _copy(df)
    zip_boundaries = _read_boundary(ZIP_BOUNDARIES)
    district_boundaries = _read_boundary(COUNCIL_DISTRICTS)
    neighborhood_boundaries = _read_boundary(NEIGHBORHOODS)

    lat = _to_numeric(result["lat"]) if "lat" in result.columns else pd.Series(np.nan, index=result.index)
    lon = _to_numeric(result["lon"]) if "lon" in result.columns else pd.Series(np.nan, index=result.index)
    valid = lat.notna() & lon.notna()

    positions = np.flatnonzero(valid.to_numpy())
    points = gpd.GeoDataFrame(
        {"_row": positions},
        geometry=gpd.points_from_xy(lon.iloc[positions], lat.iloc[positions]),
        crs="EPSG:4326",
    )

    if len(points):
        zip_values = _join_boundary(points, zip_boundaries, "zipcode")
        district_values = _join_boundary(points, district_boundaries, "district")
        neighborhood_values = _join_boundary(points, neighborhood_boundaries, "neighborhood")
        zip_values = zip_values.astype("string")
        neighborhood_values = neighborhood_values.astype("string")
    else:
        zip_values = pd.Series(dtype="object")
        district_values = pd.Series(dtype="object")
        neighborhood_values = pd.Series(dtype="object")

    positions_index = pd.Series(np.arange(len(result)))
    result["zipcode"] = positions_index.map(zip_values).to_numpy()
    result["district"] = positions_index.map(district_values).to_numpy()
    result["neighborhood"] = positions_index.map(neighborhood_values).to_numpy()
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

    result["auto_closed"] = seconds.between(0, 60, inclusive="both")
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
        "status": "preserve missing",
        "status_notes": "fill: No note",
        "service_name": "preserve missing",
        "agency_responsible": "preserve missing",
        "complaint_type": "preserve missing",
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

    for column in ("status", "service_name", "agency_responsible", "complaint_type"):
        if column in result.columns:
            result[column] = result[column].astype("string").str.strip().replace("", pd.NA)

    if "status_notes" in result.columns:
        result["status_notes"] = (
            result["status_notes"].astype("string").str.strip().replace("", pd.NA).fillna("No note")
        )

    if "address" in result.columns:
        result["address"] = result["address"].astype("string").str.strip().replace({"": pd.NA, "-": pd.NA})

    if "zipcode_typed" in result.columns:
        result["zipcode_typed"] = result["zipcode_typed"].astype("string")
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
        df = drop_unused_columns(df)
        df = log_shape(df, "311", "drop_unused_columns")

        df = drop_information_requests(df)
        df = log_shape(df, "311", "drop_information_requests")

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
            "zipcode_typed",
            "lat",
            "lon",
            "district",
            "neighborhood",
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
