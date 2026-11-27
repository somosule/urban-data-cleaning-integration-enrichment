# Decisions log

Every design choice, who owns it and its status. The owner proposes with evidence; the team agrees.

| ID | Decision | Owner | Decide by | Task | Status |
|---|---|---|---|---|---|
| D00 | Research questions the analysis answers | Sarah | Fri 27 Nov | A2 | Agreed |
| D01 | Study area: city = Philadelphia, state PA, ZIP starting 191 (14,504 of 150,346 businesses), then coordinates checked inside the official city boundary; lat/lon box rejected (20,238, includes suburbs and Camden NJ) | Sarah | Fri 27 Nov | S4 | Agreed |
| D02 | 311 column check: all 18 expected columns present; extra service_type (keep) and gdb_geomattr_data (empty, drop); subject 100% empty (drop); different column order (no effect) | Sarah | Fri 27 Nov | S4 | Agreed |
| D03 | Invalid locations: swapped, zero or outside the city | Patrick | Sat 28 Nov | P2 | Agreed |
| D04 | ZIP codes: format and invalid values | Patrick | Sat 28 Nov | P2 | Agreed |
| D05 | 311 duplicates: what counts as the same event; excluding Information Requests | Patrick | Sat 28 Nov | P2 | Agreed |
| D06 | 311 missing values: strategy per column | Patrick | Sat 28 Nov | P2 | Agreed |
| D07 | Yelp duplicate listings | Sarah | Sun 29 Nov | S7 | Agreed |
| D08 | Yelp category groups and the priority rule | Sarah | Sun 29 Nov | S7 | Agreed |
| D09 | Text processing steps and text feature(s) | Henrietta | Mon 30 Nov | H5 | Agreed |
| D10 | Strategy A: distance metric and radius | Patrick | Sun 29 Nov | P3 | Agreed |
| D11 | Strategy B: keyword map, features and similarity measure | Patrick | Mon 30 Nov | P4 | Open |
| D12 | Strategy C: combining proximity and similarity | Patrick | Tue 01 Dec | P5 | Open |
| D13 | Time mismatch (Yelp reviews 2005 to Jan 2022 vs 311 in 2025): framing, review window for text features, open-only sensitivity check | Sarah | Mon 30 Nov | S6 | Agreed |
| D14 | Reading the large review file (proposed: stream in chunks, keep Philadelphia only) | Sarah | Fri 27 Nov | S4 | Agreed |
| D15 | Official run and final dataset (proposed: commit a 1,000-row sample and summary, not the full file) | Sarah | Mon 30 Nov | A3 | Agreed |
| D16 | District and neighborhood labels: which boundary files, or ZIP only | Henrietta | Fri 27 Nov | H3 | Agreed |
| D17 | Yelp missing values and invalid locations | Sarah | Sun 29 Nov | S7 | Agreed |
| D18 | Statistical test for each analysis (what makes a finding statistically supported) | Sarah | Sat 28 Nov | S6 | Agreed |
| D20 | Definition of a match for Strategies A, B and C, and how the strategies are compared | Patrick | Mon 30 Nov | P4 | Agreed |
| D19 | Instructor access: invite to the private repo (Yelp's terms rule out a public repo) | Sarah | Mon 30 Nov | A3 | Agreed |

## D00 research questions (agreed)

1. Where are complaint hotspots in Philadelphia (by ZIP code and council district)?
2. Does business density relate to complaint frequency?
3. Which complaint types occur near which business categories?
