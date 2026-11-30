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
| D03 | Invalid locations: swapped, zero or outside the city | Patrick | Sat 28 Nov | P2 | Open |
| D04 | ZIP codes: format and invalid values. Proposed in review of H3: assign ZIP and district by location (point in polygon) for both datasets; keep the typed ZIP as `zipcode_typed` | Patrick | Sat 28 Nov | P2 | Open |
| D05 | 311 duplicates: what counts as the same event; excluding Information Requests by `service_name` (285,476 rows; 18 have a blank `service_type`) | Patrick | Sat 28 Nov | P2 | Open |
| D06 | 311 missing values: strategy per column | Patrick | Sat 28 Nov | P2 | Open |
| D07 | Yelp duplicate listings: same name and address after removing punctuation and case; keep the open listing, then the one with more reviews, then the first ID; listings with no address are not checked. 22 removed (14,565 to 14,543); removed IDs mapped in business_id_map.csv | Sarah | Sun 29 Nov | S7 | Agreed |
| D08 | Yelp category groups: 8 groups plus Other, assigned by a priority rule (first matching group in config.CATEGORY_GROUPS), with an is_<group> flag for every group a business belongs to. Food 6,008, Home 1,919, Retail 1,794, Nightlife 1,488, Beauty 1,139, Leisure 804, Health 719, Automotive 663, Other 9 (no labels). Checked by clustering (D22a) | Sarah | Sun 29 Nov | S7 | Agreed |
| D09 | Text processing steps and text feature(s), including the cleanliness word list | Henrietta | Mon 30 Nov | H5 | Open |
| D10 | Strategy A: distance metric and radius | Patrick | Sun 29 Nov | P3 | Open |
| D11 | Strategy B: keyword map, features and similarity measure | Patrick | Mon 30 Nov | P4 | Open |
| D12 | Strategy C: combining proximity and similarity | Patrick | Tue 1 Dec | P5 | Open |
| D13 | Time mismatch: Yelp treated as the long-run business environment; RQ2 to RQ4 re-run with open businesses only; text features use reviews from 2018 onwards | Sarah | Mon 30 Nov | S6 | Proposed |
| D14 | Reading the large review file: stream in chunks of 200,000 and keep reviews of the Philadelphia businesses only (965,305 of 6,990,280) | Sarah | Fri 27 Nov | S4 | Proposed |
| D15 | Official run and final dataset (proposed: commit a 1,000-row sample and summary, not the full file) | Sarah | Mon 30 Nov | A3 | Proposed |
| D16 | Areas: ZIP codes (48) and 2024 council districts (10); neighborhoods (159) if time allows. Boundary files from OpenDataPhilly in data/raw/boundaries/ | Henrietta | Fri 27 Nov | H3 | Agreed |
| D17 | Yelp missing values and invalid locations: flagged, never filled in; nothing dropped in S7 (strategy per column in missing_values_yelp.csv). ZIP and district come from location for all 14,543 businesses; 979 typed ZIPs disagree with the map and are kept as zipcode_typed. Businesses outside the City Limits were already dropped in S4 (D01) | Sarah | Sun 29 Nov | S7 | Agreed |
| D18 | Statistical tests: Spearman and log-log OLS (RQ2), chi-square with standardized residuals and Cramér's V (RQ3), Spearman (RQ4); RQ1 descriptive; "statistically supported" means p < 0.05 | Sarah | Sat 28 Nov | S6 | Proposed |
| D19 | Instructor access: invite to the private repo (Yelp's terms rule out a public repo) | Sarah | Mon 30 Nov | A3 | Proposed |
| D20 | Definition of a match for Strategies A, B and C, and how the strategies are compared | Patrick | Mon 30 Nov | P4 | Open |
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
