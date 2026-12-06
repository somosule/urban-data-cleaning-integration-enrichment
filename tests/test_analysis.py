import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from src import analysis, config

OUTPUTS = ["TABLES", "FIGURES", "AREA_SUMMARY_ZIP", "AREA_SUMMARY_DISTRICT", "FINDINGS", "ZIP_CLUSTERS",
           "CONCENTRATION", "MONTHLY_COUNTS", "ZIP_CLUSTER_SCORES", "RQ2_TESTS", "RQ3_CROSSTAB",
           "RQ3_RESIDUALS", "RQ3_TESTS", "RQ4_TESTS", "COMPLAINT_NEAREST", "RQ3_STRATEGY_C",
           "AREA_SUMMARY_NEIGHBORHOOD"]


def made_up_complaints(n=600, seed=0):
    """Made-up located complaints in 6 ZIPs, with Eastern-time timestamps in 2025."""
    rng = np.random.default_rng(seed)
    types = ["Illegal Dumping", "Pothole Repair", "Sanitation Violation", "Graffiti Removal",
             "Street Light Outage", "Abandoned Vehicle"]
    zips = [f"1910{i}" for i in range(6)]
    times = pd.Timestamp("2025-01-01", tz="America/New_York") + pd.to_timedelta(rng.integers(0, 364, n), unit="D")
    return pd.DataFrame({
        "service_request_id": [f"r{i}" for i in range(n)],
        "complaint_type": rng.choice(types, n),
        "zipcode": rng.choice(zips, n),
        "district": rng.choice(["1", "2", "3"], n),
        "requested_datetime": times,
        "lat": 39.95 + rng.normal(0, 0.01, n),
        "lon": -75.16 + rng.normal(0, 0.01, n),
        "has_location": True,
        "is_service_not_needed": False,
    })


def made_up_business(n=120, seed=1):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "business_id": [f"b{i}" for i in range(n)],
        "category_group": rng.choice(["Food & Restaurants", "Retail", "Nightlife & Bars"], n),
        "zipcode": rng.choice([f"1910{i}" for i in range(6)], n),
        "district": rng.choice(["1", "2", "3"], n),
        "is_open": rng.choice([0, 1], n, p=[0.3, 0.7]),
        "lat": 39.95 + rng.normal(0, 0.01, n),
        "lon": -75.16 + rng.normal(0, 0.01, n),
    })


def zip_areas():
    return pd.DataFrame({"zipcode": [f"1910{i}" for i in range(6)], "area_km2": [0.5, 2, 3, 4, 5, 6]})


class TestAnalysis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [patch.object(config, name, root / name.lower()) for name in OUTPUTS]
        self.patches.append(patch.object(analysis, "log_shape", lambda df, dataset, step: df))
        for p in self.patches:
            p.start()
        (root / "figures").mkdir()
        config.FIGURES = root / "figures"   # patched above; make sure the folder exists

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_analysis_complaints_keeps_2025_eastern_only(self):
        df = pd.DataFrame({
            "requested_datetime": ["2025-01-01T00:30:00Z",    # 7:30 p.m. on 31 Dec 2024 Eastern
                                   "2025-06-01T12:00:00Z", "2025-07-01T12:00:00Z"],
            "is_service_not_needed": [False, False, True],
        })

        out = analysis.analysis_complaints(df)

        self.assertEqual(len(out), 1)                       # 2024 evening and Service Not Needed left out
        self.assertEqual(out["month_num"].tolist(), [6])

    def test_filter_year_keeps_one_eastern_year(self):
        df = pd.DataFrame({"requested_datetime": ["2021-01-01T03:00:00Z",   # 10 p.m. on 31 Dec 2020 Eastern
                                                  "2021-05-01T12:00:00Z", "2022-01-01T04:59:00Z",
                                                  "2022-01-01T05:00:00Z"]})  # midnight 1 Jan 2022 Eastern

        out = analysis.filter_year(df, 2021)

        self.assertEqual(out["month_num"].tolist(), [5, 12])
        self.assertEqual(len(analysis.filter_year(df, 2022)), 1)

    def test_load_areas(self):
        import geopandas as gpd
        from shapely.geometry import box

        root = Path(self.tmp.name)
        zips = gpd.GeoDataFrame({"CODE": ["19101", "19102"]},
                                geometry=[box(-75.17, 39.95, -75.16, 39.96), box(-75.16, 39.95, -75.15, 39.96)],
                                crs="EPSG:4326")
        districts = gpd.GeoDataFrame({"DISTRICT": [1]}, geometry=[box(-75.17, 39.95, -75.15, 39.96)],
                                     crs="EPSG:4326")
        zips.to_file(root / "zips.geojson", driver="GeoJSON")
        districts.to_file(root / "districts.geojson", driver="GeoJSON")

        with patch.object(config, "ZIP_BOUNDARIES", root / "zips.geojson"), \
                patch.object(config, "COUNCIL_DISTRICTS", root / "districts.geojson"):
            areas = analysis.load_areas()

        self.assertEqual(areas["zipcode"]["zipcode"].tolist(), ["19101", "19102"])
        self.assertEqual(areas["district"]["district"].tolist(), ["1"])
        km2 = areas["zipcode"]["area_km2"]
        self.assertTrue(km2.between(0.9, 1.0).all())            # about 0.86 km x 1.11 km each
        self.assertAlmostEqual(areas["district"]["area_km2"].iloc[0], km2.sum(), places=6)

    def test_area_summary(self):
        df = pd.DataFrame({"zipcode": ["19101", "19101", "19102"],
                           "complaint_type": ["Illegal Dumping", "Pothole Repair", "Graffiti Removal"]})
        business = pd.DataFrame({"zipcode": ["19101", "19102.0"], "is_open": [1, 0],
                                 "category_group": ["Retail", "Food & Restaurants"]})
        areas = pd.DataFrame({"zipcode": ["19101", "19102", "19103"], "area_km2": [2.0, 1.0, 1.0]})

        out = analysis.area_summary(df, business, areas).set_index("zipcode")

        self.assertEqual(out.loc["19101", "complaints"], 2)
        self.assertEqual(out.loc["19101", "complaints_business"], 1)
        self.assertEqual(out.loc["19101", "complaints_non_business"], 1)
        self.assertEqual(out.loc["19101", "complaints_per_km2"], 1.0)
        self.assertEqual(out.loc["19102", "businesses"], 1)          # "19102.0" joins as "19102"
        self.assertEqual(out.loc["19102", "businesses_open"], 0)
        self.assertEqual(out.loc["19103", "complaints"], 0)          # zero, not missing
        self.assertIn("n_retail", out.columns)

    def test_complaint_hotspots(self):
        df = analysis.analysis_complaints(made_up_complaints())

        findings = analysis.complaint_hotspots(df, {"zipcode": zip_areas(), "district": None})

        self.assertEqual(len(findings), 2)
        concentration = pd.read_csv(config.CONCENTRATION)
        self.assertEqual(concentration["top_zip_codes"].iloc[0], 1)  # 10% of 6 ZIPs rounds up to 1
        monthly = pd.read_csv(config.MONTHLY_COUNTS)
        self.assertEqual(monthly.loc[monthly["complaint_type"] == "All complaints", "complaints"].sum(), 600)
        self.assertTrue((config.FIGURES / config.FIGURE_FILES["rq1_monthly"]).exists())

    def test_hexbin_map(self):
        analysis.hexbin_map(analysis.analysis_complaints(made_up_complaints()))

        self.assertTrue((config.FIGURES / config.FIGURE_FILES["rq1_hexbin"]).exists())

    def test_zip_clusters(self):
        df = analysis.analysis_complaints(made_up_complaints(n=1200))

        findings = analysis.zip_clusters(df, {"zipcode": zip_areas()})

        out = pd.read_csv(config.ZIP_CLUSTERS)
        self.assertEqual(len(out), 6)
        self.assertTrue(out["cluster"].between(1, 6).all())
        self.assertIn("RQ1", findings[0]["rq"])

    def test_cluster_names_use_real_types_only(self):
        df = analysis.analysis_complaints(made_up_complaints(n=1200))
        with patch.object(config, "CLUSTER_TOP_TYPES", 3):           # so 'Other types' exists
            analysis.zip_clusters(df, {"zipcode": zip_areas()})
        names = pd.read_csv(config.ZIP_CLUSTERS)["cluster_name"]
        self.assertFalse(names.str.contains(analysis.OTHER_TYPES).any())

    def test_strategy_c_patterns(self):
        nearest = pd.DataFrame({
            "complaint_type": ["Illegal Dumping", "Illegal Dumping", "Vendor Complaint", "Pothole Repair"],
            "nearest_category_group": ["Retail", "Food & Restaurants", "Food & Restaurants", "Retail"],
            "top_c_category_group": ["Retail", "Retail", "Food & Restaurants", pd.NA]})

        findings = analysis.strategy_c_patterns(nearest)

        self.assertEqual(len(findings), 1)
        self.assertIsNone(findings[0]["p_value"])                    # descriptive only, no test (D20)
        self.assertAlmostEqual(findings[0]["statistic"], 0.667, places=3)   # 2 of 3 C matches agree with A
        table = pd.read_csv(config.RQ3_STRATEGY_C)
        self.assertEqual(int(table.drop(columns="complaint_type").to_numpy().sum()), 3)  # unmatched left out

    def test_neighbourhood_hotspots(self):
        df = pd.DataFrame({"neighborhood": ["A", "A", "B"],
                           "complaint_type": ["Illegal Dumping", "Pothole Repair", "Graffiti Removal"]})
        business = pd.DataFrame({"neighborhood": ["A", "C"], "is_open": [1, 1],
                                 "category_group": ["Retail", "Retail"]})
        areas = pd.DataFrame({"neighborhood": ["A", "B", "C"], "area_km2": [2.0, 0.5, 1.0]})

        findings = analysis.neighbourhood_hotspots(df, business, areas)

        table = pd.read_csv(config.AREA_SUMMARY_NEIGHBORHOOD).set_index("neighborhood")
        self.assertEqual(table.loc["C", "complaints"], 0)              # zero, not missing
        self.assertIsNone(findings[0]["p_value"])
        self.assertNotIn("B (", findings[0]["finding"])              # under MIN_AREA_KM2: not ranked

    def test_density_vs_complaints(self):
        df = analysis.analysis_complaints(made_up_complaints())

        table, zips = analysis.density_vs_complaints(df, made_up_business(), {"zipcode": zip_areas()})

        self.assertEqual(set(table["complaints"]), {"business-related", "non-business", "all"})
        self.assertTrue(table["spearman_rho"].between(-1, 1).all())
        self.assertTrue((table["bootstrap_ci_low"] <= table["bootstrap_ci_high"]).all())
        small, _ = analysis.density_vs_complaints(df, made_up_business(), {"zipcode": zip_areas()}, min_area_km2=1.0)
        self.assertEqual(small["zips"].iloc[0], 5)                   # the 0.5 km2 ZIP is dropped

    def test_zip_with_no_complaints_stays_in_rq2(self):
        df = analysis.analysis_complaints(made_up_complaints())
        areas = pd.concat([zip_areas(), pd.DataFrame({"zipcode": ["19199"], "area_km2": [3.0]})])

        table, zips = analysis.density_vs_complaints(df, made_up_business(), {"zipcode": areas})

        self.assertEqual(table["zips"].iloc[0], 7)
        empty = zips.set_index("zipcode").loc["19199"]
        self.assertEqual(empty["complaints_per_km2"], 0)
        self.assertEqual(np.log(config.RATE_LOG_OFFSET + empty["complaints_per_km2"]), 0)   # log(1 + 0) = 0

    def test_nearest_business(self):
        df = pd.DataFrame({"service_request_id": ["c1", "c2", "c3"], "lat": [39.95] * 3, "lon": [-75.16] * 3,
                           "has_location": True})
        matches = pd.DataFrame({"service_request_id": ["c1", "c1", "c2", "c3"],
                                "business_id": ["b1", "b2", "b2", "b1"], "distance_m": [40.0, 60.0, 150.0, 100.0],
                                "rank": [1, 2, 1, 1], "n_within_radius": [2, 2, 0, 1], "is_open": [1, 0, 0, 1]})
        business = pd.DataFrame({"business_id": ["b1", "b2"], "category_group": ["Retail", "Food & Restaurants"]})

        out = analysis.nearest_business(df, matches, business).set_index("service_request_id")

        self.assertEqual(len(out), 3)                                        # rank 1 only
        self.assertEqual(out.loc["c1", "nearest_category_group"], "Retail")
        self.assertEqual(out.loc["c2", "nearest_category_group"], config.NO_NEARBY_BUSINESS)   # 150 m
        self.assertEqual(out.loc["c3", "nearest_category_group"], "Retail")  # exactly 100 m counts
        wider = analysis.nearest_business(df, matches, business, radius_m=200).set_index("service_request_id")
        self.assertEqual(wider.loc["c2", "nearest_category_group"], "Food & Restaurants")

    def test_interaction_equals_slope_difference(self):
        rng = np.random.default_rng(3)
        x = rng.normal(size=40)
        y_b = 2 * x + rng.normal(size=40)
        y_n = 0.5 * x + rng.normal(size=40)

        result = analysis._interaction_test(x, y_b, y_n)

        expected = np.polyfit(x, y_b, 1)[0] - np.polyfit(x, y_n, 1)[0]
        self.assertAlmostEqual(result["difference"], expected, places=8)
        self.assertLess(result["p"], 0.05)

    def test_category_patterns(self):
        df = analysis.analysis_complaints(made_up_complaints())
        matches = pd.DataFrame({
            "service_request_id": df["service_request_id"], "business_id": [f"b{i % 120}" for i in range(len(df))],
            "distance_m": np.where(np.arange(len(df)) % 4 == 0, 150.0, 40.0), "rank": 1,
            "n_within_radius": 1, "is_open": 1,
        })

        result = analysis.category_patterns(df, matches, made_up_business())

        self.assertIn(config.NO_NEARBY_BUSINESS, result["table"].columns)   # 150 m is beyond 100 m
        self.assertEqual(result["n"], len(df))
        self.assertTrue(0 <= result["cramers_v"] <= 1)
        self.assertEqual(result["residuals"].shape, result["table"].shape)
        wider = analysis.category_patterns(df, matches, made_up_business(), radius_m=200)
        self.assertNotIn(config.NO_NEARBY_BUSINESS, wider["table"].columns)

    def test_cleanliness_vs_sanitation_counts_around_restaurants(self):
        business = pd.DataFrame({"business_id": ["r1", "r2"], "category_group": ["Food & Restaurants"] * 2,
                                 "is_open": [1, 1], "lat": [39.950, 39.990], "lon": [-75.160, -75.160]})
        text = pd.DataFrame({"business_id": ["r1", "r2"], "n_reviews": [10, 10], "cleanliness_rate": [0.3, 0.1]})
        complaints = pd.DataFrame({
            "complaint_type": ["Illegal Dumping", "Sanitation Violation", "Pothole Repair", "Illegal Dumping"],
            "lat": [39.95045, 39.95135, 39.9501, 39.9600],    # about 50 m and 150 m north of r1; one 1 km away
            "lon": [-75.160, -75.160, -75.160, -75.160], "has_location": True,
        })

        result, rest = analysis.cleanliness_vs_sanitation(complaints, business, text)

        counts = rest.set_index("business_id")["sanitation_within"]
        self.assertEqual(counts["r1"], 1)                      # the 50 m complaint, not the 150 m one
        self.assertEqual(counts["r2"], 0)
        _, wider = analysis.cleanliness_vs_sanitation(complaints, business, text, radius_m=200)
        self.assertEqual(wider.set_index("business_id").loc["r1", "sanitation_within"], 2)
        self.assertEqual(result["restaurants"], 2)

    def test_strategy_comparison_chart(self):
        comparison = pd.DataFrame([{
            "located_complaints": 1000, "A_matched": 400, "A_match_rate": 0.4,
            "B_matched": 150, "B_match_rate": 0.15, "C_matched": 60, "C_match_rate": 0.06,
            "B_matched_0.1": 200, "B_match_rate_0.1": 0.2, "C_matched_0.1": 70, "C_match_rate_0.1": 0.07,
            "B_matched_0.3": 30, "B_match_rate_0.3": 0.03, "C_matched_0.3": 10, "C_match_rate_0.3": 0.01}])

        plotted = analysis.strategy_comparison_chart(comparison)

        self.assertTrue((config.FIGURES / config.FIGURE_FILES["strategy_comparison"]).exists())
        self.assertEqual(plotted["strategy"].tolist(), ["A", "B", "B", "B", "C", "C", "C"])
        self.assertEqual(int(plotted["main"].sum()), 3)                     # A, B at 0.2, C at 0.2
        main = plotted[plotted["main"]].set_index("strategy")["matched"].tolist()
        self.assertEqual(main, [400, 150, 60])
        self.assertEqual(plotted.loc[1, "matched"], 200)                    # B at the 0.1 check

    def test_write_findings(self):
        findings = [analysis._finding("RQ1", "descriptive pattern", None, None, None),
                    analysis._finding("RQ2", "tested, significant", 0.5, 0.01, 0.5, "yes"),
                    analysis._finding("RQ4", "tested, not significant", 0.05, 0.4, 0.05, "yes"),
                    analysis._finding("RQ4", "on the line", 0.05, 0.05, 0.05)]

        out = analysis.write_findings(findings)

        self.assertEqual(out["label"].tolist(), ["descriptive", "statistically supported", "descriptive", "descriptive"])
        self.assertEqual(list(pd.read_csv(config.FINDINGS).columns),
                         ["rq", "finding", "statistic", "p_value", "effect_size", "label", "robust_open_only"])

    def test_run_needs_inputs(self):
        with patch.object(config, "MATCH_A", Path(self.tmp.name) / "missing.pkl"):
            with self.assertRaises(FileNotFoundError):
                analysis.run()


if __name__ == "__main__":
    unittest.main()
