# Decisions log

Every design choice, who owns it and its status. The owner proposes with evidence in a pull request;
the team agrees in review. The report states each decision and its reason.

Status: **Open** (not yet proposed), **Proposed** (evidence in a pull request, waiting for the team),
**Agreed** (accepted in review).

| ID | Decision | Owner | Decide by | Task | Status |
|---|---|---|---|---|---|
| D00 | Research questions: four questions, RQ1 to RQ4 (below; full method in docs/analysis_plan.md) | Sarah | Fri 27 Nov | S3 | Proposed |
| D01 | Study area by location: a business is in Philadelphia if its coordinates fall inside the official City Limits boundary (14,565 of 150,346). The same location rule is used for the 311 data. Rejected: the address rule (city Philadelphia, state PA, ZIP 191xx: 14,504, missing 131 businesses inside the city with misspelled or neighbourhood city names and keeping 70 outside it) and a lat/lon box (20,238; suburbs and Camden NJ) | Sarah | Sat 28 Nov | S4 | Proposed |
| D02 | 311 column check: all 18 expected columns present; 2 extra (service_type kept as the complaint type; gdb_geomattr_data 100% empty, dropped); subject 100% empty, dropped; column order differs (no effect) | Sarah | Fri 27 Nov | S4 | Proposed |
| D03 | Invalid locations: non-numeric, missing, zero, swapped or outside the City Limits boundary coordinates become missing. Flag closures completed within 60 seconds as `auto_closed`; flag durations above Q3 + 3 x IQR as `close_outlier` | Patrick | Sat 28 Nov | P2 | Proposed |
| D04 | ZIP codes: retain the cleaned typed value as `zipcode_typed`; assign `zipcode` and district from point-in-polygon boundary joins. Non-191 typed ZIPs do not override location-based ZIPs | Patrick | Sat 28 Nov | P2 | Proposed |
| D05 | 311 duplicates: exclude Information Requests by `service_name` (285,476 rows); deduplicate same complaint type + address + Eastern-time day, keeping earliest request (9,061 duplicates removed) | Patrick | Sat 28 Nov | P2 | Proposed |
| D06 | 311 missing values: replace blank `status_notes` with `No note`; preserve missing `complaint_type`, `status`, `service_name` and `agency_responsible`; report missingness by column | Patrick | Sat 28 Nov | P2 | Proposed |
| D07 | Yelp duplicate listings: same name and address after removing punctuation and case; keep the open listing, then the one with more reviews, then the first ID; listings with no address are not checked. 22 removed (14,565 to 14,543); removed IDs mapped in business_id_map.csv | Sarah | Sun 29 Nov | S7 | Agreed |
| D08 | Yelp category groups: 8 groups plus Other, assigned by a priority rule (first matching group in config.CATEGORY_GROUPS), with an is_<group> flag for every group a business belongs to. Food 6,008, Home 1,919, Retail 1,794, Nightlife 1,488, Beauty 1,139, Leisure 804, Health 719, Automotive 663, Other 9 (no labels). Checked by clustering (D22a) | Sarah | Sun 29 Nov | S7 | Agreed |
| D09 | Text processing and text features: reviews from 2018 onwards after the duplicate-listing map and exact repeats; lower case, regex tokens, NLTK stopwords, WordNet lemmas; cleanliness_rate = share of a business's reviews mentioning a cleanliness word (praise or complaint), for businesses with 10+ such reviews (5,503; median 0.077; 924 at 0); top TF-IDF keywords per category group; complaint summaries from the 311 labels | Henrietta | Mon 30 Nov | H5 | Proposed |
| D10 | Strategy A: Haversine BallTree distances in metres; 100 m main radius, with 50 m, 200 m and 400 m sensitivity checks (rationale below) | Patrick | Sun 29 Nov | P3 | Proposed |
| D11 | Strategy B: keyword map, features and similarity measure | Patrick | Mon 30 Nov | P4 | Open |
| D12 | Strategy C: combining proximity and similarity | Patrick | Tue 1 Dec | P5 | Open |
| D13 | Time mismatch: Yelp treated as the long-run business environment; RQ2 to RQ4 re-run with open businesses only; text features use reviews from 2018 onwards | Sarah | Mon 30 Nov | S6 | Proposed |
| D14 | Reading the large review file: stream in chunks of 200,000 and keep reviews of the Philadelphia businesses only (965,305 of 6,990,280) | Sarah | Fri 27 Nov | S4 | Proposed |
| D15 | Official run and final dataset: run the full pipeline once on Wed 2 Dec; tables (CSV) and figures (PNG) are made locally and used in the report only. Nothing is committed under data/ or results/ (no sample, tables, figures, 311 or boundary files): GitHub holds the code and the README, which says how to download every dataset and reproduce every result. Confirmed by Dr Khan by email, Mon 30 Nov | Sarah | Mon 30 Nov | S20, S21 | Agreed |
| D16 | Areas: ZIP codes (48) and 2024 council districts (10); neighborhoods (159) if time allows. Boundary files from OpenDataPhilly in data/raw/boundaries/ | Henrietta | Fri 27 Nov | H3 | Agreed |
| D17 | Yelp missing values and invalid locations: flagged, never filled in; nothing dropped in S7 (strategy per column in missing_values_yelp.csv). ZIP and district come from location for all 14,543 businesses; 979 typed ZIPs disagree with the map and are kept as zipcode_typed. Businesses outside the City Limits were already dropped in S4 (D01) | Sarah | Sun 29 Nov | S7 | Agreed |
| D18 | Statistical tests: Spearman and log-log OLS (RQ2), chi-square with standardized residuals and Cramér's V (RQ3), Spearman (RQ4); RQ1 descriptive; "statistically supported" means p < 0.05 | Sarah | Sat 28 Nov | S6 | Proposed |
| D19 | Instructor access: invite to the private repo (Yelp's terms rule out a public repo) | Sarah | Mon 30 Nov | A3 | Proposed |
| D20 | Definition of a match for Strategies A, B and C, and how the strategies are compared (Strategy A definition below) | Patrick | Mon 30 Nov | P4 | Open |
| D21 | Complaint groups: business-related, non-business (comparison) and sanitation lists, fixed in config.py | Sarah | Fri 27 Nov | S3 | Proposed |
| D22 | Clustering: (a) TF-IDF and k-means on business category labels, compared with the rule-based groups (ARI): done in S7, k = 8, ARI 0.301 for the selected seed (median 0.351, range 0.214 to 0.523 across 10 seeds); (b) k-means on each ZIP's complaint mix, k from 3 to 6 by silhouette score (H6) | Sarah, Henrietta | Sun 29 Nov | S7, H6 | Proposed |

---

## D00: Research questions

1. **RQ1:** How concentrated are 2025 complaints, where are they, and how do they vary through the year?
   Complaints per km² by ZIP code and council district; share of complaints in the top 10% of ZIPs;
   monthly counts for the top complaint types. *Descriptive.*
2. **RQ2:** Do ZIP codes with higher business density have more complaints per km², and is the link
   stronger for business-related complaints than for other complaints?
   Spearman correlation and log-log regression for business-related and non-business complaints;
   the two slopes are compared with one stacked regression and an interaction term. *Statistically supported if p < 0.05.*
3. **RQ3:** Does the mix of complaint types differ by the category of the nearest business?
   Each complaint takes the category of its nearest business within 100 m (or "no business within
   100 m"); chi-square, standardized residuals and Cramér's V. *Statistically supported if p < 0.05.*
4. **RQ4 (secondary):** Among restaurants, do businesses whose reviews mention cleanliness more often
   have more sanitation complaints nearby? Spearman correlation. *Statistically supported if p < 0.05.*

**Why these.** RQ1 to RQ3 are the three analyses the brief lists in Phase 4. RQ4 uses the review
text feature, so the NLP contributes to a finding. Four questions fit the 15-page report and the
20-minute presentation.

**Choices made:**
- ZIP code is the main unit (48 areas, enough for tests); council district (10) is used for maps only.
- Rates are per km², because large ZIPs have more of everything.
- RQ2 compares business-related with non-business complaints, because density and complaints both
  rise in busy areas and we have no population data. A stronger link for business-related
  complaints is the evidence; the same link for both means general urban activity.
- RQ3 gives each complaint one nearest category, because central complaints can have hundreds of
  businesses nearby. Cramér's V is reported because with over 200,000 complaints almost any
  difference is significant.
- RQ4 compares restaurants only and needs at least 10 reviews from 2018 onwards per business.

---

## D01: Study area (evidence)

- Rule: keep a business if its latitude and longitude fall inside the official City Limits boundary
  (Henrietta's H3 file). The typed city, state and ZIP are not used.
- Result: 14,565 of 150,346 businesses.
- Why location and not the address: the address rule (city Philadelphia, state PA, ZIP 191xx) keeps
  14,504, but misses 131 businesses inside the city whose city is misspelled or written as a
  neighbourhood ("Philadephia", "Phila", "Manayunk", "Chestnut Hill") or whose ZIP is not 191xx, and
  keeps 70 whose address says Philadelphia but whose point is outside the city. 14,434 are kept by both.
- The brief suggests businesses "inside the city's boundary or ZIP codes"; the boundary is also the
  rule used for the 311 data, so both datasets define Philadelphia the same way.
- Rejected: a latitude/longitude box (20,238; a rectangle catches suburbs and Camden, NJ).
- Source: `results/tables/study_area_check.csv` and `dataset_summary.csv` from `python -m src.acquire`.

## D02: 311 columns (evidence)

- All 18 columns the brief lists are present.
- Extra: `service_type` (kept and used as the complaint type) and `gdb_geomattr_data` (100% empty; dropped).
- `subject` is present but 100% empty, so it is dropped; this is why the NLP uses the Yelp reviews.
- Column order differs from the brief; no effect, because columns are selected by name.
- Source: `results/tables/column_check_311.csv`.

## D03: 311 locations and closure flags (proposed)

- Parse coordinates as numbers; zero coordinates, swapped latitude/longitude, missing or
  non-numeric coordinates, and points outside the City Limits polygon have both coordinates
  set to missing. `has_location` reflects the resulting point-in-polygon validation.
- `auto_closed` is true when the elapsed request-to-close time is from 0 through 60 seconds.
- `close_outlier` is true when the elapsed time exceeds Q3 + 3 x IQR, calculated over rows with
  valid request and close timestamps.
- Boundary-file or spatial-join failures are errors; the pipeline does not substitute a bounding box.

## D04: 311 ZIP codes and districts (proposed)

- Preserve the cleaned raw ZIP as `zipcode_typed` (five-digit text; invalid and non-191 values are
  missing). This is a diagnostic field, not the area-join key.
- Assign `zipcode` and `district` from the complaint's coordinates using the ZIP and council
  district polygons. Both joins use the configured boundary-column rename map.
- The polygon-derived ZIP is the analysis key, including for complaints whose typed ZIP is absent
  or invalid. A point outside a polygon has no assigned value.

## D05: Information Requests and duplicates (proposed)

- Exclude rows whose `service_name` is `Information Request` before other row-level cleaning:
  285,476 rows are removed, leaving 233,365 complaints.
- Deduplicate by normalized `complaint_type`, normalized address, and Eastern-time calendar day;
  retain the earliest `requested_datetime`. Rows missing a key are retained, not deduplicated.
- Result: 9,061 duplicate rows removed; 224,304 rows remain.

## D06: 311 missing values (proposed)

- Replace missing or blank `status_notes` with `No note`.
- Preserve missing values in `complaint_type`, `status`, `service_name` and `agency_responsible`;
  do not create an `Unknown` complaint category.
- Keep missing addresses, coordinates, typed ZIP codes, districts and close times missing; open
  requests legitimately have no `closed_datetime`.
- Write pre-fill missing counts, percentages and per-column strategies to
  `results/tables/missing_values_311.csv`.

## D09: Text processing and text features (proposed)

Reviews used (counts from row_counts.csv):
- 965,305 reviews of the Philadelphia businesses (ACQ_REVIEWS).
- 1,539 reviews of the 22 duplicate listings moved to the kept listing (business_id_map.csv, D07).
- 1,379 exact repeats dropped (same business and same text), leaving 963,926.
- 308,990 reviews from 2018 onwards kept (D13). 60 of them have under 5 words; they are kept.

Preprocessing: lower case; regex tokenizer (letters only); NLTK English stopwords and one-letter
tokens removed; WordNet lemmatizer (noun forms, so rats becomes rat and mice becomes mouse).
One-letter words are also dropped after lemmatizing, because WordNet turns "us" into "u".

cleanliness_rate (BUSINESS_TEXT):
- A review mentions cleanliness if any of its lemmatized words is on CLEANLINESS_WORDS in
  config.py (32 words): clean, cleaner, cleanest, cleaned, cleaning, cleanly, cleanliness, unclean,
  dirty, dirtier, dirtiest, filthy, filth, gross, trash, garbage, litter, smell, smelled, smelly,
  stink, stinky, rat, mouse, roach, cockroach, bug, sanitary, unsanitary, hygiene, hygienic,
  unhygienic. The lemmatizer handles nouns only, so verb and adjective forms (cleaning, cleaned,
  dirtier, smelled) are listed. "Dirt" is left out because reviews mostly use it in "dirt cheap".
  "Cleaner" also matches dry cleaners, which does not affect RQ4 (restaurants only).
- A mention counts whether it is praise or complaint, with no negation rule (agreed by Sarah, Sat 28).
  The report states this as a limitation: the rate measures how often cleanliness comes up, not
  whether the business is clean.
- cleanliness_rate = reviews with a mention / all reviews in the window, only for businesses with
  at least 10 reviews from 2018 onwards: 5,503 businesses, median rate 0.077 (0.067 with the
  first, 18-word list). 924 businesses (16.8%) have a rate of 0: none of their reviews in the window
  mention cleanliness. The profile notebook counted 5,509 before the duplicate map and the
  repeat-review step.
- parking_rate was dropped in review of #3, because no research question uses it.

Category keywords (results/tables/category_keywords.csv): TF-IDF on the preprocessed reviews
(scikit-learn, min_df 5, max_features 5,000). For each category group, a word is ranked by its
mean TF-IDF in the group's reviews minus its mean in all other groups' reviews, so the list shows
words typical of the group rather than words common to every review. Top 10 per group. Other is
left out: its 9 businesses have no category labels. Words only, no review text.

Complaint summaries (results/tables/complaint_summaries.csv): the 311 file has no free-text
description (subject is empty), so each complaint type is summarized from its labels and outcomes:
words and two-word phrases from the complaint_type and service_name labels (stopwords removed;
a term is kept only if its labels cover at least 10% of the type's complaints), number of
complaints, top 3 ZIP codes, most common status note other than No note, and median days to close
(closed complaints only). Service Not Needed rows are left out. Counts only, no addresses.

## D10: Strategy A distance and radius (proposed)

Use a BallTree with the haversine metric on latitude/longitude in radians; convert angular
distances to metres using the mean Earth radius. Use 100 m as the primary definition of nearby.
Also report 50 m to test immediate proximity, 200 m to capture a wider walkable nearby area, and
400 m to check the broader neighbourhood scale. The radius summary is written locally to
`results/tables/strategy_a_radius.csv` and is not committed (D15).

## D13: Time mismatch (proposed)

Yelp reviews run from 2005 to January 2022 and the 311 data is from 2025, so some businesses have
closed or opened since. We treat Yelp as the long-run business environment of each area, not as a
list of businesses open in 2025. Checks: RQ2 to RQ4 are re-run with open businesses only
(`is_open == 1`), and text features use reviews from 2018 onwards. If a result changes in the
open-only run, the report says so. Optional: a 2021 robustness check (P8).

## D14: Large review file (evidence)

- The review file (about 5 GB, 6,990,280 reviews) is read in chunks of 200,000 rows; each chunk is
  filtered to the Philadelphia business IDs and only matching rows are kept.
- Result: 965,305 reviews (13.8%), saved as `data/processed/yelp_reviews_philly.parquet`.
- The 50,000-review sample was used for exploration only, never for results.

## D18: Statistical tests (proposed)

See `docs/analysis_plan.md`, section 4. Every finding in `results/tables/findings.csv` is labelled
`descriptive` or `statistically supported`; only findings with a test and p < 0.05 get the second label.

## D20: Match definition and comparison (open)

For Strategy A, a complaint is matched when at least one business is within 100 m. MATCH_A stores
up to five nearest businesses for each located complaint, ranked by distance, with distance, open
status and the within-radius count so the nearest-business and open-only analyses can filter
consistently.

## D21: Complaint groups (proposed)

Fixed lists in `src/config.py` (`BUSINESS_RELATED_TYPES`, `NON_BUSINESS_TYPES`, `SANITATION_TYPES`),
so every stage uses the same definitions. Most complaint types are in neither group (for example
Abandoned Vehicle, Rubbish Collection, Graffiti Removal and Property Maintenance), because they are
mostly about households, streets and buildings.
Full lists and row counts: `docs/analysis_plan.md`, section 2.

## D16: Areas (agreed, pull request #2)

Henrietta added four OpenDataPhilly boundary files: city limits (1 shape, 368.6 km²), ZIP codes (48),
2024 council districts (10) and neighborhoods (159), all in EPSG:4326 with no invalid shapes. The ZIP
polygons cover the whole city. In review we found PO-box ZIPs (and the placeholder 88888) with no polygon,
so ZIP and district are assigned by location for both datasets (D04, P2 and S7), and 70 Yelp
businesses outside the city limits are dropped in S4 (acquire.py, D01).

## D22: Clustering (proposed)

The brief's learning outcomes include clustering, so we do two small analyses: a check of our
category groups (does k-means on the Yelp category labels agree with D08?) and a grouping of ZIPs by
their complaint mix for RQ1. Method, outputs and owners: `docs/analysis_plan.md`, section 5.

**Result of (a), S7.** k = 8, one cluster per group that has labelled businesses (the 9 Other
businesses have no labels and are left out). Over 10 fixed seeds the adjusted Rand index is 0.301 for
the selected (lowest-inertia) run, median 0.351, range 0.214 to 0.523. The check supports the
Nightlife & Bars group (its own cluster: 1,324 of 1,488 businesses), and the Food, Beauty and Home
groups, which k-means splits into sub-types (Food into restaurants 2,631, coffee and bakeries 2,347
and pizza 761; Beauty into hair 460 and nails 439; Home & Local Services 913 in their own cluster).
It does not support separating Retail, Health & Medical, Automotive and Leisure & Culture: most of
these sit in one mixed cluster of 5,377 businesses. We keep the D08 groups, because they are needed to
link complaint types to business types (D11), and report this as a limitation: those four groups are
defined by the priority rule, not by distinct label patterns. Tables:
`results/tables/category_cluster_check.csv` and `category_cluster_summary.csv`.
