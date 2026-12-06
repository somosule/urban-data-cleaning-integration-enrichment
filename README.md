# Group Project 3: Urban Data Cleaning, Integration, and Enrichment with Python

Philadelphia 311 complaints and Yelp businesses (DATA 5010). A reproducible Python pipeline that cleans, enriches and integrates Philadelphia 311 service requests (2025) with Yelp business and review data, then analyses complaints in relation to the local business environment, using classical methods only (rule-based processing, classical statistics and classical NLP; no deep learning).

**Team:** Sarah Omosule (project manager), Patrick Sheehan (main developer), Henrietta (Lead Data Analyst).

## Repository structure

```
run_pipeline.py        run every stage in order: python run_pipeline.py [--stage STAGE]
src/
  config.py            all paths and agreed settings
  utils.py             stage_timer, log_shape (shared by all stages)
  acquire.py           Phase 1: load and document the raw data
  clean_311.py         Phase 2: clean 311
  clean_yelp.py        Phase 2: clean Yelp businesses
  text_features.py     Phase 2: complaint summaries and review text features
  integrate_geo.py     Phase 3: Strategy A (geospatial)
  integrate_features.py Phase 3: Strategy B (feature-based)
  integrate_hybrid.py  Phase 3: Strategy C (hybrid) and the comparison
  analysis.py          Phase 4: analysis and findings
tests/                 one test file per module (unittest)
docs/                  data_contract.md, decisions.md, analysis_plan.md, profile_findings.md,
                       evidence_notes.md, keyword map
notebooks/             data profile notebook
data/raw/              original data, never modified (downloaded by each person; not committed)
data/processed/        everything the pipeline produces (not committed)
results/tables/        result tables (made locally by the pipeline; not committed)
results/figures/       figures (made locally by the pipeline; not committed)
reports/               report drafts
```

## Set-up

Requires **Python 3.12 or later** (tested on 3.14.7; if `pip install` fails on your version, tell Sarah). Check with `python3 --version` (on Windows, type `python` wherever this README says `python3`). Package versions are pinned in `requirements.txt` so everyone gets the same results.

1. Accept the GitHub invite, then clone the repo and open the folder in VS Code.
2. Create and activate a virtual environment, install packages and the NLTK data:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   python -m nltk.downloader stopwords wordnet
   ```
3. Download the data (next section). The tests read the boundary files, so run them once the data is in place
   (see "Check the set-up" at the end of the Data section).

## Data

| Dataset | How to get it | Where it goes |
|---|---|---|
| Philadelphia 311 Requests for 2025 | **Each person downloads it** (public city data). On https://opendataphilly.org/datasets/311-service-and-information-requests/ download **311 Requests for 2025 (CSV)**, save it as `data/raw/311_requests_2025.csv`, then run `gzip -n data/raw/311_requests_2025.csv` (Windows has no `gzip`: run `python -c "import gzip,shutil; shutil.copyfileobj(open('data/raw/311_requests_2025.csv','rb'), gzip.open('data/raw/311_requests_2025.csv.gz','wb'))"`; the compressed file's checksum then differs, so check its 518,841 rows instead). We downloaded it on 25 Nov 2026. | `data/raw/311_requests_2025.csv.gz` |
| Boundary files (City Limits, ZIP codes, council districts, neighborhoods) | **Each person downloads them** (public city data, GeoJSON) from OpenDataPhilly: City Limits (https://opendataphilly.org/datasets/city-limits/), ZIP Codes, polygon (https://opendataphilly.org/datasets/zip-codes/), City Council Districts 2024 (https://opendataphilly.org/datasets/city-council-districts/) and Philadelphia Neighborhoods (https://opendataphilly.org/datasets/philadelphia-neighborhoods). Save them with the names in the next column. | `data/raw/boundaries/`: `.gitkeep`, `city_limits.geojson`, `council_districts.geojson`, `neighborhoods.geojson`, `zip_codes.geojson` |
| Yelp Open Dataset (business and review files) | **Each person downloads it** from https://www.yelp.com/dataset (clicking download accepts Yelp's Dataset Terms of Use; snapshot dated 19 Jan 2022). Unzip and keep only the two files below; delete user, tip and checkin. | `data/raw/yelp/yelp_academic_dataset_business.json` and `data/raw/yelp/yelp_academic_dataset_review.json` |

No data is committed: Dr Khan confirmed by email on Mon 30 Nov 2026 that results stay off GitHub, and suggested removing the public 311 and boundary data as well, since they are available elsewhere.

**Yelp data is never committed, uploaded or shared** (Yelp's licence is non-transferable and forbids distributing the data). `.gitignore` blocks it; before every commit run `git status` and check no `.json` or `.parquet` file appears.

### Check you have identical data

Run `shasum -a 256 <file>` (Windows: `certutil -hashfile <file> SHA256`) and compare:

| File | SHA-256 | Rows |
|---|---|---|
| `data/raw/311_requests_2025.csv.gz` | `9e1881bf1961fc22d9544f094541e330201f65460252824e8a6049d913063ef8` | 518,841 (20 columns) |
| `data/raw/boundaries/city_limits.geojson` | `110f636fd68efa6845b1fa4590b9672ce0f6a64887c3bba379a5e57d91189f3f` | boundary file |
| `data/raw/boundaries/council_districts.geojson` | `6619647a97beb02214b18f02635ec8d3d679a8ae0c0987c552b009e31024c78f` | boundary file |
| `data/raw/boundaries/neighborhoods.geojson` | `69c189df692a95d21385e13515c514bebd9e2d3c32ef8a265159d3be7f3f6bab` | boundary file |
| `data/raw/boundaries/zip_codes.geojson` | `b19b80eb956679e13d00ef75324282239b25527852107a8cd57b497d21e188f8` | boundary file |
| `data/raw/yelp/yelp_academic_dataset_business.json` | `392280627d83ecdcbff8006bba5db289f8436ef147d5a103b1ace5b54186727f` | 150,346 (14,565 inside the City Limits) |
| `data/raw/yelp/yelp_academic_dataset_review.json` | `a4edc050d14eec25373a75e7ee211d42f49f14f47230837d8c7849eb9c5f2f96` | 6,990,280 (965,305 for Philadelphia businesses) |

After `python -m src.acquire`, check the Philadelphia review file has **965,305** reviews. (Its checksum can differ between library versions, so compare the row count, not the checksum.)

The 311 data and the Yelp Open Dataset can be updated after the dates above, so a later download may give slightly different numbers. The checksums above identify the exact versions we used.

### Check the set-up

With the data in place, run `python3 -m unittest discover -v -s tests`: every test passes, with no errors or
failures. (Four tests in `test_clean_311.py` read the real boundary files, so they fail with "Boundary file not
found" if the boundary files are missing.)

## Running the pipeline

```bash
python run_pipeline.py                 # all stages
python run_pipeline.py --stage clean   # one stage: acquire, clean, text, integrate, analyze
```

Runtime and peak memory for each stage are written to `results/tables/runtime_log.csv`; row and column counts after every step to `results/tables/row_counts.csv`.
A full run starts both logs fresh; a single-stage run (`--stage`) adds its rows to the existing logs.

### Reproducing the official run

The report's numbers come from the official run of the code tagged `code-complete` (Tue 1 Dec 2026, D15).
The H7 figure changes (PR #20: the A/B/C chart, source lines and map tidy-up) changed figures but no numbers;
the whole pipeline was then re-run and that commit tagged `code-complete-2`, which the report's figures come from.
To reproduce everything:

```bash
git checkout code-complete-2
python -m unittest discover tests        # all tests pass
python run_pipeline.py                   # all stages; starts fresh row and runtime logs
```

Then compare `results/tables/row_counts.csv` and `results/tables/strategy_comparison.csv` with these counts
from the official run (Tue 1 Dec 2026):

| Step | Expected |
|---|---|
| 311 requests, raw | 518,841 |
| 311 after Information Requests are removed | 233,365 |
| 311 after duplicates are removed (cleaned) | 224,304 |
| 311 complaints without a valid location | 1,298 (223,006 have one) |
| 311 complaints with a neighbourhood | 222,992 (see the check below the table) |
| Yelp businesses inside the City Limits | 14,565 |
| Yelp businesses with a neighbourhood | 14,562 |
| Yelp businesses after duplicate listings are removed | 14,543 |
| Reviews of Philadelphia businesses | 965,305 |
| Reviews from 2018 onwards (after exact repeats are removed) | 308,990 |
| Businesses with a cleanliness rate (10 or more reviews) | 5,503 |
| Strategy A: located complaints with a business within 100 m | 96,930 of 223,006 (43.5%) |
| Strategy B: located complaints whose type matches a category group (threshold 0.2) | 35,531 of 223,006 (15.9%; 7 of 85 types) |
| Strategy C: located complaints with a nearby business of a matching group | 13,701 of 223,006 (6.1%) |

All three strategies are compared on the same 223,006 located complaints (C8). The match files themselves count
all complaints, so `MATCH_B` has 35,541 rows (10 more, without a location) and `integrated_summary.csv` gives C
as a share of all 224,304 cleaned complaints.

The neighbourhood counts are not steps in `row_counts.csv`. The business count is printed by the clean stage
("neighbourhood: 14,562 matched", before duplicate listings are removed); check the complaint count with:

```bash
python3 -c "import pandas as pd; d=pd.read_pickle('data/processed/311_clean.pkl'); print(d['neighborhood'].notna().sum())"
```

On another machine, the A/C category agreement in `strategy_comparison.csv` can differ by a few complaints
(8,964 rather than 8,966 in the fresh-clone check, H8), because businesses at exactly the same distance can be
ordered differently. No count above and no finding changes.

If a bug is found after the official run, it is fixed in a reviewed pull request, the whole pipeline is re-run and the
commit is tagged `code-complete-3`; the report states which run its numbers come from (D15).

## Outputs

Results are **not committed** to GitHub, on the instructor's guidance given in class on Mon 30 Nov 2026 and confirmed by email the same day (Yelp's terms; the code and this README reproduce every table and figure in the report). Running the pipeline writes every table to `results/tables/`
(CSV) and every figure to `results/figures/` (PNG) on your own machine; the report shows them. No Yelp
rows, names, addresses or review text appear in any output.

How to reproduce each table and figure in the report. Stages: `acquire`, `clean`, `text`, `integrate`,
`analyze`; run one with `python run_pipeline.py --stage <name>` (each needs the stages before it to have run once).
Report table and figure numbers are added when the report is final.

**Figures** (`results/figures/`, all made by the `analyze` stage)

| Report item | File |
|---|---|
| RQ1: complaints per km² by ZIP code | `rq1_zip_complaints_per_km2.png` |
| RQ1: complaints per km² by council district | `rq1_district_complaints_per_km2.png` |
| RQ1: the four most common complaint types by ZIP code | `rq1_top_types_by_zip.png` |
| RQ1: monthly complaints, top five types | `rq1_monthly_counts.png` |
| RQ1: hexbin heat map of complaints | `rq1_hexbin_heat_map.png` |
| RQ1: ZIP code clusters by complaint mix | `rq1_zip_clusters.png` |
| RQ2: business density against complaints per km² | `rq2_density_vs_complaints.png` |
| RQ3: residuals, complaint type by nearest business category | `rq3_residual_heat_map.png` |
| RQ3: nearest business category within 100 m | `rq3_nearest_category.png` |
| RQ4: restaurant cleanliness rate against nearby sanitation complaints | `rq4_cleanliness_vs_sanitation.png` |
| Integration: match rates of Strategies A, B and C, with threshold checks | `strategy_comparison.png` |

**Tables** (`results/tables/`)

| Report item | File | Stage |
|---|---|---|
| Data sources, sizes, formats, rows and columns | `dataset_summary.csv` | `acquire` |
| Input file checksums | `data_checksums.csv` | `acquire` |
| 311 columns against the brief's 18 | `column_check_311.csv` | `acquire` |
| Schemas, and 311 compared with Yelp | `schema_311.csv`, `schema_yelp_business.csv`, `schema_yelp_reviews.csv`, `schema_comparison.csv` | `acquire` |
| Study area: location rule against address rule | `study_area_check.csv` | `acquire` |
| Rows and columns after every step | `row_counts.csv` | every stage |
| Missing values and the strategy for each column | `missing_values_311.csv`, `missing_values_yelp.csv` | `clean` |
| Category groups against k-means clusters | `category_cluster_check.csv`, `category_cluster_summary.csv` | `clean` |
| Complaint type summaries | `complaint_summaries.csv` | `text` |
| Top keywords per category group | `category_keywords.csv` | `text` |
| Strategy A matches at 50, 100, 200 and 400 m | `strategy_a_radius.csv` | `integrate` |
| Strategy B matches at thresholds 0.1, 0.2 and 0.3 | `strategy_b_report.csv` | `integrate` |
| Strategies A, B and C compared | `strategy_comparison.csv` | `integrate` |
| Integrated dataset summary | `integrated_summary.csv` | `integrate` |
| Complaints and businesses per area | `area_summary_zip.csv`, `area_summary_district.csv`, `area_summary_neighborhood.csv` | `analyze` |
| RQ1: concentration, monthly counts, clusters | `rq1_concentration.csv`, `rq1_monthly_counts.csv`, `rq1_zip_cluster_silhouette.csv`, `zip_clusters.csv` | `analyze` |
| RQ2: density tests and checks | `rq2_density_tests.csv` | `analyze` |
| RQ3: table, residuals, tests and the Strategy C version | `rq3_crosstab.csv`, `rq3_residuals.csv`, `rq3_tests.csv`, `rq3_strategy_c.csv` | `analyze` |
| RQ4: tests and checks | `rq4_tests.csv` | `analyze` |
| Every finding, labelled descriptive or statistically supported | `findings.csv` | `analyze` |
| Runtime and peak memory per stage | `runtime_log.csv` | every stage |

## Interpreting the outputs

**Which outputs answer which question**

| Question | Tables | Figures |
|---|---|---|
| Integration: how the three strategies compare | `strategy_comparison.csv`, `strategy_a_radius.csv`, `strategy_b_report.csv` | `strategy_comparison.png` |
| RQ1: where and when complaints concentrate | `area_summary_zip.csv`, `area_summary_district.csv`, `area_summary_neighborhood.csv`, `rq1_*.csv`, `zip_clusters.csv` | `rq1_*.png` |
| RQ2: business density and complaints | `rq2_density_tests.csv` | `rq2_density_vs_complaints.png` |
| RQ3: complaints by nearest business category | `rq3_crosstab.csv`, `rq3_residuals.csv`, `rq3_tests.csv` (`rq3_strategy_c.csv` is descriptive) | `rq3_residual_heat_map.png`, `rq3_nearest_category.png` |
| RQ4: restaurant cleanliness and sanitation complaints | `rq4_tests.csv` | `rq4_cleanliness_vs_sanitation.png` |

**Reading `findings.csv`** (one row per finding, D18)

- `label` is **statistically supported** when the finding rests on a test with p < 0.05, and **descriptive** when it
  is a pattern with no test (for example a map or a ranking) or a test with p of 0.05 or more.
- `effect_size` gives the size of the effect (Spearman rho, regression slope or Cramér's V). With over 200,000
  complaints even a tiny effect can be significant, so read the effect size as well as the label: RQ3's Cramér's V of
  0.065 and RQ4's rho of -0.09 are statistically supported but very weak.
- `robust_open_only` is `yes` when re-running with open businesses only (the time-mismatch check, D13) gives the
  same direction and the same significance decision.
- Rows whose finding starts with "Check" change one setting from the main analysis, for example the 200 m radius
  (C12). The main results always use the main settings.

**Reading the other outputs**

- Rates are per km² of land in each area, so large areas do not look busy just because they are large. RQ2 uses
  log(1 + rate), so areas with a zero stay in the analysis.
- In `rq3_residuals.csv` and its heat map, a value beyond +2 means a complaint type is more common near that
  business category than expected, and beyond -2 less common.
- The cleanliness rate (RQ4) is the share of a business's reviews since 2018 that mention cleanliness, praise or
  complaint alike: it measures how much customers talk about cleanliness, not a hygiene score (D09).
- **Results show association, not cause.** Areas with more businesses also have more people, traffic and buildings;
  Yelp's snapshot ends in January 2022 while the complaints are from 2025 (D13); and 311 records only the problems
  people report.

## How we work

- One file, one owner. One task = one branch = one pull request.
- Fill in the pull request template. Sarah reviews and merges every pull request within 24 hours; Patrick and Henrietta both review Sarah's.
- Record every design choice in `docs/decisions.md`; follow the column names and rules in `docs/data_contract.md`.
- Naming rule: shared functions are public in `utils.py`; each stage's main steps are public functions in its own file; internal helpers start with `_`. Never import another person's private functions.
