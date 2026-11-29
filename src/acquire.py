"""Phase 1: load the raw data and document it. Owner: Sarah (S4).

Public functions (see docs/data_contract.md):
    load_311()                 read the 311 snapshot as text (dtype=str)
    check_311_columns(df)      compare with the brief's 18 columns (D02)
    load_yelp_business()       Philadelphia businesses: point inside the City Limits boundary (D01)
    load_yelp_reviews(ids)     stream the review file in chunks, keep Philadelphia (D14)
    write_checksums()          SHA-256 and row counts of the input files
    write_dataset_summary()    sizes, formats, rows, columns, sources, dates
    write_schema_tables()      per-file schemas and the 311 vs Yelp comparison
    run()                      run the stage

Run on its own with:  python -m src.acquire
Outputs (data/processed is never committed; results/tables is):
    data/processed/311_acquired.pkl
    data/processed/yelp_business_philly.pkl
    data/processed/yelp_reviews_philly.parquet
    results/tables/column_check_311.csv
    results/tables/data_checksums.csv
    results/tables/dataset_summary.csv
    results/tables/schema_311.csv, schema_yelp_business.csv, schema_yelp_reviews.csv
    results/tables/schema_comparison.csv
    results/tables/study_area_check.csv
Nothing written to results/tables contains review text, user IDs, business
names or addresses: the schema tables hold column-level counts only.
"""
import hashlib

import geopandas as gpd
import pandas as pd

from src import config
from src.utils import log_shape, stage_timer

# Columns kept from the review file (the contract's ACQ_REVIEWS columns).
REVIEW_COLUMNS = ["review_id", "user_id", "business_id", "stars", "useful",
                  "funny", "cool", "text", "date"]

# Extra 311 columns not in the brief, and what we do with them (D02).
EXTRA_311_NOTES = {
    "service_type": "Not in the brief. Kept: used as the complaint type because subject is empty.",
    "gdb_geomattr_data": "Not in the brief. 100% empty; dropped in clean_311 (P2).",
}

# Row counts of the raw Yelp files, recorded while loading and used by the summary table.
_ROW_COUNTS = {}


# ---------------------------------------------------------------- 311

def load_311(path=None):
    """Read the 311 snapshot with every column as text, so nothing is changed on load.

    Cleaning (types, dates, ZIPs) happens in clean_311. Empty cells stay NaN.
    """
    path = path or config.RAW_311
    df = pd.read_csv(path, dtype=str, compression="infer")
    return log_shape(df, "311", "loaded")


def check_311_columns(df, out_path=None):
    """Compare the file's columns with the brief's 18 expected columns (D02).

    Writes one row per column: whether it is expected by the brief, present in
    the file, its position in each, and how much of it is empty.
    Returns the table.
    """
    out_path = out_path or (config.TABLES / "column_check_311.csv")
    expected = config.EXPECTED_311_COLUMNS
    actual = list(df.columns)
    rows = []
    for col in expected + [c for c in actual if c not in expected]:
        in_brief = col in expected
        in_file = col in actual
        if in_brief and in_file:
            status = "present"
        elif in_brief:
            status = "missing from file"
        else:
            status = "extra (not in brief)"
        empty_pct = _empty_pct(df[col]) if in_file else None
        note = EXTRA_311_NOTES.get(col, "")
        if in_file and empty_pct == 100.0 and not note:
            note = "Present but 100% empty; dropped in clean_311 (P2)."
        rows.append({
            "column": col,
            "in_brief": in_brief,
            "in_file": in_file,
            "status": status,
            "brief_position": expected.index(col) + 1 if in_brief else None,
            "file_position": actual.index(col) + 1 if in_file else None,
            "empty_pct": empty_pct,
            "note": note,
        })
    table = pd.DataFrame(rows)
    table[["brief_position", "file_position"]] = table[["brief_position", "file_position"]].astype("Int64")
    _write(table, out_path)
    n_missing = (table["status"] == "missing from file").sum()
    n_extra = (table["status"] == "extra (not in brief)").sum()
    same_order = [c for c in actual if c in expected] == expected
    print(f"311 column check: {len(expected) - n_missing} of {len(expected)} expected columns present, "
          f"{n_extra} extra; same order as the brief: {same_order}")
    return table


# ---------------------------------------------------------------- Yelp

def load_yelp_business(path=None, boundary_path=None, check_path=None):
    """Load Yelp businesses and keep those inside Philadelphia (D01).

    Rule: a business is in the study area if its latitude and longitude fall
    inside the official City Limits boundary (Henrietta's H3 file). The typed
    city, state and ZIP are not used, so misspellings ("Philadephia", "Phila")
    and neighbourhood names ("Manayunk") cannot drop a business, and businesses
    whose address says Philadelphia but whose point is outside the city are left
    out. The 311 data uses the same location rule (clean_311, P2).
    On the 2022 snapshot this keeps 14,565 of 150,346 businesses. Every business in
    the file has coordinates, so none are dropped for a missing point.
    Points exactly on the boundary line count as outside (within); covered_by,
    which counts them as inside, gives the same 14,565, so the choice has no effect.

    Also writes study_area_check.csv, comparing this rule with the address rule
    (city Philadelphia, state PA, ZIP 191xx), for the report.
    """
    path = path or config.YELP_BUSINESS
    boundary_path = boundary_path or config.CITY_LIMITS
    check_path = check_path or (config.TABLES / "study_area_check.csv")
    df = pd.read_json(path, lines=True, dtype={"postal_code": str})
    _ROW_COUNTS["yelp_business_raw"] = len(df)
    log_shape(df, "yelp_business", "loaded (all cities)")

    inside = _inside_boundary(df["latitude"], df["longitude"], boundary_path)
    has_point = (pd.to_numeric(df["latitude"], errors="coerce").notna()
                 & pd.to_numeric(df["longitude"], errors="coerce").notna())
    address_rule = _address_rule(df)
    philly = df[inside].reset_index(drop=True)

    check = pd.DataFrame([
        ("All businesses in the Yelp file", len(df)),
        ("Address rule: city Philadelphia, state PA, ZIP 191xx", int(address_rule.sum())),
        ("Boundary rule: point inside City Limits (used)", int(inside.sum())),
        ("Kept by both rules", int((inside & address_rule).sum())),
        ("Inside the city but missed by the address rule", int((inside & ~address_rule).sum())),
        ("Address says Philadelphia but point outside the city", int((~inside & address_rule & has_point).sum())),
        ("Address says Philadelphia but no coordinates", int((address_rule & ~has_point).sum())),
        ("No coordinates at all (cannot be placed, dropped)", int((~has_point).sum())),
    ], columns=["rule", "businesses"])
    _write(check, check_path)
    print(f"Yelp businesses: {len(philly):,} of {len(df):,} inside the City Limits "
          f"(address rule would keep {int(address_rule.sum()):,}; "
          f"{int((inside & ~address_rule).sum()):,} inside the city missed by it, "
          f"{int((~inside & address_rule & has_point).sum()):,} outside the city kept by it; "
          f"{int((~has_point).sum()):,} with no coordinates)")
    return log_shape(philly, "yelp_business", "inside City Limits (D01)")


def load_yelp_reviews(business_ids, path=None, chunksize=None):
    """Stream the review file in chunks and keep reviews of the given businesses (D14).

    The full file is about 5 GB, so it is never loaded at once: each chunk of
    YELP_CHUNKSIZE reviews is filtered and only matching rows are kept.
    Returns the Philadelphia reviews (965,305 rows on the 2022 snapshot).
    """
    path = path or config.YELP_REVIEW
    chunksize = chunksize or config.YELP_CHUNKSIZE
    ids = set(business_ids)
    kept, total, n_chunks = [], 0, 0
    reader = pd.read_json(path, lines=True, chunksize=chunksize,
                          dtype={"review_id": str, "user_id": str, "business_id": str, "text": str})
    with reader:
        for chunk in reader:
            total += len(chunk)
            n_chunks += 1
            kept.append(chunk.loc[chunk["business_id"].isin(ids), REVIEW_COLUMNS])
            print(f"  chunk {n_chunks}: {total:,} reviews read, {sum(len(k) for k in kept):,} kept", end="\r")
    print()
    reviews = pd.concat(kept, ignore_index=True)
    reviews["date"] = pd.to_datetime(reviews["date"])
    print(f"Yelp reviews: {len(reviews):,} of {total:,} kept for Philadelphia businesses")
    _ROW_COUNTS["yelp_review_raw"] = total
    return log_shape(reviews, "yelp_reviews", "Philadelphia filter (D14)")


# ---------------------------------------------------------------- tables


def write_checksums(files=None, out_path=None):
    """Write the SHA-256 checksum and size of each raw input file.

    Everyone compares these with the README table to confirm identical data.
    The review file takes a few minutes to hash.
    """
    files = files or {"311": config.RAW_311,
                      "yelp_business": config.YELP_BUSINESS,
                      "yelp_review": config.YELP_REVIEW}
    out_path = out_path or (config.TABLES / "data_checksums.csv")
    rows = []
    for name, path in files.items():
        rows.append({"dataset": name,
                     "file": _rel(path),
                     "size_mb": round(path.stat().st_size / 1e6, 1),
                     "sha256": _sha256(path)})
    table = pd.DataFrame(rows)
    _write(table, out_path)
    return table


def write_dataset_summary(df311, business, reviews, out_path=None):
    """Write the Phase 1 summary: source, format, file size, rows and columns, download date."""
    out_path = out_path or (config.TABLES / "dataset_summary.csv")
    # The raw row counts are recorded by load_yelp_business and load_yelp_reviews, so
    # those must run first in the same session (run() does this). Fail clearly if not.
    missing = [k for k in ("yelp_business_raw", "yelp_review_raw") if k not in _ROW_COUNTS]
    if missing:
        raise RuntimeError("write_dataset_summary needs load_yelp_business and "
                           f"load_yelp_reviews to run first in this session (missing: {missing})")
    rows = [
        _summary_row("311 service requests (2025)", "311", config.RAW_311, "CSV (gzip)",
                     len(df311), df311.shape[1], len(df311),
                     "Whole file; Information Requests are removed in clean_311"),
        _summary_row("Yelp businesses", "yelp", config.YELP_BUSINESS, "JSON lines",
                     _ROW_COUNTS.get("yelp_business_raw"), business.shape[1], len(business),
                     "Point inside the City Limits boundary (D01)"),
        _summary_row("Yelp reviews", "yelp", config.YELP_REVIEW, "JSON lines",
                     _ROW_COUNTS.get("yelp_review_raw"), reviews.shape[1], len(reviews),
                     f"Reviews of the {len(business):,} Philadelphia businesses, read in chunks (D14)"),
    ]
    table = pd.DataFrame(rows)
    _write(table, out_path)
    return table


def write_schema_tables(df311, business, reviews, out_dir=None):
    """Write one schema table per dataset and the 311 vs Yelp comparison.

    Schema tables hold column-level facts only (type, non-empty count, % empty,
    number of distinct values), never example values, so no names, addresses
    or review text reach GitHub.
    """
    out_dir = out_dir or config.TABLES
    for name, df in [("311", df311), ("yelp_business", business), ("yelp_reviews", reviews)]:
        _write(_schema(df), out_dir / f"schema_{name}.csv")
    comparison = pd.DataFrame(_SCHEMA_COMPARISON,
                              columns=["concept", "column_311", "column_yelp", "difference", "how_we_handle_it"])
    _write(comparison, out_dir / "schema_comparison.csv")
    return comparison


_SCHEMA_COMPARISON = [
    ("Record ID", "service_request_id", "business_id; review_id",
     "No shared ID between the datasets", "Linked by location (A), category (B) or both (C); IDs never changed"),
    ("Location", "lat, lon (text in the file)", "latitude, longitude (numbers)",
     "Different names and types; 311 has missing and invalid points",
     "Renamed to lat and lon as floats; invalid points flagged in cleaning"),
    ("ZIP code", "zipcode (often ZIP+4 or blank)", "postal_code (5 digits)",
     "Different names and formats", "Both cleaned to a 5-digit text column called zipcode"),
    ("Address", "address (upper case; '-' for none)", "address (mixed case)",
     "Different formats; used for duplicates only", "Kept out of committed tables"),
    ("Category", "service_type / service_name (one label)", "categories (comma-separated list)",
     "Single label vs many labels", "Yelp grouped into about 9 category groups (D08); 311 uses service_type"),
    ("Time", "requested_datetime, closed_datetime (UTC, 2025)", "review date (local, 2005 to Jan 2022)",
     "Different time zones and years", "311 converted to America/New_York; time mismatch handled in D13"),
    ("Free text", "status_notes (short); subject (empty)", "review text (median 84 words)",
     "311 has almost no free text", "NLP is done on the Yelp reviews (H5)"),
    ("Status", "status (Open or Closed)", "is_open (1 or 0)",
     "Different meaning: request status vs business still trading", "Kept separately; is_open used for D13"),
    ("Rating", "-", "stars, review_count", "Only in Yelp", "Used in the analysis"),
    ("Format", "CSV, all text, 20 columns", "JSON lines, nested fields (attributes, hours)",
     "Different file formats", "311 read with dtype=str; Yelp read in chunks"),
]


# ---------------------------------------------------------------- run

def run():
    """Run the acquire stage end to end."""
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    config.TABLES.mkdir(parents=True, exist_ok=True)

    with stage_timer("acquire"):
        df311 = load_311()
        check_311_columns(df311)
        df311.to_pickle(config.ACQ_311)

        business = load_yelp_business()
        business.to_pickle(config.ACQ_BUSINESS)

        reviews = load_yelp_reviews(business["business_id"])
        reviews.to_parquet(config.ACQ_REVIEWS, index=False)

    # Kept outside the timer so the runtime table measures loading, not hashing.
    with stage_timer("acquire_tables"):
        write_dataset_summary(df311, business, reviews)
        write_schema_tables(df311, business, reviews)
        write_checksums()
    print("Acquire done. Compare results/tables/data_checksums.csv with the README.")


# ---------------------------------------------------------------- helpers

def _inside_boundary(lat, lon, boundary_path):
    """True for each point that falls inside the boundary polygon (missing points are False)."""
    boundary = gpd.read_file(boundary_path).to_crs("EPSG:4326").union_all()
    lat = pd.to_numeric(lat, errors="coerce")
    lon = pd.to_numeric(lon, errors="coerce")
    has_point = lat.notna() & lon.notna()
    inside = pd.Series(False, index=lat.index)
    points = gpd.GeoSeries(gpd.points_from_xy(lon[has_point], lat[has_point]),
                           index=lat[has_point].index, crs="EPSG:4326")
    inside[has_point] = points.within(boundary).values
    return inside


def _address_rule(df):
    """The old text rule (city Philadelphia, state PA, ZIP 191xx), kept only for comparison."""
    city = df["city"].astype("string").str.strip().str.lower()
    state = df["state"].astype("string").str.strip().str.upper()
    zipcode = df["postal_code"].astype("string").str.strip()
    rule = (city == "philadelphia") & (state == "PA") & zipcode.str.startswith(config.PHILLY_ZIP_PREFIX)
    return rule.fillna(False).astype(bool)


def _empty_pct(series):
    """Percent of cells that are missing or blank text."""
    s = series.astype("string").str.strip()
    return round(100 * (s.isna() | (s == "")).mean(), 2)


def _schema(df):
    rows = []
    for col in df.columns:
        s = df[col]
        if s.dtype == object:  # nested fields such as attributes and hours
            s = s.map(lambda v: None if v is None else str(v))
        rows.append({"column": col,
                     "dtype": str(df[col].dtype),
                     "non_empty": int(len(s) - s.isna().sum()),
                     "empty_pct": _empty_pct(s),
                     "distinct_values": int(s.nunique(dropna=True))})
    return pd.DataFrame(rows)


def _summary_row(name, source_key, path, fmt, raw_rows, n_cols, kept_rows, scope):
    return {"dataset": name,
            "source": config.SOURCES[source_key],
            "downloaded": config.DOWNLOAD_DATES[source_key],
            "file": _rel(path),
            "format": fmt,
            "size_mb": round(path.stat().st_size / 1e6, 1),
            "rows_in_file": raw_rows,
            "rows_kept": kept_rows,
            "columns": n_cols,
            "scope": scope}


def _sha256(path, block=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for piece in iter(lambda: f.read(block), b""):
            h.update(piece)
    return h.hexdigest()


def _rel(path):
    try:
        return str(path.relative_to(config.ROOT))
    except ValueError:
        return str(path)


def _write(table, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, index=False)


if __name__ == "__main__":
    run()
