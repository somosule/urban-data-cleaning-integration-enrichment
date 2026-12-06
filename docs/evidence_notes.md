# Evidence notes: hand check of 20 Strategy C matches (H8)

Strategy C made 13,701 matches in the official run (D12). This check takes 20 of them at random
(seed 42, config.RANDOM_SEED) and judges whether each link is believable from the complaint type,
the business category group, the distance and the score. It uses counts and categories only: no
business names, addresses or IDs were looked up or recorded (D15). It judges plausibility, not cause:
311 records never say who caused a problem.

## Rules used to judge each match

- **Type fits the group:** dumping and sanitation complaints fit Food & Restaurants (food waste,
  bins, grease) and Home & Local Services (building and trade waste); an unlicensed business
  complaint fits Food & Restaurants (food vendors).
- **Distance:** within 50 m is close enough to be the likely source; 50 to 100 m is weak.
- **Open:** is_open = 0 means closed in the Yelp snapshot (January 2022), so the business may not
  have existed in 2025 (D13).

## The 20 matches

| # | Complaint type | Category group | Distance (m) | Similarity | Score | Businesses within 100 m | Open | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | Illegal Dumping | Food & Restaurants | 7.4 | 0.253 | 0.234 | 2 | Yes | Plausible |
| 2 | Sanitation Violation | Food & Restaurants | 5.4 | 0.306 | 0.290 | 7 | Yes | Plausible |
| 3 | Sanitation Violation | Food & Restaurants | 21.8 | 0.306 | 0.239 | 11 | No | Plausible, but closed in the snapshot |
| 4 | Short Dumping | Food & Restaurants | 87.2 | 0.222 | 0.028 | 3 | Yes | Weak: far |
| 5 | Illegal Dumping | Home & Local Services | 47.2 | 0.290 | 0.153 | 14 | Yes | Plausible |
| 6 | Illegal Dumping | Home & Local Services | 35.1 | 0.290 | 0.188 | 33 | Yes | Plausible; many candidates nearby |
| 7 | Illegal Dumping | Food & Restaurants | 7.6 | 0.253 | 0.233 | 4 | Yes | Plausible |
| 8 | Illegal Dumping | Food & Restaurants | 84.2 | 0.253 | 0.040 | 1 | Yes | Weak: far, only candidate |
| 9 | Illegal Dumping | Food & Restaurants | 80.4 | 0.253 | 0.049 | 1 | Yes | Weak: far, only candidate |
| 10 | Short Dumping | Food & Restaurants | 4.0 | 0.222 | 0.214 | 11 | No | Plausible, but closed in the snapshot |
| 11 | Unlicensed Business Complaint | Food & Restaurants | 73.4 | 0.225 | 0.060 | 3 | Yes | Weak: far |
| 12 | Illegal Dumping | Food & Restaurants | 26.1 | 0.253 | 0.187 | 6 | Yes | Plausible |
| 13 | Illegal Dumping | Food & Restaurants | 14.6 | 0.253 | 0.216 | 28 | No | Plausible, but closed in the snapshot |
| 14 | Sanitation Violation | Food & Restaurants | 97.9 | 0.306 | 0.006 | 1 | Yes | Weak: at the edge of 100 m |
| 15 | Illegal Dumping | Food & Restaurants | 28.6 | 0.253 | 0.180 | 1 | No | Plausible, but closed in the snapshot |
| 16 | Short Dumping | Home & Local Services | 85.3 | 0.276 | 0.041 | 2 | Yes | Weak: far |
| 17 | Sanitation Violation | Food & Restaurants | 74.0 | 0.306 | 0.080 | 8 | Yes | Weak: far |
| 18 | Illegal Dumping | Food & Restaurants | 34.5 | 0.253 | 0.165 | 1 | Yes | Plausible |
| 19 | Illegal Dumping | Food & Restaurants | 13.8 | 0.253 | 0.218 | 11 | Yes | Plausible |
| 20 | Sanitation Violation | Food & Restaurants | 56.9 | 0.306 | 0.132 | 4 | Yes | Weak: over 50 m |

## Summary

| Verdict | Matches |
|---|---|
| Plausible (type fits, within 50 m, open) | 8 (1, 2, 5, 6, 7, 12, 18, 19) |
| Plausible, but closed in the Yelp snapshot | 4 (3, 10, 13, 15) |
| Weak (over 50 m) | 8 (4, 8, 9, 11, 14, 16, 17, 20) |

- **Every match has a sensible type and group pairing.** All 20 are dumping, sanitation or
  unlicensed-business complaints linked to Food & Restaurants (17) or Home & Local Services (3).
  No pothole, street light or other non-business complaint appears, which is what D12 intends.
- **Distance is the main weakness.** 9 of 20 are within 30 m, but 7 are over 70 m, with scores
  under 0.1. All 7 have a score under 0.1, while every match within 50 m scores above 0.15.
- **Similarity does not separate matches within a pairing.** Each complaint type and group pair has
  one similarity score (for example, Illegal Dumping and Food & Restaurants is always 0.253), so
  among candidates of the same group, Strategy C's choice comes down to distance.
- **Food & Restaurants dominates** (17 of 20 here; 79% of all Strategy C matches). Restaurants are
  the largest group (6,008 businesses) and pass the 0.2 threshold for every sanitation type, so a dumping
  complaint in a busy street usually has a restaurant within 100 m whether or not it is the source.
- **Closed businesses:** 4 of 20 were closed in January 2022. This is the time gap handled by the
  open-only re-runs (D13).
- **Dense streets:** two matches had 28 and 33 businesses within 100 m, so the single chosen
  business is less certain there.

## What this means for the report

Strategy C's links are believable by type, but about a third are far enough away (over 70 m) to
be doubtful. A minimum score (for example 0.1) would remove those 7 and keep every match within
50 m; this is noted as a possible refinement, not applied, because it would change the agreed
D12 rule after the official run. Strategy C results stay descriptive only (D20), and RQ3 and RQ4
use Strategy A.

# Fresh-clone check of the README (H8)

On Fri 4 Dec 2026 the repository was cloned into a new folder on Windows (Python 3.14) and the
README followed in order: virtual environment, pip install -r requirements.txt, NLTK data, tests,
data, checksums, then python run_pipeline.py.

| Step | Result |
|---|---|
| Set-up (venv, pinned packages, NLTK data) | Installed cleanly |
| Checksums (311 file, Yelp business file) | Both match the README |
| Tests before the data is in place | 71 of 75 pass; 4 errors (see below) |
| Tests after the data is in place | 75 pass |
| python run_pipeline.py | Ran end to end |
| row_counts.csv | Identical to the official run, line for line |
| Strategies A, B and C | 96,930, 35,531 and 13,701 matches, as in the official run |
| findings.csv | Same findings as the official run |

Issues found (for the README owner and the test owner):

1. **Tests need the boundary files.** The README asks for the tests ("no errors or failures") before
   the Data section. On a fresh clone, four tests in test_clean_311.py (test_add_district,
   test_clean_coordinates, test_clean_coordinates_outside_city_limits, test_run) fail with "Boundary
   file not found", because they read the real files in data/raw/boundaries/, which are no longer in
   the repository (S21). Either move the test check after the Data section, or have those tests build
   small made-up boundary shapes, as test_analysis.py does.
2. **Out-of-date wording.** The set-up step says tests for stages not yet written show as skipped;
   every stage is now written.
3. **Windows step missing for gzip.** The 311 step uses gzip -n, which Windows does not have by
   default.
4. **A/C category agreement differs by 2 complaints.** strategy_comparison.csv gives 8,964 of 13,701
   Strategy C matches in the same group as the nearest business (65.43%), against 8,966 (65.44%) in
   the official run; probably businesses at equal distances ordered differently on another machine.
   No README count or finding changes.
