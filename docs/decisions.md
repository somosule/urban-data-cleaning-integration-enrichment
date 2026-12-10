# Decisions log

Every design choice, who owns it and its status. The owner proposes with evidence in a pull request;
the team agrees in review. The report states each decision and its reason.

Status: **Open** (not yet proposed), **Proposed** (evidence in a pull request, waiting for the team),
**Agreed** (accepted in review).

| ID | Decision | Owner | Decide by | Task | Status |
|---|---|---|---|---|---|
| D00 | Research questions: four questions, RQ1 to RQ4 (below; full method in docs/analysis_plan.md) | Sarah | Fri 27 Nov | S3 | Agreed |
| D01 | Study area by location: a business is in Philadelphia if its coordinates fall inside the official City Limits boundary (14,565 of 150,346). The same location rule is used for the 311 data. Rejected: the address rule (city Philadelphia, state PA, ZIP 191xx: 14,504, missing 131 businesses inside the city with misspelled or neighbourhood city names and keeping 70 outside it) and a lat/lon box (20,238; suburbs and Camden NJ). How: city_limits.geojson is the city's official boundary from OpenDataPhilly (a polygon of hundreds of corner coordinates; not drawn by us); geopandas turns each latitude/longitude into a point and a spatial join (predicate "within") tests whether it falls inside. Yelp businesses outside are dropped; 311 complaints outside keep their row with the location set to missing (D03) | Sarah | Sat 28 Nov | S4 | Agreed |
| D02 | 311 column check: all 18 expected columns present; 2 extra (service_type kept as the complaint type; gdb_geomattr_data 100% empty, dropped); subject 100% empty, dropped; column order differs (no effect) | Sarah | Fri 27 Nov | S4 | Agreed |
| D03 | Invalid locations: non-numeric, missing, zero, swapped or outside the City Limits boundary coordinates become missing. Flag closures completed within 60 seconds as `auto_closed`; flag durations above Q3 + 3 x IQR as `close_outlier` | Patrick | Sat 28 Nov | P2 | Agreed |
| D04 | ZIP codes: retain the cleaned typed value as `zipcode_typed`; assign `zipcode` and district from point-in-polygon boundary joins. Non-191 typed ZIPs do not override location-based ZIPs | Patrick | Sat 28 Nov | P2 | Agreed |
| D05 | 311 duplicates: exclude Information Requests by `service_name` (285,476 rows); deduplicate same complaint type + address + Eastern-time day, keeping earliest request (9,061 duplicates removed) | Patrick | Sat 28 Nov | P2 | Agreed |
| D06 | 311 missing values: replace blank `status_notes` with `No note`; preserve missing `complaint_type`, `status`, `service_name` and `agency_responsible`; report missingness by column | Patrick | Sat 28 Nov | P2 | Agreed |
| D07 | Yelp duplicate listings: same name and address after removing punctuation and case; keep the open listing, then the one with more reviews, then the first ID; listings with no address are not checked. 22 removed (14,565 to 14,543); removed IDs mapped in business_id_map.csv | Sarah | Sun 29 Nov | S7 | Agreed |
| D08 | Yelp category groups: 8 groups plus Other, assigned by a priority rule (first matching group in config.CATEGORY_GROUPS), with an is_<group> flag for every group a business belongs to. Food 6,008, Home 1,919, Retail 1,794, Nightlife 1,488, Beauty 1,139, Leisure 804, Health 719, Automotive 663, Other 9 (no labels). How the groups were built, from the labels up: the categories column holds over a thousand labels, several per business; Yelp files them under 22 parent categories (Restaurants, Food, Nightlife, Shopping, Beauty & Spas ...); parents describing the same kind of business were merged (Restaurants + Food) and small ones combined (Home, Local, Professional and Financial Services, Real Estate; Arts & Entertainment, Active Life, Hotels & Travel) so every group has enough businesses for RQ3; common specific labels (Pizza, Barbers) place businesses with no parent label (GROUP_LABELS in src/clean_yelp.py). The priority order is a tie-breaker, not a ranking by size: it only decides where a business whose labels match several groups goes. Nightlife is first, so every business with a bar-type label counts as Nightlife (1,488 is every such business); most food businesses have no bar label, so Food stays the largest. Checked by clustering (D22a) | Sarah | Sun 29 Nov | S7 | Agreed |
| D09 | Text processing and text features: reviews from 2018 onwards after the duplicate-listing map and exact repeats; lower case, regex tokens, NLTK stopwords, WordNet lemmas; cleanliness_rate = share of a business's reviews mentioning a cleanliness word (praise or complaint), for businesses with 10+ such reviews (5,503; median 0.077; 924 at 0); top TF-IDF keywords per category group; complaint summaries from the 311 labels | Henrietta | Mon 30 Nov | H5 | Agreed |
| D10 | Strategy A: haversine distance (BallTree); main radius 100 m; RQ3 and RQ4 re-run once at 200 m; complaints matched at 50, 100, 200 and 400 m reported as a coverage table | Patrick | Tue 1 Dec | P3 | Agreed |
| D11 | Strategy B: TF-IDF (unigrams and bigrams, H5's preprocess_text) on complaint text = label + its keyword-map keywords, and category-group text = the group's Yelp labels (D08) + the keywords of the map rows linked to it; cosine similarity (Jaccard as a check); a type matches its best group if similarity is at least 0.2 (checks at 0.1 and 0.3); 'No related category' types and types not in the map never match. Labels alone matched 0 of 41 types | Patrick | Tue 1 Dec | P4 | Agreed |
| D12 | Strategy C: candidates are businesses within 100 m whose category passes the 0.2 threshold; score = similarity x (1 - distance / 100 m); the highest score wins | Patrick | Tue 1 Dec | P5 | Agreed |
| D13 | Time mismatch: Yelp treated as the long-run business environment; RQ2 to RQ4 re-run with open businesses only; text features use reviews from 2018 onwards | Sarah | Mon 30 Nov | S6 | Agreed |
| D14 | Reading the large review file: stream in chunks of 200,000 and keep reviews of the Philadelphia businesses only (965,305 of 6,990,280) | Sarah | Fri 27 Nov | S4 | Agreed |
| D15 | Official run and final dataset: run the full pipeline once, on Tue 1 Dec evening once every code task is merged (Wed 2 Dec if code complete slips); tables (CSV) and figures (PNG) are made locally and used in the report only. Nothing is committed under data/ or results/ (no sample, tables, figures, 311 or boundary files): GitHub holds the code and the README, which says how to download every dataset and reproduce every result. Confirmed by Dr Khan by email, Mon 30 Nov. If a bug is found after the official run: fix it in a reviewed pull request, re-run the whole pipeline (never one stage on its own), tag the commit code-complete-2, and the report states which run its numbers come from. The README lists the commands and the expected counts | Sarah | Mon 30 Nov | S20, S21 | Agreed |
| D16 | Areas: ZIP codes (48), 2024 council districts (10) and neighborhoods (159, added Tue 1 Dec in S23). Boundary files from OpenDataPhilly in data/raw/boundaries/ | Henrietta | Fri 27 Nov | H3 | Agreed |
| D17 | Yelp missing values and invalid locations: flagged, never filled in; nothing dropped in S7 (strategy per column in missing_values_yelp.csv). ZIP and district come from location for all 14,543 businesses; 979 typed ZIPs disagree with the map and are kept as zipcode_typed. Businesses outside the City Limits were already dropped in S4 (D01) | Sarah | Sun 29 Nov | S7 | Agreed |
| D18 | Statistical tests: Spearman and log-log OLS on log(1 + rate) (RQ2), chi-square with standardized residuals and Cramér's V (RQ3), Spearman (RQ4), counting sanitation complaints within 100 m of each restaurant; RQ1 descriptive; "statistically supported" means p < 0.05 | Sarah | Sat 28 Nov | S6 | Agreed |
| D19 | Instructor access: invite to the private repo (Yelp's terms rule out a public repo) | Sarah | Mon 30 Nov | A3 | Agreed |
| D20 | Match: A = at least one business within 100 m; B = best category similarity at least 0.2; C = at least one business within 100 m passing 0.2. Compared on the same located complaints by match rate, agreement (A's nearest and C's top business in the same category group) and a hand check of 20 C matches (H8). RQ3 and RQ4 use Strategy A only (location), because B and C choose businesses by category similarity, which would make the RQ3 test circular; the optional Strategy C rerun of RQ3 is descriptive, with no test | Patrick | Tue 1 Dec | P4, P5 | Agreed |
| D21 | Complaint groups: business-related, non-business (comparison) and sanitation lists, fixed in config.py | Sarah | Fri 27 Nov | S3 | Agreed |
| D22 | Clustering: (a) TF-IDF and k-means on business category labels, compared with the rule-based groups (ARI): done in S7, k = 8, ARI 0.301 for the selected seed (median 0.351, range 0.214 to 0.523 across 10 seeds); (b) k-means on each ZIP's complaint mix, k from 3 to 6 by silhouette score (H6): k = 3, silhouette 0.28. Why: (a) is a check, because the groups are our judgement, so we test them against groups the data finds without being told ours; (b) is discovery, finding which areas share a complaint mix without deciding the types in advance | Sarah, Henrietta | Sun 29 Nov | S7, H6 | Agreed |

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

## D03: 311 locations and closure flags (agreed)

- Parse coordinates as numbers; zero coordinates, swapped latitude/longitude, missing or
  non-numeric coordinates, and points outside the City Limits polygon have both coordinates
  set to missing. `has_location` reflects the resulting point-in-polygon validation.
- `auto_closed` is true when the elapsed request-to-close time is from 0 through 60 seconds.
- `close_outlier` is true when the elapsed time exceeds Q3 + 3 x IQR, calculated over rows with
  valid request and close timestamps.
- Boundary-file or spatial-join failures are errors; the pipeline does not substitute a bounding box.

## D04: 311 ZIP codes and districts (agreed)

- Preserve the cleaned raw ZIP as `zipcode_typed` (five-digit text; invalid and non-191 values are
  missing). This is a diagnostic field, not the area-join key.
- Assign `zipcode` and `district` from the complaint's coordinates using the ZIP and council
  district polygons. Both joins use the configured boundary-column rename map.
- The polygon-derived ZIP is the analysis key, including for complaints whose typed ZIP is absent
  or invalid. A point outside a polygon has no assigned value.

## D05: Information Requests and duplicates (agreed)

- Exclude rows whose `service_name` is `Information Request` before other row-level cleaning:
  285,476 rows are removed, leaving 233,365 complaints.
- Deduplicate by normalized `complaint_type`, normalized address, and Eastern-time calendar day;
  retain the earliest `requested_datetime`. Rows missing a key are retained, not deduplicated.
- Result: 9,061 duplicate rows removed; 224,304 rows remain.

## D06: 311 missing values (agreed)

- Replace missing or blank `status_notes` with `No note`.
- Preserve missing values in `complaint_type`, `status`, `service_name` and `agency_responsible`;
  do not create an `Unknown` complaint category.
- Keep missing addresses, coordinates, typed ZIP codes, districts and close times missing; open
  requests legitimately have no `closed_datetime`.
- Write pre-fill missing counts, percentages and per-column strategies to
  `results/tables/missing_values_311.csv`.

## D09: Text processing and text features (agreed)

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

## D13: Time mismatch (agreed)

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

## D18: Statistical tests (agreed)

See `docs/analysis_plan.md`, section 4. Every finding in `results/tables/findings.csv` is labelled
`descriptive` or `statistically supported`; only findings with a test and p < 0.05 get the second label.

## D21: Complaint groups (agreed)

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

Neighbourhoods (S23, Tue 1 Dec): kept rather than dropped, because the brief allows ZIP,
neighbourhood or council district and neighbourhoods give the most detailed picture. Each complaint
and business gets a `neighborhood` column by the same point-in-polygon rule as ZIP and district (C1),
with `LISTNAME` renamed on load. Points in no polygon stay missing (C6). ZIP codes and districts remain
the units for the tests (RQ1, RQ2); with 159 small areas, neighbourhood results are descriptive only.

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


## D10, D11, D12, D20: Integration strategies (agreed Tue 1 Dec)

Settings are in src/config.py (C2); match counts come from the official run.

- **D10 Strategy A.** Haversine distance with a BallTree: exact distances on latitude and longitude
  without reprojecting, and fast for 223,000 complaints. Main radius 100 m: about one city block, close to the
  typical distance from a complaint to its nearest business (119 m in profiling). The radius is tested two ways:
  a coverage table (share of complaints with at least one business within 50, 100, 200 and 400 m) and one
  re-run of RQ3 and RQ4 at 200 m. Only one setting changes in the re-run (C12), so any change in a finding can
  be traced to the radius.
- **D11 Strategy B.** 311 complaint labels and Yelp category labels share almost no words ("Sanitation Violation"
  against "Restaurants, Bakeries, Pizza"): comparing the labels alone matched 0 of the 41 complaint types (every score
  below 0.07). The keyword map (#5) is the bridge between the two vocabularies, so it feeds B: each complaint type's text
  is its label plus its keyword-map keywords, and each category group's text is its Yelp labels (clean_yelp.GROUP_LABELS,
  D08) plus the keywords of the map rows linked to it. Text is processed with H5's preprocess_text (stopwords removed,
  lemmas), so B uses the same text processing as the reviews. TF-IDF (unigrams and bigrams, the same set-up for B and C,
  C10), cosine similarity; Jaccard is reported as a check. Result: all 7 business-related types score 0.24 to 0.32;
  6 of 7 match the map's first-choice group (Illegal Dumping goes to Home & Local Services, its second choice); the 34
  unrelated types all score 0.11 or less. A threshold of 0.2 separates them; at 0.1 one unrelated type would pass and at
  0.3 six of the seven real links would be lost, so 0.2 is the main threshold and 0.1 and 0.3 are the checks.
  'No related category' types never match (C9), and neither do the 44 complaint types not in the map: their text
  is the label alone, so a shared word can pass 0.2 by coincidence (Service Not Needed matched Home & Local Services
  through 'Services'; it is not a complaint, C7). Because the map feeds B, agreement with the map is not an independent
  check; the independent evidence is that no unrelated type reaches the threshold, Jaccard against cosine, and the hand
  check of 20 Strategy C matches (H8).
- **D12 Strategy C.** Candidates must pass both strategies: within 100 m (A) and a category similarity of at
  least 0.2 (B). Score = similarity x (1 - distance / 100 m), so closeness and relevance must both be high; a
  business next to the complaint keeps its full similarity and one at 100 m scores 0. There is no extra weight to
  choose, and C uses the same radius and threshold as A and B (C2).
- **D20 Comparison.** All three strategies are compared on the same complaints, those with a location (C8):
  share of complaints matched; agreement between A's nearest business and C's top business (same category group);
  and a hand check of 20 Strategy C matches (H8), so the comparison rests on more than a count.
- **Which strategy feeds which research question.** RQ1 and RQ2 use no matching (RQ1 uses complaints only;
  RQ2 counts complaints and businesses per ZIP code by location). RQ3 and RQ4 use Strategy A only: it links a
  complaint to a business by location alone, without looking at complaint types or categories. B and C choose
  businesses partly because their category is similar to the complaint type, so using them to test whether
  complaint types differ by business category (RQ3) would find a relationship the matching built in: the test
  would be circular. B and C answer the Phase 3 question (which linking method gives the most plausible matches)
  through the comparison above. The optional rerun of RQ3 with Strategy C is reported as a descriptive comparison
  (how the picture changes when relevance is added to distance), with no significance test.

## Analysis choices (agreed Tue 1 Dec; part of D18)

- **RQ2 zeros.** Some ZIP codes may have no businesses or very few complaints, and log(0) is undefined.
  The log-log regressions use log(1 + rate) for both variables (config.RATE_LOG_OFFSET), so every ZIP stays in
  and none is dropped silently. Spearman needs no change (it uses ranks). The check that drops ZIPs under
  1 km2 (config.MIN_AREA_KM2) stays.
- **RQ4 direction.** RQ4 asks how many sanitation complaints are near each restaurant, so the count is made
  around each restaurant: sanitation complaints within 100 m (and 200 m for the check), using the same haversine
  BallTree as Strategy A. Counting from MATCH_A (each complaint's 5 nearest businesses) would undercount in
  busy areas, where a restaurant can be within 100 m of a complaint without being one of its 5 nearest.
- **Study period.** Calendar 2025 in Eastern time (config.STUDY_YEAR). The city's file follows UTC days, so it
  includes 36 complaints from the evening of 31 Dec 2024, which are excluded from every research question, and it
  ends at 7 p.m. on 31 Dec 2025.

---

## Consistency rules (agreed Mon 30 Nov; checked at code complete, S10)

Every rule is applied the same way in cleaning, integration and analysis. Each has a reason.

| Rule | What it says | Why |
|---|---|---|
| C1 | One location rule: a point is in Philadelphia if it is inside the City Limits boundary (D01, D03); ZIP code, council district and neighbourhood come from location for both datasets (D04, D16, D17). | Both datasets must define Philadelphia and its areas the same way, or matches and rates per area would compare different places. |
| C2 | Every setting is defined once, in config.py (radius, projection, seed, review window, minimum reviews, review TF-IDF settings, complaint groups, category groups). | Changing a setting in one place changes it everywhere; no stage can silently use a different value. |
| C3 | Exact complaint_type labels everywhere (trimmed, no title case). | Title case changed 11,865 labels and broke the joins to the keyword map and the D21 lists. |
| C4 | The 8 category groups and the priority rule (D08) everywhere; Other is never matched. | One group per business means no business is counted twice; Other has no category labels to match on. |
| C5 | The duplicate-listing map (D07) is applied wherever business_id is used (reviews in H5, matches in P3 to P5). | Otherwise reviews and matches of a removed listing would be lost or counted twice. |
| C6 | Missing values are flagged or labelled, never invented, in both datasets (D06, D17). The one label is status_notes = 'No note' (D06). | An invented value would create patterns that are not in the data. 'No note' is a label, not a guess: it records that the agency wrote nothing. |
| C7 | Service Not Needed requests are flagged (is_service_not_needed) and left out of every complaint analysis (D05). | They are not complaints (instructor guidance); flagging keeps the row counts traceable. |
| C8 | Strategies A, B and C are compared on the same complaints, those with a location (has_location True); B on all complaints is reported as an extra. | A fair comparison needs the same set of complaints for each strategy. |
| C9 | 'No related category' complaint types stay unmatched in both B and C. | Forcing them into a group would invent links between complaints and businesses. |
| C10 | B and C use the same TF-IDF set-up for the complaint and category labels (defined once in config.py by P4) and cosine similarity (D11). The H5 review keywords keep their own settings (review text is a different, much larger corpus). | Differences between B and C then come from the strategy, not from the text set-up; one setting for two very different corpora would not fit either. |
| C11 | Every strategy's output keeps is_open, so RQ2 to RQ4 can be re-run with open businesses only (D13). | The time mismatch affects every result that uses businesses, not just one. |
| C12 | Sensitivity checks change one thing at a time from the main specification (radii 50, 200, 400 m; open-only; thresholds) and are labelled as checks. | Any change in a result can then be traced to that one choice. |
| C13 | Eastern time (America/New_York) for every date, day and hour. | UTC timestamps would move late-evening complaints to the next day. |
| C14 | No results are committed (D15); every figure follows the figure standard. | Yelp's terms and the instructor's guidance; the report shows the results. |
