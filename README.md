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
docs/                  data_contract.md, decisions.md, profile_findings.md, keyword map
notebooks/             data profile notebook
data/raw/              original data, never modified (downloaded by each person; not committed)
data/processed/        everything the pipeline produces (not committed)
results/tables/        result tables (made locally by the pipeline; not committed)
results/figures/       figures (made locally by the pipeline; not committed)
reports/               report drafts
```

## Set-up

Requires **Python 3.12 or later** (tested on 3.14.7; if `pip install` fails on your version, tell Sarah). Check with `python3 --version`. Package versions are pinned in `requirements.txt` so everyone gets the same results.

1. Accept the GitHub invite, then clone the repo and open the folder in VS Code.
2. Create and activate a virtual environment, install packages and the NLTK data:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   python -m nltk.downloader stopwords wordnet
   ```
3. Check the set-up: `python -m unittest discover -v -s tests` (no errors or failures; tests for stages not yet written show as skipped).

## Data

| Dataset | How to get it | Where it goes |
|---|---|---|
| Philadelphia 311 Requests for 2025 | **Each person downloads it** (public city data). On https://opendataphilly.org/datasets/311-service-and-information-requests/ download **311 Requests for 2025 (CSV)**, save it as `data/raw/311_requests_2025.csv`, then run `gzip -n data/raw/311_requests_2025.csv`. We downloaded it on 25 Nov 2026. | `data/raw/311_requests_2025.csv.gz` |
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

## Running the pipeline

```bash
python run_pipeline.py                 # all stages
python run_pipeline.py --stage clean   # one stage: acquire, clean, text, integrate, analyze
```

Runtime and peak memory for each stage are written to `results/tables/runtime_log.csv`; row and column counts after every step to `results/tables/row_counts.csv`.

### Reproducing the official run

The report's numbers come from one full run of the code tagged `code-complete` (decision D15). To reproduce it:

```bash
git checkout code-complete
python -m unittest discover tests        # all tests pass
python run_pipeline.py                   # all stages; starts fresh row and runtime logs
```

Then compare `results/tables/row_counts.csv` with these counts:

| Step | Expected |
|---|---|
| 311 requests, raw | 518,841 |
| 311 after Information Requests are removed | 233,365 |
| 311 after duplicates are removed (cleaned) | 224,304 |
| 311 complaints without a valid location | about 1,298 |
| Yelp businesses inside the City Limits | 14,565 |
| Yelp businesses after duplicate listings are removed | 14,543 |
| Reviews of Philadelphia businesses | 965,305 |
| Reviews from 2018 onwards (after exact repeats are removed) | 308,990 |
| Businesses with a cleanliness rate (10 or more reviews) | 5,503 |
| Complaints matched by Strategies A, B and C | filled in on Thu 3 Dec, after the official run |

If a bug is found after the official run, it is fixed in a reviewed pull request, the whole pipeline is re-run and the
commit is tagged `code-complete-2`; the report states which run its numbers come from (D15).

## Outputs

Results are **not committed** to GitHub. Results are not committed on the instructor's guidance given in class on Mon 30 Nov 2026 and confirmed by email the same day (Yelp's terms; the code and this README reproduce every table and figure in the report). Running the pipeline writes every table to `results/tables/`
(CSV) and every figure to `results/figures/` (PNG) on your own machine; the report shows them. No Yelp
rows, names, addresses or review text appear in any output.

How to reproduce each table and figure in the report (filled in on Thu 3 Dec, after the official run):

| Report item | File | Made by |
|---|---|---|
| Table 1: ... | `results/tables/....csv` | `python run_pipeline.py --stage ...` |
| Figure 1: ... | `results/figures/....png` | `python run_pipeline.py --stage ...` |

## How we work

- One file, one owner. One task = one branch = one pull request.
- Fill in the pull request template. Sarah reviews and merges every pull request within 24 hours; Patrick and Henrietta both review Sarah's.
- Record every design choice in `docs/decisions.md`; follow the column names and rules in `docs/data_contract.md`.
- Naming rule: shared functions are public in `utils.py`; each stage's main steps are public functions in its own file; internal helpers start with `_`. Never import another person's private functions.
