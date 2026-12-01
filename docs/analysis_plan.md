# Analysis plan

Owner: Sarah (S6). Used by: Henrietta (H6 analysis.py, H7 figures), Patrick (P3 to P5 match tables).
Decisions: D00 (research questions), D13 (time mismatch), D16 (areas), D18 (statistical tests), D21 (complaint groups), D22 (clustering).

This file says what each research question means, which data answers it, how it is tested and
which chart goes in the report. If you change a method, change it here first.

---

## 1. The research questions

| # | Question | Type of answer |
|---|---|---|
| RQ1 | How concentrated are 2025 complaints, where are they, and how do they vary through the year? | Descriptive |
| RQ2 | Do ZIP codes with higher business density have more complaints per km², and is the link stronger for business-related complaints than for other complaints? | Statistically supported |
| RQ3 | Does the mix of complaint types differ by the category of the nearest business? | Statistically supported |
| RQ4 (secondary) | Among restaurants, do businesses whose reviews mention cleanliness more often have more sanitation complaints nearby? | Statistically supported |

RQ1 to RQ3 cover the three analyses the brief lists in Phase 4 (hotspots, business density vs
complaint frequency, complaint patterns near different business categories). RQ4 uses the review
text feature from H5, so the NLP feeds into a finding rather than only into the pipeline.

The brief asks us to say clearly which findings are descriptive and which are statistically
supported. Every row in `results/tables/findings.csv` carries one of those two labels (section 5).

---

## 2. Shared rules for all four questions

**Which complaints count.** "Real complaints" are the cleaned 311 rows (CLEAN_311) after:
- Information Requests removed by `service_name` (D05; 285,476 rows, 55% of the file). Filtering on
  `service_type` would miss 18 of them, which have a blank `service_type`,
- "Service Not Needed" removed (2,172 rows; it records an outcome, not a problem),
- duplicates removed (D05; same complaint type, address and Eastern-time day).

Rows without a valid location are kept for counts by type and month, but left out of anything
that needs a place (maps, ZIP rates, distances).

**Complaint groups (D21).** Two fixed lists, stored in `src/config.py` so everyone uses the same ones:

| Group | Complaint types (service_type) | Rows before cleaning |
|---|---|---|
| Business-related | Sanitation Violation, Dumpster Violation, Illegal Dumping, Short Dumping, Unlicensed Business Complaint, Vendor Complaint, Restaurant or Commercial Complaint | 36,532 |
| Non-business (comparison) | Pothole Repair, Street Light Outage, Alley Light Outage, Traffic Signal Emergency, Stop Sign Repair, Street Trees, Icy Road Surface, Inlet Cleaning, Cave-In Repair, Ditch Repair, Hydrant Knocked Down | 39,004 |
| Sanitation (RQ4 only) | Sanitation Violation, Dumpster Violation, Illegal Dumping, Short Dumping | 30,898 |

Most complaint types are in neither group, including the largest: Abandoned Vehicle, Rubbish
Collection, Recyclables Collection, Graffiti Removal (9,867), Property Maintenance and Vacant Lot.
They are mostly about households, streets and buildings, so they would blur the comparison. They
still count in RQ1, RQ3 and the ZIP clusters.
Counts are before deduplication and location checks; the report uses the after-cleaning counts.

**Areas.** ZIP code is the main unit (48 ZIP areas in the boundary file; enough for correlation
tests). Council district (10) is a second view for maps only: 10 areas are too few for a test.
Areas in km² are calculated in analysis.py (H6) from the ZIP and district boundary files (H3, D16),
measured in a projected coordinate system in metres (EPSG:32618), not in latitude and longitude.

**ZIP and district come from location, for both datasets.** Every complaint and business gets its
`zipcode` and `district` from the boundary polygon its point falls in (point in polygon), not from
the typed ZIP code. The typed ZIPs include PO-box and single-building ZIPs, and the placeholder 88888, with no area on the map
(13 complaints, for example 19110 and 19108, and 118 businesses, mostly 19176 and 19195), so this is
the only way both datasets line up on the same 48 areas. The typed ZIP is kept as `zipcode_typed`
for reference. When the boundary files are loaded, their columns are renamed to ours
(`CODE` to `zipcode`, `DISTRICT` to `district`, `LISTNAME` to `neighborhood`); the files in
`data/raw/boundaries/` are never edited.

**Businesses.** CLEAN_BUSINESS (S7): the 14,565 businesses inside the City Limits boundary (D01;
selected by location in acquire.py, the same rule as the 311 data), duplicates removed, each with
one category group (D08).

**Time mismatch (D13).** Yelp ends in January 2022 and the complaints are from 2025. We treat Yelp
as the long-run business environment of each area, not as a list of businesses open in 2025.
Two checks: (1) every RQ2 to RQ4 result is re-run with open businesses only (`is_open == 1`);
(2) RQ4 uses reviews from 2018 onwards only. If a result changes direction in the open-only run,
the report says so.

---

## 3. Two tables answer everything

Build these once; every chart and test is a filter on one of them.

**Area table** (`results/tables/area_summary.csv`, one row per ZIP, and a second file per district):

| Column | Meaning |
|---|---|
| `zipcode` (or `district`) | area ID |
| `area_km2` | land area in km² |
| `complaints`, `complaints_business`, `complaints_non_business` | counts of real complaints with a location |
| `complaints_per_km2`, `business_complaints_per_km2`, `non_business_complaints_per_km2` | the rates above divided by area |
| `businesses`, `businesses_open` | all and open-only businesses |
| `businesses_per_km2`, `businesses_open_per_km2` | density |
| `n_<category_group>` | businesses in each category group |

It holds counts per area only; like every result it is made locally and not committed (D15).

**Nearest-business table** (`data/processed/complaint_nearest.pkl`, one row per complaint with a location; not committed):

| Column | Meaning |
|---|---|
| `service_request_id` | complaint ID |
| `complaint_type`, `zipcode`, `month` | from CLEAN_311 |
| `nearest_business_id`, `nearest_distance_m` | the closest business (from MATCH_A, rank 1) |
| `nearest_category_group` | its category group, or `No business within 100 m` if the closest is further than 100 m |
| `n_within_100m`, `n_within_200m` | how many businesses are within each radius |
| `nearest_is_open` | for the open-only check |
| `top_c_business_id`, `top_c_category_group` | Optional: Strategy C's top-ranked business (P5), for the RQ3 comparison |

---

## 4. Each question in detail

### RQ1: How concentrated are 2025 complaints, where are they, and how do they vary through the year?

**What it means.** Are complaints spread evenly across the city, or packed into a few areas, and
does this change by month or by complaint type?

**How we answer it.**
1. Complaints per km² by ZIP and by council district (area table).
2. Concentration: the share of all complaints that fall in the top 10% of ZIPs by complaint
   count. It reads as: "the top 5 of 48 ZIPs hold X% of complaints."
3. The same map for each of the top 4 complaint types, to see whether hotspots differ by type.
4. Monthly complaint counts, overall and for the top 5 complaint types (one groupby on `month`). Required.
5. Types of area: the ZIP clusters from section 5 (k-means on each ZIP's complaint mix), shown as a
   map, so RQ1 says not only where complaints are but what kinds of areas exist.

**Test.** None: this question is descriptive. We describe patterns; we do not claim they are
statistically different.

**Charts.** Choropleth of complaints per km² by ZIP (main figure); district map (appendix);
small multiples for the top 4 types; line chart of monthly counts; ZIP cluster map.
Hexbin heat map of located complaints (about 300 m hexagons, colour = complaints per hexagon, City Limits outline; 311 data only), to show hotspots finer than ZIP codes.

**Caveat.** Hotspots partly reflect where people live and travel, and who reports problems.
311 measures reported problems, not all problems.

---

### RQ2: Do ZIP codes with higher business density have more complaints per km², and is the link stronger for business-related complaints?

**What it means.** If businesses generate complaints (waste, dumping, vendors), complaints should
rise with business density, and more so for business-related complaints than for potholes or
street lights.

**Why the comparison matters.** Busy central areas have more of everything: people, traffic,
businesses and potholes. A single correlation could just mean "urban areas are urban", and we have
no population data to control for that. Running the same test for non-business complaints gives a
built-in comparison: if density relates equally to both, the link is general urban activity; if it
is clearly stronger for business-related complaints, that is evidence of a business link.

**How we answer it.**
1. From the area table: `businesses_per_km2` against `business_complaints_per_km2`, then against
   `non_business_complaints_per_km2`, then against all complaints.
2. Spearman rank correlation for each (does not assume a straight line; robust to Center City outliers).
3. Log-log OLS: `log(complaints_per_km2 + 1) ~ log(businesses_per_km2 + 1)`. The slope reads as an
   elasticity: "a 10% higher business density goes with an X% higher complaint rate."
4. Compare the two slopes with one stacked regression. Stack the two groups (48 ZIPs x 2 = 96 rows)
   with a flag `is_business` (1 for business-related complaints, 0 for non-business):
   `log(rate + 1) ~ log(businesses_per_km2 + 1) * is_business`. The interaction coefficient is the
   difference between the two slopes, and its p-value tests it directly. Each ZIP appears twice, so
   use standard errors clustered by ZIP. Report both slopes with 95% intervals as well, but the
   conclusion rests on the interaction test, not on whether the intervals overlap.
   Check: bootstrap the slope difference over the 48 ZIPs (1,000 resamples, `RANDOM_SEED`).
5. Re-run with open businesses only (D13).
6. Sensitivity: drop ZIPs smaller than 1 km² (tiny ZIPs give extreme rates) and check the result holds.

**Test and threshold (D18).** Spearman rho and OLS slope with p-values and 95% intervals; a result
is "statistically supported" at p < 0.05.

**Charts.** Scatter plot on log scales with both complaint groups in different colours and their
fitted lines.

**Caveats.** n is 48 ZIPs, so estimates are imprecise. Neighbouring ZIPs are similar
(spatial autocorrelation), which makes p-values look stronger than they are; we state this as a
limitation rather than model it. Correlation, not causation.

---

### RQ3: Does the mix of complaint types differ by the category of the nearest business?

**What it means.** Are complaints next to restaurants and bars a different kind of complaint
(for example more sanitation and dumping) from those next to shops or services, or next to no
business at all?

**How we answer it.**
1. Each complaint gets **one** category: `nearest_category_group` from the nearest-business table,
   with "No business within 100 m" as the baseline group. One category per complaint keeps the
   table simple; a complaint in Center City can have hundreds of businesses within 200 m.
2. Cross-table of complaint type (top 8 types plus "Other") by nearest category group.
3. Chi-square test of independence.
4. Standardized residuals: which cells are much higher or lower than expected
   (above +2 or below -2 is notable).
5. Cramér's V for the strength of the difference. With over 200,000 located complaints almost any
   difference is "significant", so V tells us whether it is large enough to matter
   (about 0.1 small, 0.3 medium, 0.5 large).
6. Optional: re-run using Strategy C's top-ranked business (`top_c_category_group`) and compare.
   Strategy C (P5) is due on the same day as H6, so this is done only if P5 is merged in time; if it
   is, it runs in the official run on Wed 2 Dec. Steps 1 to 5 use Strategy A only and do not wait for it.
7. Re-run with open businesses only (D13).

**Test and threshold (D18).** Chi-square p < 0.05 and Cramér's V reported; residual cells beyond ±2
named in the text.

**Charts.** Heatmap of standardized residuals for the top 10 complaint types by category group (more rows would not read clearly); stacked bar of
complaint mix per category group.

**Caveats.** "Nearest" is not "caused by"; a dumping complaint next to a restaurant may come from
a house. Category groups are our grouping (D08), so results depend on it.

---

### RQ4 (secondary): Among restaurants, do businesses whose reviews mention cleanliness more often have more sanitation complaints nearby?

**What it means.** Does what customers write in reviews line up with what the city hears about?
This links the NLP (review text) to the 311 data.

**How we answer it.**
1. Restaurants only (`category_group == "Food & Restaurants"`), so we compare like with like.
2. Only businesses with at least 10 reviews from 2018 onwards (`MIN_REVIEWS_FOR_FEATURES`,
   `REVIEW_START_YEAR`), so the rate is not based on two or three reviews.
3. `cleanliness_rate` from BUSINESS_TEXT (H5): the share of a business's reviews that mention
   cleanliness words (the word list is set in D09).
4. Sanitation complaints within 100 m of each business (counted from MATCH_A).
5. Spearman correlation between the two.
6. Because restaurants in busy areas have more complaints nearby whatever their reviews say,
   also report the correlation after dividing by `n_within_100m` businesses, or check it holds
   within ZIPs of similar density.

**Test and threshold (D18).** Spearman rho with p-value; p < 0.05.

**Charts.** Scatter (or binned means) of cleanliness rate against nearby sanitation complaints.

**Caveats.** A weak or null result is still a valid finding and is reported as such. Reviews end in
2022 (D13). Mentioning cleanliness can be praise or complaint; D09 decides whether we count
negative mentions only.

---

## 5. Clustering (D22)

The brief's learning outcomes include "similarity measures and clustering", and cluster plots are one
of its encouraged charts. Strategy B covers similarity; these two analyses cover clustering, one on
text (business categories) and one on areas (complaint mix). Both use k-means from scikit-learn with
`RANDOM_SEED` (42), so results repeat exactly.

### 5a. Category clustering check (Sarah, S7)

**Question it answers.** Do our rule-based category groups (D08) match the natural structure of
Yelp's category labels, or did our grouping force businesses together that do not belong together?

**How.**
1. One text per business: its Yelp category labels joined together
   (for example "Pizza, Italian, Restaurants").
2. TF-IDF on those texts (each label treated as one token, so "Food Trucks" stays together).
3. k-means with k equal to the number of category groups (`len(CATEGORY_GROUPS)`).
4. Crosstab of k-means cluster against rule-based `category_group`.
5. Agreement score: adjusted Rand index (ARI; 1 means identical groupings, 0 means no better than chance).
6. Name each cluster by its top 5 TF-IDF labels.

**Output.** `results/tables/category_cluster_check.csv` (the crosstab) and the ARI in `findings.csv`
(label `descriptive`). Report: one paragraph and the crosstab as a heatmap; any group that splits
across clusters, or any cluster that mixes groups, is discussed as a limitation of D08.

### 5b. ZIP clusters by complaint mix (Henrietta, H6 and H7)

**Question it answers.** What kinds of areas does Philadelphia have, by the problems residents
report? For example, sanitation-heavy, infrastructure-heavy or vehicle-heavy areas.

**How.**
1. From CLEAN_311 (real complaints with a location), the share of each ZIP's complaints in each of
   the top 8 complaint types plus "Other". Shares, not counts, so big ZIPs do not dominate.
2. k-means for k = 3 to 6 (`CLUSTER_K_RANGE`); pick k with the highest silhouette score and report it.
3. Name each cluster by the complaint types most above the city average in it.
4. Optional: compare clusters on business density from the area table (a short table of means).

**Output.** `results/tables/zip_clusters.csv` (`zipcode, cluster, cluster_name` plus the shares) and
a map of ZIPs coloured by cluster for RQ1. Label `descriptive`.

**Depends on.** Patrick's CLEAN_311 (P2) with location-based ZIPs. If P2 is late, this moves with it.

---

## 6. Findings table

`results/tables/findings.csv`, one row per finding, written by analysis.py:

| Column | Example (format only, not real results) |
|---|---|
| `rq` | RQ2 |
| `finding` | Business density is more strongly linked to business-related complaints than to other complaints |
| `statistic` | Spearman rho = 0.62 vs 0.41 |
| `p_value` | 0.001 |
| `effect_size` | slope 0.8 (95% CI 0.6 to 1.0) |
| `label` | `statistically supported` or `descriptive` |
| `robust_open_only` | yes / no |

Rule: a finding is `statistically supported` only if it has a test from section 4 with p < 0.05.
Everything else, including all of RQ1, is `descriptive`.

---

## 7. Who does what

| Step | Owner | Task |
|---|---|---|
| Boundary files | Henrietta | H3 |
| Areas in km² | Henrietta | H6 |
| Complaint groups in config.py | Sarah | S3 (this pull request) |
| Category groups | Sarah | S7 |
| Category clustering check (5a) | Sarah | S7 |
| ZIP and district by location (311) | Patrick | P2 |
| City Limits rule (Yelp) | Sarah | S4 (acquire.py) |
| ZIP and district by location (Yelp) | Sarah | S7 |
| MATCH_A with nearest 5 and counts within 100 m and 200 m | Patrick | P3 |
| Strategy C top-ranked business (optional RQ3 rerun) | Patrick | P5 |
| cleanliness_rate | Henrietta | H5 |
| Area table, nearest-business table, tests, findings.csv | Henrietta | H6 |
| ZIP clusters and cluster map (5b) | Henrietta | H6, H7 |
| Monthly time series (RQ1) | Henrietta | H7 |
| Final figures | Henrietta | H7 |
| Report sections and limitations | Sarah | S11 |
