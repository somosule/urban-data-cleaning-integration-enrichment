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
3. ZIP codes and council districts are cleaned the same way in both datasets, so area joins match.

## Stage outputs

| Name in config.py | Produced by | Columns |
|---|---|---|
| `ACQ_311` | acquire (S4) | the raw 20 columns, as text |
| `ACQ_BUSINESS` | acquire (S4) | Yelp business fields for the 14,504 Philadelphia businesses |
| `ACQ_REVIEWS` | acquire (S4) | `review_id, user_id, business_id, stars, useful, funny, cool, text, date` (966,267 rows) |
| `CLEAN_311` | clean_311 (P2) | `service_request_id, complaint_type, service_name, agency_responsible, status, status_notes, requested_datetime, closed_datetime, days_to_close, month, weekday, hour, address, zipcode, lat, lon, district, has_location, is_service_not_needed, auto_closed, close_outlier` |
| `CLEAN_BUSINESS` | clean_yelp (S7) | `business_id, name, category_group, stars, review_count, is_open, address, zipcode, lat, lon, district, is_<group> flags` |
| `BUSINESS_TEXT` | text_features (H5) | `business_id, n_reviews, cleanliness_rate, parking_rate` |
| `MATCH_A` | integrate_geo (P3) | `service_request_id, business_id, distance_m, similarity (empty), strategy='A'`; plus a per-complaint count within the radius |
| `MATCH_B` | integrate_features (P4) | `service_request_id, complaint_type, category_group, similarity, strategy='B'` |
| `MATCH_C` | integrate_hybrid (P5) | same columns as `MATCH_A`, `strategy='C'` |
| `INTEGRATED_SAMPLE` | integrate_hybrid (P5) | 1,000 rows (seed 42); no business names, addresses or review text |

`complaint_category_similarity(df311, business)` returns a table of complaint_type x category_group scores between 0 and 1.

## Category groups (priority order, D08)

Nightlife & Bars, Food & Restaurants, Retail, Beauty & Personal Care, Health & Medical, Automotive, Home & Local Services, Leisure & Culture, Other.
