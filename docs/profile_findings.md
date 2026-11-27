# Data profile findings (311 and Yelp)

First profile of both datasets, run on 25 to 26 Nov 2026. The profile notebook (H4) re-runs these on the full data; use its numbers in the report.

## Part 1: 311 Requests for 2025

File: "311 Requests for 2025 (CSV)" from OpenDataPhilly. 119 MB (19 MB compressed), 518,841 rows x 20 columns. requested_datetime runs 1 Jan 2025 to 31 Dec 2025. Timestamps are UTC (+00).

### Columns vs the brief (D02)
- All 18 expected columns are present; the column order differs (subject is no longer third).
- Two extra columns: gdb_geomattr_data (100% empty, drop) and service_type (86 labels vs 49 service_name values; keep as complaint_type).
- subject is 100% empty (drop).

### Information Requests
- Rows where service_name = "Information Request": 285,476 (55%). Agency is the Philly311 Contact Center for 285,402; status note "Question Answered" for 278,259.
- They are calls asking for information, not reports of a problem at a place, so most have no address or coordinates (13,734 have coordinates; 14,425 have an address).
- Decision: exclude them as the first row-level cleaning step (518,841 to 233,365 rows).

### Missing locations
- lat/lon are missing for 52.6% of all rows and address for 52.4%, almost all because of Information Requests.
- Among the 233,365 real complaints, only 1,291 lack coordinates, mostly administrative types (Licenses 678, Tax Issue 120, KB Escalations 119).
- Decision: flag rows without a location (has_location) rather than drop them. The address placeholder "-" (161 rows) counts as missing.

### Duplicates
- No repeated objectid or service_request_id and no identical rows.
- Same complaint type (service_type) + address + Eastern-time day: 9,092 extra rows; same week: 15,980. Use service_type, not service_name.
- Example: four "Abandoned Vehicle" requests for 8739 Frontenac St within 8 minutes on 26 Apr 2025. Mass report: 177 "Vacant Lot" requests for 1725 Ingersoll St on 30 Aug 2025.
- Only 35 rows carry the status note "Duplicate Request".

### Other findings
- Missing %: subject 100, media_url 89.8, expected_datetime 56.7, service_notice 55.4, zipcode 53.4, lat/lon 52.6, address 52.4, status_notes 39.8, service_code 13.3, closed_datetime 6.2.
- closed_datetime is missing exactly for the 32,061 open cases (correct, not an error).
- Coordinates: no zeros, no swapped pairs, none outside a Philadelphia bounding box.
- ZIP codes: all non-missing values are 5 digits; 6 rows outside 191xx (88888, 19046, 18615). Real complaints cover 53 ZIP codes.
- "Service Not Needed" (2,172 rows) records an outcome, not a problem: flag and exclude from complaint analyses.
- Days to close (real complaints): no negatives; 1,992 closed within one minute; median 7.2 days; long tail up to 666 days (11,722 above Q3 + 3 x IQR, about 235 days).
- No free-text description: status_notes has 19 fixed outcomes. All free-text NLP uses the Yelp reviews.

### Complaint types and businesses
- No noise, loud music, party, rat or rodent complaints exist in the 2025 file.
- Top types: Abandoned Vehicle 27,978; Rubbish Collection 22,884; Illegal Dumping 18,950; Recyclables Collection 13,152; Property Maintenance Exterior 10,575; Graffiti Removal 9,867; Sanitation Violation 7,503; Street Light Outage 7,116; Vacant Lot 6,943; Pothole Repair 6,099.
- Business-related types: Sanitation Violation, Dumpster Violation, Illegal Dumping, Short Dumping (3,725), Rubbish Collection, Unlicensed Business Complaint (4,983), Vendor Complaint, Restaurant or Commercial Complaint (285), Abandoned Vehicle.
- Many types (potholes, street lights, trees, icy roads) have no business link: Strategy B needs a "No related category" outcome.

## Part 2: Yelp

### Acquisition (D01, D14)
- Yelp Open Dataset snapshot dated 19 Jan 2022. business.json: 150,346 businesses (34,039 in PA).
- Rule: city = "Philadelphia" (trimmed, any case), state = PA, postal code starting 191: 14,504 businesses. City name alone gives 14,577; a lat/lon box gives 20,238 (suburbs and Camden, NJ).
- review.json streamed in 35 chunks of 200,000: 6,990,280 reviews read, 966,267 Philadelphia reviews kept (13.8%), in 56 seconds.
- The businesses' own review_count fields sum to about 937,000, fewer than the reviews actually in the file.
- Not used: user.json, tip.json, checkin.json.

### Businesses (14,504 in Philadelphia)
- 10,488 open (is_open = 1); every business has at least 5 reviews (median 19); 9 have no categories; 474 have no street address.
- 1,024 distinct category labels; median 4 per business, up to 36; 40% carry two or more parent labels.
- 22 duplicate listings (same normalized name and address), usually an old closed listing and a current open one.

### Reviews (50,000-review sample, exploration only)
- Columns: review_id, user_id, business_id, stars, useful, funny, cool, text, date. No missing values or empty texts.
- Length: median 84 words (5th to 95th percentile 20 to 306); longest 5,000 characters.
- Stars: mean 3.79; 43% five stars, 12% one star.
- Dates run Aug 2005 to 19 Jan 2022; most from 2013 to 2019.

## Integration evidence (Strategy A radius, D10)
- Distance from each real complaint to its nearest Yelp business: median 119 m (middle half 55 to 217 m).
- Complaints with at least one business within 50 m: 22.7%; 100 m: 43.5%; 200 m: 71.5%; 400 m: 95.4%.
- In Center City up to 506 businesses lie within 200 m of one complaint.
