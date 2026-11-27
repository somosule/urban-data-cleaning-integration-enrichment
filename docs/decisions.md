# Decisions log

Every design choice, who owns it and its status. The owner proposes with evidence in a pull request;
the team agrees in review. The report states each decision and its reason.

Status: **Open** (not yet proposed), **Proposed** (evidence in a pull request, waiting for the team),
**Agreed** (accepted in review).

| ID | Decision | Owner | Decide by | Task | Status |
|---|---|---|---|---|---|
| D00 | Research questions: four questions, RQ1 to RQ4 (below; full method in docs/analysis_plan.md) | Sarah | Fri 27 Nov | S3 | Proposed |
| D01 | Study area: city Philadelphia (ignoring case and spaces), state PA, ZIP starting 191 (14,504 of 150,346 businesses), then coordinates checked inside the official city boundary in clean_yelp. City name alone gives 14,577; a lat/lon box gives 20,238 (suburbs and Camden NJ), both rejected | Sarah | Fri 27 Nov | S4 | Proposed |
| D02 | 311 column check: all 18 expected columns present; 2 extra (service_type kept as the complaint type; gdb_geomattr_data 100% empty, dropped); subject 100% empty, dropped; column order differs (no effect) | Sarah | Fri 27 Nov | S4 | Proposed |
| D03 | Invalid locations: swapped, zero or outside the city | Patrick | Sat 28 Nov | P2 | Open |
| D04 | ZIP codes: format and invalid values | Patrick | Sat 28 Nov | P2 | Open |
| D05 | 311 duplicates: what counts as the same event; excluding Information Requests | Patrick | Sat 28 Nov | P2 | Open |
| D06 | 311 missing values: strategy per column | Patrick | Sat 28 Nov | P2 | Open |
| D07 | Yelp duplicate listings | Sarah | Sun 29 Nov | S7 | Open |
| D08 | Yelp category groups and the priority rule | Sarah | Sun 29 Nov | S7 | Open |
| D09 | Text processing steps and text feature(s), including the cleanliness word list | Henrietta | Mon 30 Nov | H5 | Open |
| D10 | Strategy A: distance metric and radius | Patrick | Sun 29 Nov | P3 | Open |
| D11 | Strategy B: keyword map, features and similarity measure | Patrick | Mon 30 Nov | P4 | Open |
| D12 | Strategy C: combining proximity and similarity | Patrick | Tue 1 Dec | P5 | Open |
| D13 | Time mismatch: Yelp treated as the long-run business environment; RQ2 to RQ4 re-run with open businesses only; text features use reviews from 2018 onwards | Sarah | Mon 30 Nov | S6 | Proposed |
| D14 | Reading the large review file: stream in chunks of 200,000 and keep Philadelphia reviews only (966,267 of 6,990,280) | Sarah | Fri 27 Nov | S4 | Proposed |
| D15 | Official run and final dataset (proposed: commit a 1,000-row sample and summary, not the full file) | Sarah | Mon 30 Nov | A3 | Proposed |
| D16 | District and neighborhood labels: which boundary files, or ZIP only | Henrietta | Fri 27 Nov | H3 | Open |
| D17 | Yelp missing values and invalid locations | Sarah | Sun 29 Nov | S7 | Open |
| D18 | Statistical tests: Spearman and log-log OLS (RQ2), chi-square with standardized residuals and Cramér's V (RQ3), Spearman (RQ4); RQ1 descriptive; "statistically supported" means p < 0.05 | Sarah | Sat 28 Nov | S6 | Proposed |
| D19 | Instructor access: invite to the private repo (Yelp's terms rule out a public repo) | Sarah | Mon 30 Nov | A3 | Proposed |
| D20 | Definition of a match for Strategies A, B and C, and how the strategies are compared | Patrick | Mon 30 Nov | P4 | Open |
| D21 | Complaint groups: business-related, non-business (comparison) and sanitation lists, fixed in config.py | Sarah | Fri 27 Nov | S3 | Proposed |

---

## D00: Research questions

1. **RQ1:** How concentrated are 2025 complaints, where are they, and how do they vary through the year?
   Complaints per km² by ZIP code and council district; share of complaints in the top 10% of ZIPs;
   monthly counts for the top complaint types. *Descriptive.*
2. **RQ2:** Do ZIP codes with higher business density have more complaints per km², and is the link
   stronger for business-related complaints than for other complaints?
   Spearman correlation and log-log regression, run separately for business-related and
   non-business complaints. *Statistically supported if p < 0.05.*
3. **RQ3:** Does the mix of complaint types differ by the category of the nearest business?
   Each complaint takes the category of its nearest business within 100 m (or "no business within
   100 m"); chi-square, standardized residuals and Cramér's V. *Statistically supported if p < 0.05.*
4. **RQ4 (secondary):** Among restaurants, do businesses whose reviews mention cleanliness more often
   have more sanitation complaints nearby? Spearman correlation. *Statistically supported if p < 0.05.*

**Why these.** RQ1 to RQ3 are the three analyses the brief lists in Phase 4. RQ4 uses the review
text feature, so the NLP contributes to a finding. Four questions fit the 15-page report and the
20-minute presentation.

**Choices made:**
- ZIP code is the main unit (about 50 areas, enough for tests); council district (10) is used for maps only.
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

- Rule: `city` trimmed and lower-cased equals "philadelphia", `state` equals PA, `postal_code` starts with 191.
- Result: 14,504 of 150,346 businesses.
- Rejected: city name alone (14,577; 73 businesses use Philadelphia as a mailing name but sit outside
  the city's ZIP codes); a latitude/longitude box (20,238; includes suburbs and Camden, NJ).
- Next step (S7): keep only businesses whose coordinates fall inside the City Limits boundary (H3).
- Source: `results/tables/dataset_summary.csv` from `python -m src.acquire`.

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
- Result: 966,267 reviews (13.8%), saved as `data/processed/yelp_reviews_philly.parquet`.
- The 50,000-review sample was used for exploration only, never for results.

## D18: Statistical tests (proposed)

See `docs/analysis_plan.md`, section 4. Every finding in `results/tables/findings.csv` is labelled
`descriptive` or `statistically supported`; only findings with a test and p < 0.05 get the second label.

## D21: Complaint groups (proposed)

Fixed lists in `src/config.py` (`BUSINESS_RELATED_TYPES`, `NON_BUSINESS_TYPES`, `SANITATION_TYPES`),
so every stage uses the same definitions. Rubbish Collection, Recyclables Collection and Abandoned
Vehicle are in neither group, because they are mostly about households and streets.
Full lists and row counts: `docs/analysis_plan.md`, section 2.
