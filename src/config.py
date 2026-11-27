"""Paths and shared settings. Every path in the project is defined here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "tables"
FIGURES = ROOT / "results" / "figures"
BOUNDARIES = DATA_RAW / "boundaries"

# ---- Raw data (never modified) ----
RAW_311 = DATA_RAW / "311_requests_2025.csv.gz"          # committed snapshot
YELP_BUSINESS = DATA_RAW / "yelp" / "yelp_academic_dataset_business.json"  # local only
YELP_REVIEW = DATA_RAW / "yelp" / "yelp_academic_dataset_review.json"      # local only
CITY_LIMITS = BOUNDARIES / "city_limits.geojson"
ZIP_BOUNDARIES = BOUNDARIES / "zip_codes.geojson"
COUNCIL_DISTRICTS = BOUNDARIES / "council_districts.geojson"
NEIGHBORHOODS = BOUNDARIES / "neighborhoods.geojson"      # optional

SOURCES = {
    "311": "https://opendataphilly.org/datasets/311-service-and-information-requests/ (311 Requests for 2025, CSV)",
    "yelp": "https://www.yelp.com/dataset (snapshot dated 2022-01-19)",
}
DOWNLOAD_DATES = {"311": "2026-11-25", "yelp": "2026-11-25"}

# ---- Stage outputs (see docs/data_contract.md) ----
ACQ_311 = DATA_PROCESSED / "311_acquired.pkl"
ACQ_BUSINESS = DATA_PROCESSED / "yelp_business_philly.pkl"
ACQ_REVIEWS = DATA_PROCESSED / "yelp_reviews_philly.parquet"
CLEAN_311 = DATA_PROCESSED / "311_clean.pkl"
CLEAN_BUSINESS = DATA_PROCESSED / "yelp_business_clean.pkl"
BUSINESS_TEXT = DATA_PROCESSED / "yelp_business_text.pkl"
MATCH_A = DATA_PROCESSED / "matches_a_geo.pkl"
MATCH_B = DATA_PROCESSED / "matches_b_features.pkl"
MATCH_C = DATA_PROCESSED / "matches_c_hybrid.pkl"
INTEGRATED = DATA_PROCESSED / "integrated_dataset.pkl"   # full file, not committed
INTEGRATED_SAMPLE = TABLES / "integrated_sample.csv"     # 1,000 rows, committed
INTEGRATED_SUMMARY = TABLES / "integrated_summary.csv"
KEYWORD_MAP = ROOT / "docs" / "strategy_b_keyword_map.csv"

# ---- The brief's expected 311 columns (D02) ----
EXPECTED_311_COLUMNS = [
    "objectid", "service_request_id", "subject", "status", "status_notes",
    "service_name", "service_code", "agency_responsible", "service_notice",
    "requested_datetime", "updated_datetime", "expected_datetime",
    "closed_datetime", "address", "zipcode", "media_url", "lat", "lon",
]

# ---- Agreed settings (docs/decisions.md) ----
PHILLY_ZIP_PREFIX = "191"        # D01
YELP_CHUNKSIZE = 200_000         # D14
LOCAL_TZ = "America/New_York"
MATCH_RADIUS_M = 100             # D10 (200 m as sensitivity check)
RADII_TO_COMPARE_M = [50, 100, 200, 400]
NEAREST_K = 5                    # businesses stored per complaint
SIMILARITY_THRESHOLD = None      # D11: set from the score distribution
REVIEW_START_YEAR = 2018         # D13
MIN_REVIEWS_FOR_FEATURES = 10    # D09
RANDOM_SEED = 42
SAMPLE_ROWS = 1000               # D15
