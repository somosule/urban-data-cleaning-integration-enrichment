"""Paths and shared settings. Every path in the project is defined here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "tables"
FIGURES = ROOT / "results" / "figures"
BOUNDARIES = DATA_RAW / "boundaries"

# ---- Raw data (never modified) ----
RAW_311 = DATA_RAW / "311_requests_2025.csv.gz"          # downloaded by each person (README); not committed
YELP_BUSINESS = DATA_RAW / "yelp" / "yelp_academic_dataset_business.json"  # local only
YELP_REVIEW = DATA_RAW / "yelp" / "yelp_academic_dataset_review.json"      # local only
CITY_LIMITS = BOUNDARIES / "city_limits.geojson"
ZIP_BOUNDARIES = BOUNDARIES / "zip_codes.geojson"
COUNCIL_DISTRICTS = BOUNDARIES / "council_districts.geojson"
NEIGHBORHOODS = BOUNDARIES / "neighborhoods.geojson"      # D16, S23: neighbourhood labels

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
INTEGRATED_SAMPLE = TABLES / "integrated_sample.csv"     # no longer made: no sample is committed (D15)
INTEGRATED_SUMMARY = TABLES / "integrated_summary.csv"
KEYWORD_MAP = ROOT / "docs" / "strategy_b_keyword_map.csv"
AREA_SUMMARY_ZIP = TABLES / "area_summary_zip.csv"           # made locally, not committed (D15)
AREA_SUMMARY_DISTRICT = TABLES / "area_summary_district.csv" # made locally, not committed (D15)
COMPLAINT_NEAREST = DATA_PROCESSED / "complaint_nearest.pkl" # not committed
FINDINGS = TABLES / "findings.csv"
CATEGORY_CLUSTER_CHECK = TABLES / "category_cluster_check.csv"  # made locally, not committed (D15)
ZIP_CLUSTERS = TABLES / "zip_clusters.csv"                       # made locally, not committed (D15)
CATEGORY_KEYWORDS = TABLES / "category_keywords.csv"             # made locally, not committed (D15)
COMPLAINT_SUMMARIES = TABLES / "complaint_summaries.csv"         # made locally, not committed (D15)
STRATEGY_A_RADIUS = TABLES / "strategy_a_radius.csv"             # made locally, not committed (D15)
STRATEGY_B_REPORT = TABLES / "strategy_b_report.csv"             # made locally, not committed (D15)
STRATEGY_COMPARISON = TABLES / "strategy_comparison.csv"         # made locally, not committed (D15)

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
MATCH_RADIUS_M = 100             # D10: main radius for Strategies A and C
SENSITIVITY_RADIUS_M = 200       # D10: RQ3 and RQ4 re-run once at this radius (C12)
RADII_TO_COMPARE_M = [50, 100, 200, 400]
NEAREST_K = 5                    # businesses stored per complaint
SIMILARITY_THRESHOLD = 0.2       # D11: a complaint type matches a category group at or above this
SIMILARITY_THRESHOLDS_TO_COMPARE = [0.1, 0.2, 0.3]   # D11: threshold checks (C12)
LABEL_TFIDF_NGRAM_RANGE = (1, 2) # D11: Strategies B and C, label words and two-word phrases (C10)
LABEL_TFIDF_MIN_DF = 1           # D11: labels are short; keep every word (C10)
REVIEW_START_YEAR = 2018         # D13
MIN_REVIEWS_FOR_FEATURES = 10    # D09
REVIEW_TFIDF_MIN_DF = 5          # D09: review keywords only; a word must appear in at least 5 reviews
REVIEW_TFIDF_MAX_FEATURES = 5000 # D09: review keywords only
# D09: a review mentions cleanliness if any lemmatized word is on this list (praise or complaint).
# Lemma forms: rats -> rat, mice -> mouse, roaches -> roach, smells -> smell. The lemmatizer handles
# nouns only, so other forms are listed (cleaning, cleaned, dirtier, smelled ...).
CLEANLINESS_WORDS = [
    "clean", "cleaner", "cleanest", "cleaned", "cleaning", "cleanly", "cleanliness", "unclean",
    "dirty", "dirtier", "dirtiest", "filthy", "filth", "gross", "trash", "garbage", "litter",
    "smell", "smelled", "smelly", "stink", "stinky", "rat", "mouse", "roach", "cockroach", "bug",
    "sanitary", "unsanitary", "hygiene", "hygienic", "unhygienic",
]
RANDOM_SEED = 42
SAMPLE_ROWS = 1000               # D15

# ---- Analysis settings (docs/analysis_plan.md; D00, D18, D21) ----
SIGNIFICANCE_LEVEL = 0.05        # D18
CONCENTRATION_TOP_SHARE = 0.10   # RQ1: share of complaints in the top 10% of ZIPs
NEAREST_RADIUS_M = MATCH_RADIUS_M   # RQ3: beyond this, "No business within 100 m" (same radius, C2)
NO_NEARBY_BUSINESS = "No business within 100 m"
MIN_AREA_KM2 = 1.0               # RQ2 sensitivity: drop ZIPs smaller than this
RATE_LOG_OFFSET = 1              # RQ2: log(1 + rate), so ZIPs with a zero stay in (D18)
PROJECTED_CRS = "EPSG:32618"     # metres, for areas in km2
RESTAURANT_GROUP = "Food & Restaurants"  # RQ4
# Category groups in priority order (D08); the first match wins. Set in data_contract.md.
CATEGORY_GROUPS = [
    "Nightlife & Bars", "Food & Restaurants", "Retail", "Beauty & Personal Care",
    "Health & Medical", "Automotive", "Home & Local Services", "Leisure & Culture", "Other",
]
CLUSTER_K_RANGE = (3, 6)         # D22: ZIP clusters, k chosen by silhouette score

# Boundary file columns renamed on load (D16); the files themselves are never edited.
BOUNDARY_COLUMN_RENAMES = {"CODE": "zipcode", "DISTRICT": "district", "LISTNAME": "neighborhood"}

# Complaint groups (D21). Names are service_type values in the 2025 file.
BUSINESS_RELATED_TYPES = [
    "Sanitation Violation", "Dumpster Violation", "Illegal Dumping", "Short Dumping",
    "Unlicensed Business Complaint", "Vendor Complaint", "Restaurant or Commercial Complaint",
]
NON_BUSINESS_TYPES = [
    "Pothole Repair", "Street Light Outage", "Alley Light Outage", "Traffic Signal Emergency",
    "Stop Sign Repair", "Street Trees", "Icy Road Surface", "Inlet Cleaning",
    "Cave-In Repair", "Ditch Repair", "Hydrant Knocked Down",
]
SANITATION_TYPES = [
    "Sanitation Violation", "Dumpster Violation", "Illegal Dumping", "Short Dumping",
]


# ---- H6 analysis settings (D18, D22b, figure standard; agreed Tue 1 Dec) ----
STUDY_YEAR = 2025                # every RQ uses complaints whose Eastern-time date is in 2025 (C13)
TOP_TYPES_MONTHLY = 5            # RQ1: monthly counts for the top 5 complaint types
TOP_TYPES_MAPS = 4               # RQ1: small multiple maps for the top 4 complaint types
CLUSTER_TOP_TYPES = 8            # D22b: ZIP complaint mix = top 8 types plus Other types
RQ3_TOP_TYPES = 10               # RQ3: top 10 complaint types plus Other types (residual heat map)
RQ4_BINS = 10                    # RQ4 figure: restaurants binned into tenths by cleanliness_rate
BOOTSTRAP_RESAMPLES = 1000       # RQ2: bootstrap of the slope difference (RANDOM_SEED)
HEXBIN_SIZE_M = 300              # RQ1: hexagons about 300 m across
FIGURE_SOURCE = "Source: Philadelphia 311 Service Requests 2025 (OpenDataPhilly); Yelp Open Dataset (2022 snapshot)"
FIGURE_SOURCE_311 = "Source: Philadelphia 311 Service Requests 2025 (OpenDataPhilly)"   # figures that use only 311 data (H7)

# ---- H6 outputs (made locally, not committed: D15) ----
CONCENTRATION = TABLES / "rq1_concentration.csv"
MONTHLY_COUNTS = TABLES / "rq1_monthly_counts.csv"
ZIP_CLUSTER_SCORES = TABLES / "rq1_zip_cluster_silhouette.csv"
RQ2_TESTS = TABLES / "rq2_density_tests.csv"
RQ3_CROSSTAB = TABLES / "rq3_crosstab.csv"
RQ3_RESIDUALS = TABLES / "rq3_residuals.csv"
RQ3_TESTS = TABLES / "rq3_tests.csv"
RQ4_TESTS = TABLES / "rq4_tests.csv"
RQ3_STRATEGY_C = TABLES / "rq3_strategy_c.csv"                # descriptive, no test (D20)
AREA_SUMMARY_NEIGHBORHOOD = TABLES / "area_summary_neighborhood.csv"  # descriptive (S23)
FIGURE_FILES = {
    "rq1_zip": "rq1_zip_complaints_per_km2.png",
    "rq1_district": "rq1_district_complaints_per_km2.png",
    "rq1_top_types": "rq1_top_types_by_zip.png",
    "rq1_monthly": "rq1_monthly_counts.png",
    "rq1_hexbin": "rq1_hexbin_heat_map.png",
    "rq1_clusters": "rq1_zip_clusters.png",
    "rq2_density": "rq2_density_vs_complaints.png",
    "rq3_residuals": "rq3_residual_heat_map.png",
    "rq3_categories": "rq3_nearest_category.png",
    "rq4": "rq4_cleanliness_vs_sanitation.png",
    "strategy_comparison": "strategy_comparison.png",   # H7: A/B/C match rates
}
