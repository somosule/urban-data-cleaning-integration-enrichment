# Data contract

The column names, file names and rules every stage follows. If you need to change something here, raise it in a pull request first.

## Naming rule

1. Functions shared by several stages are public and live in `src/utils.py` (e.g. `log_shape`, `stage_timer`).
2. Each stage's main steps are public functions in that stage's file and are listed in its module docstring (e.g. `clean_311.deduplicate`, `clean_yelp.deduplicate_businesses`, `integrate_geo.match_by_radius`).
3. Small pieces used only inside one file are private and start with an underscore (e.g. `_normalize_address`, `_is_inside_city`, `_haversine_m`). Never import another person's private functions.
4. Every public function has a test.

## Schema rules: 311 vs Yelp

| Concept | 311 (raw) | Yelp (raw) | Rule after cleaning |
|---|---|---|---|
| ID | `service_request_id` | `business_id` | Text; never changed or renumbered |
| Coordinates | `lat`, `lon` | `latitude`, `longitude` | Both named `lat`, `lon`, numeric |
| ZIP code | `zipcode` | `postal_code` | Both named `zipcode`, 5-digit text |
| Dates | `requested_datetime`, `closed_datetime` (UTC) | review `date` (no time zone) | Converted to America/New_York |
| Category | `service_type` (one label) | `categories` (comma-separated list) | `complaint_type`; `category_group` plus `is_<group>` flags |
| Text | none (`subject` is empty) | review `text` | All NLP on Yelp reviews |
| Nested fields | none | `attributes`, `hours` | Dropped |

Read every raw file with IDs and ZIP codes as text (`dtype=str`). Never modify `data/raw/`; every stage writes to `data/processed/`.

## Linking rules

1. `service_request_id` and `business_id` are never changed at any stage.
2. Every match table has a `strategy` column (`A`, `B` or `C`) and the columns below, so the three can be stacked.
3. ZIP codes, council districts and neighbourhoods are assigned the same way in both datasets: from location, by
   point in polygon with the H3 boundary files (D04, D16). The typed ZIP is kept as `zipcode_typed`.
4. Boundary columns are renamed on load with `BOUNDARY_COLUMN_RENAMES` in config.py
   (`CODE` to `zipcode`, `DISTRICT` to `district`, `LISTNAME` to `neighborhood`). Files in
   `data/raw/boundaries/` are never edited.

## Stage outputs

| Name in config.py | Produced by | Columns |
|---|---|---|
| `ACQ_311` | acquire (S4) | the raw 20 columns, as text |
| `ACQ_BUSINESS` | acquire (S4) | Yelp business fields for the 14,565 businesses inside the City Limits (D01) |
| `ACQ_REVIEWS` | acquire (S4) | `review_id, user_id, business_id, stars, useful, funny, cool, text, date` (reviews of those businesses) |
| `CLEAN_311` | clean_311 (P2) | `service_request_id, complaint_type, service_name, agency_responsible, status, status_notes, requested_datetime, closed_datetime, days_to_close, month, weekday, hour, address, zipcode, zipcode_typed, lat, lon, district, neighborhood, has_location, is_service_not_needed, auto_closed, close_outlier` |
| `CLEAN_BUSINESS` | clean_yelp (S7) | `business_id, name, categories, has_categories, category_group, stars, review_count, is_open, address, zipcode, zipcode_typed, lat, lon, district, neighborhood, is_<group> flags` |
| `BUSINESS_TEXT` | text_features (H5) | `business_id, n_reviews, cleanliness_rate` |
| `MATCH_A` | integrate_geo (P3) | `service_request_id, business_id, distance_m, rank, similarity (empty), strategy='A', n_within_radius, is_open`; up to 5 nearest businesses per located complaint |
| `MATCH_B` | integrate_features (P4) | `service_request_id, complaint_type, category_group, similarity, strategy='B'` |
| `strategy_b_report.csv` | integrate_features (P4) | match rate by complaint type at thresholds 0.1, 0.2 and 0.3; at 0.2, share of the seven linked types matching their keyword-map group |
| `MATCH_C` | integrate_hybrid (P5) | same columns as `MATCH_A`, one top business per matched complaint, `strategy='C'` |
| `INTEGRATED` | integrate_hybrid (P5) | full local 311 dataset, with the selected Strategy C match and prefixed business attributes; unmatched complaints are retained |
| `INTEGRATED_SUMMARY` | integrate_hybrid (P5) | local complaint count, Strategy C match count and match rate |
| `STRATEGY_COMPARISON` | integrate_hybrid (P5) | local A/B/C match rates on located complaints, A/C category agreement, B keyword-map accuracy, B/C threshold checks, and cosine/Jaccard best-group agreement |
| `COMPLAINT_NEAREST` | analysis (H6) | `service_request_id, complaint_type, zipcode, district, month, nearest_business_id, nearest_distance_m, nearest_category_group, nearest_is_open, n_within_100m, n_within_200m, top_c_business_id, top_c_category_group` (not committed) |
| `AREA_SUMMARY_ZIP`, `AREA_SUMMARY_DISTRICT` | analysis (H6) | `zipcode` or `district, area_km2, complaints, complaints_business, complaints_non_business, complaints_per_km2, business_complaints_per_km2, non_business_complaints_per_km2, businesses, businesses_open, businesses_per_km2, businesses_open_per_km2, n_<category_group>` (made locally, not committed: D15) |
| `CATEGORY_CLUSTER_CHECK` | clean_yelp (S7) | crosstab of k-means cluster by `category_group` (counts only; made locally, not committed: D15) |
| `ZIP_CLUSTERS` | analysis (H6) | `zipcode, cluster, cluster_name` plus the complaint-type shares (made locally, not committed: D15) |
| `AREA_SUMMARY_NEIGHBORHOOD` | analysis (H6, S23) | `neighborhood` plus the same columns as `AREA_SUMMARY_ZIP`; descriptive only (made locally, not committed: D15) |
| `RQ3_STRATEGY_C` | analysis (H6) | complaint type x Strategy C category group, C-matched complaints only; descriptive, no test (D20) (made locally, not committed: D15) |
| `FINDINGS` | analysis (H6) | `rq, finding, statistic, p_value, effect_size, label, robust_open_only`; `label` is `descriptive` or `statistically supported` |
| `CONCENTRATION` | analysis (H6) | `zip_codes, top_zip_codes, complaints_with_zip, top_share_pct, top_area_share_pct, top_zipcodes`; ZIPs ranked by complaint count (CONCENTRATION_TOP_SHARE) |
| `MONTHLY_COUNTS` | analysis (H6) | `complaint_type, month_num, complaints`; all complaints plus the top TOP_TYPES_MONTHLY types, months 1 to 12 in Eastern time |
| `ZIP_CLUSTER_SCORES` | analysis (H6) | `k, silhouette` for k in CLUSTER_K_RANGE (D22b) |
| `RQ2_TESTS` | analysis (H6) | `complaints, zips, spearman_rho, spearman_p, slope, slope_ci_low, slope_ci_high, slope_p, open_only, min_area_km2, slope_difference, interaction_p, bootstrap_ci_low, bootstrap_ci_high, check`; one row per complaint group and check (main, open only, ZIPs of at least MIN_AREA_KM2) |
| `RQ3_CROSSTAB` | analysis (H6) | complaint type (top RQ3_TOP_TYPES plus Other types) x nearest category group within NEAREST_RADIUS_M, counts (Strategy A, D20) |
| `RQ3_RESIDUALS` | analysis (H6) | same shape as `RQ3_CROSSTAB`; adjusted standardized residuals |
| `RQ3_TESTS` | analysis (H6) | `check, complaints, chi2, dof, p_value, cramers_v, excluded_other`; main, SENSITIVITY_RADIUS_M and open-only rows |
| `RQ4_TESTS` | analysis (H6) | `restaurants, radius_m, open_only, sanitation_complaints, spearman_rho, spearman_p, rho_per_business, p_per_business, median_sanitation_within`; main, SENSITIVITY_RADIUS_M and open-only rows |

`complaint_category_similarity(df311, business)` returns a table of complaint_type x category_group cosine scores
between 0 and 1, with Jaccard similarity as a check column. Group documents use the Yelp category labels
in `src.clean_yelp.GROUP_LABELS`; `Other` is excluded. Strategy B's TF-IDF uses `LABEL_TFIDF_*` settings.
Strategy C uses those cosine scores: businesses within 100 m whose category group scores at least 0.2
are ranked by `similarity * (1 - distance_m / 100)`, with nearer businesses breaking score ties.
The integrated dataset and comparison outputs are written locally and are not committed (D15); no sample
dataset is produced.

## Figures (analysis, H6 and H7)

Every figure is made by `analysis.run()` into `results/figures/` (not committed: D15); file names are in
`FIGURE_FILES` in config.py. Figures that use only 311 data (the ZIP, district, top-types, monthly, hexbin
and cluster figures) carry `FIGURE_SOURCE_311`; figures that also use Yelp carry `FIGURE_SOURCE`.
`strategy_comparison_chart()` draws the A/B/C match rates from `STRATEGY_COMPARISON`.

## Complaint groups (D21)

`BUSINESS_RELATED_TYPES`, `NON_BUSINESS_TYPES` and `SANITATION_TYPES` in `src/config.py` are the only
definitions of these groups. Never retype the lists in a stage file; import them from config.
"Real complaints" exclude Information Requests, "Service Not Needed" and duplicates (D05).
See `docs/analysis_plan.md`.

## Category groups (priority order, D08)

Nightlife & Bars, Food & Restaurants, Retail, Beauty & Personal Care, Health & Medical, Automotive, Home & Local Services, Leisure & Culture, Other.
