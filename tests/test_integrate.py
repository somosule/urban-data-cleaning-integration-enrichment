import unittest
import numpy as np
import pandas as pd

from src import integrate_geo
from src import config, integrate_features, integrate_hybrid


# 'Food Complaint' is a made-up type, so the tests give it a keyword-map row (unmapped types never match)
FOOD_MAP = pd.DataFrame({"complaint_type": ["Food Complaint"], "category_group": ["Food & Restaurants"], "priority": [1]})


class TestIntegrate(unittest.TestCase):
    def test_build_tree(self):
        business = pd.DataFrame({
            "business_id": ["a", "b", "c"],
            "lat": [39.95, 39.96, None],
            "lon": [-75.16, -75.17, -75.18],
        })
        tree = integrate_geo.build_tree(business)
        self.assertEqual(tree.data.shape[0], 2)
        self.assertEqual(tree._business_rows.tolist(), [0, 1])

    def test_match_by_radius(self):
        business = pd.DataFrame({
            "business_id": ["near", "middle", "far", "west"],
            "lat": [39.9501, 39.9510, 39.9700, 39.9501],
            "lon": [-75.1601, -75.1610, -75.1800, -75.1700],
            "is_open": [1, 0, 1, 1],
        })
        df311 = pd.DataFrame({
            "service_request_id": ["c1", "missing"],
            "lat": [39.9500, None],
            "lon": [-75.1600, None],
        })
        tree = integrate_geo.build_tree(business)
        matches = integrate_geo.match_by_radius(df311, business, tree, 100)

        self.assertEqual(set(matches["service_request_id"]), {"c1"})
        self.assertEqual(list(matches["strategy"].unique()), ["A"])
        self.assertIn("near", set(matches["business_id"]))
        self.assertLessEqual(len(matches), 4)
        self.assertTrue((matches["distance_m"] >= 0).all())
        self.assertTrue((matches["n_within_radius"] >= 1).all())
        self.assertIn("is_open", matches.columns)

    def test_match_by_radius_distance_rank_and_non_default_index(self):
        business = pd.DataFrame({
            "business_id": ["farther", "nearest"],
            "lat": [0.002, 0.001],
            "lon": [0.0, 0.0],
            "is_open": [0, 1],
        }, index=[20, 10])
        df311 = pd.DataFrame({
            "service_request_id": ["c1"],
            "lat": [0.0],
            "lon": [0.0],
        })

        tree = integrate_geo.build_tree(business)
        matches = integrate_geo.match_by_radius(df311, business, tree, 100)

        self.assertEqual(matches["business_id"].tolist(), ["nearest", "farther"])
        self.assertEqual(matches["rank"].tolist(), [1, 2])
        self.assertAlmostEqual(matches.loc[0, "distance_m"], 111.2, delta=0.2)
        self.assertEqual(matches["is_open"].tolist(), [1, 0])

    def test_radius_table(self):
        business = pd.DataFrame({
            "business_id": ["a"],
            "lat": [39.9500],
            "lon": [-75.1600],
        })
        df311 = pd.DataFrame({
            "lat": [39.9500, 39.9600, None],
            "lon": [-75.1600, -75.1600, None],
        })
        tree = integrate_geo.build_tree(business)
        table = integrate_geo.radius_table(df311, business, tree)

        self.assertEqual(table["radius_m"].tolist(), [50, 100, 200, 400])
        self.assertEqual(table["complaints_matched"].iloc[0], 1)
        self.assertTrue((table["complaints_matched"] <= 2).all())

    def test_complaint_category_similarity(self):
        df311 = pd.DataFrame({
            "complaint_type": [
                "Restaurant Food Complaint", "Pothole Repair",
                "Unknown Category Type", "Restaurant Food Complaint",
            ],
        })
        business = pd.DataFrame({"categories": ["Restaurants"]})

        scores = integrate_features.complaint_category_similarity(df311, business)
        groups = [group for group in config.CATEGORY_GROUPS if group != "Other"]

        self.assertEqual(scores["complaint_type"].nunique(), 3)
        self.assertEqual(set(scores["category_group"]), set(groups))
        self.assertNotIn("Other", set(scores["category_group"]))
        self.assertIn("jaccard_similarity", scores.columns)
        restaurant = scores[
            (scores["complaint_type"] == "Restaurant Food Complaint")
            & (scores["category_group"] == "Food & Restaurants")
        ].iloc[0]
        self.assertGreater(restaurant["similarity"], 0)
        self.assertGreater(restaurant["jaccard_similarity"], 0)
        self.assertTrue(scores["similarity"].between(0, 1).all())
        self.assertTrue(scores["jaccard_similarity"].between(0, 1).all())

    def test_match_by_features(self):
        df311 = pd.DataFrame({
            "service_request_id": ["linked", "at-threshold", "unrelated", "no-category"],
            "complaint_type": [
                "Linked Type", "At Threshold Type", "Low Score Type", "No Category Type",
            ],
        })
        similarity = pd.DataFrame({
            "complaint_type": [
                "Linked Type", "Linked Type", "At Threshold Type",
                "Low Score Type", "No Category Type",
            ],
            "category_group": [
                "Food & Restaurants", "Retail", "Retail", "Retail", "Food & Restaurants",
            ],
            "similarity": [0.25, 0.10, 0.20, 0.19, 0.95],
            "jaccard_similarity": [0.2, 0.1, 0.2, 0.1, 0.9],
        })
        keyword_map = pd.DataFrame({
            "complaint_type": [
                "Linked Type", "At Threshold Type", "Low Score Type", "No Category Type",
            ],
            "category_group": [
                "Food & Restaurants", "Retail", "Retail", "No related category",
            ],
            "priority": [1, 1, 1, 1],
        })

        matches = integrate_features.match_by_features(
            df311, similarity, 0.2, keyword_map=keyword_map,
        )

        self.assertEqual(matches["service_request_id"].tolist(), ["linked", "at-threshold"])
        self.assertEqual(
            matches["category_group"].tolist(), ["Food & Restaurants", "Retail"],
        )
        self.assertEqual(matches["similarity"].tolist(), [0.25, 0.20])
        self.assertEqual(matches["strategy"].tolist(), ["B", "B"])

    def test_strategy_b_reports_thresholds_and_keyword_map_share(self):
        df311 = pd.DataFrame({
            "complaint_type": ["Sanitation Violation", "Pothole Repair"],
        })
        similarity = pd.DataFrame({
            "complaint_type": ["Sanitation Violation", "Sanitation Violation", "Pothole Repair"],
            "category_group": ["Food & Restaurants", "Retail", "Retail"],
            "similarity": [0.3, 0.1, 0.8],
        })
        keyword_map = pd.DataFrame({
            "complaint_type": config.BUSINESS_RELATED_TYPES + ["Pothole Repair"],
            "category_group": [
                "Food & Restaurants", "Food & Restaurants", "Food & Restaurants",
                "Home & Local Services", "Retail", "Food & Restaurants",
                "Food & Restaurants", "No related category",
            ],
            "priority": [1] * 8,
        })

        report = integrate_features._threshold_report(df311, similarity, keyword_map)
        check = integrate_features._keyword_map_check(similarity, keyword_map)

        self.assertEqual(report["threshold"].tolist(), [0.1, 0.2, 0.3])
        self.assertEqual(report["matched_types"].tolist(), [1, 1, 1])
        self.assertEqual(report["total_types"].tolist(), [2, 2, 2])
        self.assertEqual(check["keyword_map_types"], 7)
        self.assertEqual(check["keyword_map_matches"], 1)
        self.assertAlmostEqual(check["keyword_map_match_rate"], 1 / 7)

    def test_match_hybrid(self):
        business = pd.DataFrame({
            "business_id": ["farther", "nearest", "outside", "wrong-group"],
            "category_group": [
                "Food & Restaurants", "Retail",
                "Food & Restaurants", "Beauty & Personal Care",
            ],
            "lat": [0.0002, 0.0001, 0.002, 0.00005],
            "lon": [0.0, 0.0, 0.0, 0.0],
            "is_open": [1, 0, 1, 1],
        })
        df311 = pd.DataFrame({
            "service_request_id": ["c1", "unlocated"],
            "complaint_type": ["Food Complaint", "Food Complaint"],
            "lat": [0.0, None],
            "lon": [0.0, None],
        })
        similarity = pd.DataFrame({
            "complaint_type": ["Food Complaint"] * 3,
            "category_group": [
                "Food & Restaurants", "Retail", "Beauty & Personal Care",
            ],
            "similarity": [0.4, 0.25, 0.1],
        })

        tree = integrate_geo.build_tree(business)
        matches = integrate_hybrid.match_hybrid(df311, business, tree, similarity, keyword_map=FOOD_MAP)

        self.assertEqual(matches["service_request_id"].tolist(), ["c1"])
        self.assertEqual(matches["business_id"].tolist(), ["farther"])
        self.assertEqual(matches["rank"].tolist(), [1])
        self.assertEqual(matches["strategy"].tolist(), ["C"])
        self.assertGreater(matches.loc[0, "similarity"], 0.2)
        self.assertEqual(matches.loc[0, "n_within_radius"], 3)

    def test_match_hybrid_breaks_score_ties_by_distance(self):
        business = pd.DataFrame({
            "business_id": ["farther", "nearer"],
            "category_group": ["Retail", "Food & Restaurants"],
            "lat": [0.0002, 0.0001],
            "lon": [0.0, 0.0],
            "is_open": [1, 1],
        })
        df311 = pd.DataFrame({
            "service_request_id": ["c1"],
            "complaint_type": ["Food Complaint"],
            "lat": [0.0],
            "lon": [0.0],
        })
        tree = integrate_geo.build_tree(business)
        distances, indices = tree.query(np.radians([[0.0, 0.0]]), k=2)
        near_position, far_position = tree._business_rows[indices[0]]
        near_distance, far_distance = distances[0] * integrate_geo.EARTH_RADIUS_M
        near_similarity = 0.4
        far_similarity = (
            near_similarity * (1 - near_distance / 100) / (1 - far_distance / 100)
        )
        similarity = pd.DataFrame({
            "complaint_type": ["Food Complaint", "Food Complaint"],
            "category_group": [
                business.iloc[near_position]["category_group"],
                business.iloc[far_position]["category_group"],
            ],
            "similarity": [near_similarity, far_similarity],
        })

        matches = integrate_hybrid.match_hybrid(df311, business, tree, similarity, keyword_map=FOOD_MAP)

        self.assertEqual(matches["business_id"].tolist(), ["nearer"])

    def test_types_not_in_keyword_map_never_match(self):
        keyword_map = pd.DataFrame({
            "complaint_type": ["Sanitation Violation"],
            "category_group": ["Food & Restaurants"],
            "priority": [1],
        })
        similarity = pd.DataFrame({
            "complaint_type": ["Sanitation Violation", "Service Not Needed"],
            "category_group": ["Food & Restaurants", "Home & Local Services"],
            "similarity": [0.3, 0.9],
        })
        df311 = pd.DataFrame({
            "service_request_id": ["mapped", "unmapped"],
            "complaint_type": ["Sanitation Violation", "Service Not Needed"],
            "lat": [0.0, 0.0],
            "lon": [0.0, 0.0],
        })
        business = pd.DataFrame({
            "business_id": ["food", "home"],
            "category_group": ["Food & Restaurants", "Home & Local Services"],
            "lat": [0.0001, 0.0001],
            "lon": [0.0, 0.0001],
            "is_open": [1, 1],
        })

        b = integrate_features.match_by_features(df311, similarity, 0.2, keyword_map=keyword_map)
        c = integrate_hybrid.match_hybrid(
            df311, business, integrate_geo.build_tree(business), similarity, keyword_map=keyword_map,
        )

        self.assertEqual(b["service_request_id"].tolist(), ["mapped"])
        self.assertEqual(c["service_request_id"].tolist(), ["mapped"])

    def test_match_hybrid_excludes_unrelated_complaint_types(self):
        business = pd.DataFrame({
            "business_id": ["nearby"],
            "category_group": ["Food & Restaurants"],
            "lat": [0.0],
            "lon": [0.0],
            "is_open": [1],
        })
        df311 = pd.DataFrame({
            "service_request_id": ["c1"],
            "complaint_type": ["Pothole Repair"],
            "lat": [0.0],
            "lon": [0.0],
        })
        similarity = pd.DataFrame({
            "complaint_type": ["Pothole Repair"],
            "category_group": ["Food & Restaurants"],
            "similarity": [0.9],
        })
        keyword_map = pd.DataFrame({
            "complaint_type": ["Pothole Repair"],
            "category_group": ["No related category"],
            "priority": [1],
        })

        matches = integrate_hybrid.match_hybrid(
            df311, business, integrate_geo.build_tree(business), similarity,
            keyword_map=keyword_map,
        )

        self.assertTrue(matches.empty)

    def test_compare_strategies(self):
        df311 = pd.DataFrame({
            "service_request_id": ["c1", "c2", "unlocated"],
            "complaint_type": [
                "Sanitation Violation", "Pothole Repair", "Sanitation Violation",
            ],
            "lat": [0.0, 0.01, None],
            "lon": [0.0, 0.01, None],
        })
        business = pd.DataFrame({
            "business_id": ["food", "retail"],
            "category_group": ["Food & Restaurants", "Retail"],
            "lat": [0.0001, 0.0002],
            "lon": [0.0, 0.0],
            "is_open": [1, 1],
        })
        match_a = pd.DataFrame({
            "service_request_id": ["c1", "c2"],
            "business_id": ["food", "food"],
            "distance_m": [11.1, 0.0],
            "rank": [1, 1],
            "similarity": [np.nan, np.nan],
            "strategy": ["A", "A"],
            "n_within_radius": [1, 0],
            "is_open": [1, 1],
        })
        match_b = pd.DataFrame({
            "service_request_id": ["c1"],
            "complaint_type": ["Sanitation Violation"],
            "category_group": ["Food & Restaurants"],
            "similarity": [0.35],
            "strategy": ["B"],
        })
        match_c = pd.DataFrame({
            "service_request_id": ["c1"],
            "business_id": ["food"],
            "distance_m": [11.1],
            "rank": [1],
            "similarity": [0.35],
            "strategy": ["C"],
            "n_within_radius": [2],
            "is_open": [1],
        })
        similarity = pd.DataFrame({
            "complaint_type": [
                "Sanitation Violation", "Sanitation Violation", "Pothole Repair",
                "Pothole Repair",
            ],
            "category_group": [
                "Food & Restaurants", "Retail", "Food & Restaurants", "Retail",
            ],
            "similarity": [0.35, 0.25, 0.05, 0.15],
            "jaccard_similarity": [0.1, 0.4, 0.1, 0.7],
        })
        keyword_map = pd.DataFrame({
            "complaint_type": config.BUSINESS_RELATED_TYPES + ["Pothole Repair"],
            "category_group": ["Food & Restaurants"] * 7 + ["No related category"],
            "priority": [1] * 8,
            "keywords": ["food"] * 8,
        })

        report = integrate_hybrid.compare_strategies(
            match_a, match_b, match_c, df311, business, similarity, keyword_map,
        ).iloc[0]

        self.assertEqual(report["located_complaints"], 2)
        self.assertEqual(report["A_match_rate"], 0.5)
        self.assertEqual(report["B_match_rate"], 0.5)
        self.assertEqual(report["C_match_rate"], 0.5)
        self.assertEqual(report["A_C_category_agreement"], 1.0)
        self.assertAlmostEqual(report["B_map_accuracy"], 1 / 7)
        self.assertEqual(report["B_match_rate_0.1"], 0.5)
        self.assertEqual(report["B_match_rate_0.3"], 0.5)
        self.assertEqual(report["C_match_rate_0.1"], 0.5)
        self.assertEqual(report["C_match_rate_0.3"], 0.5)
        self.assertEqual(report["jaccard_cosine_types"], 2)
        self.assertEqual(report["jaccard_cosine_agreement"], 0.5)

    def test_build_integrated_dataset(self):
        df311 = pd.DataFrame({
            "service_request_id": ["matched", "unmatched"],
            "complaint_type": ["Food Complaint", "Pothole Repair"],
        })
        business = pd.DataFrame({
            "business_id": ["biz-1"],
            "category_group": ["Food & Restaurants"],
            "name": ["Cafe"],
            "lat": [39.95],
            "lon": [-75.16],
        })
        matches = pd.DataFrame({
            "service_request_id": ["matched"],
            "business_id": ["biz-1"],
            "distance_m": [12.0],
            "rank": [1],
            "similarity": [0.4],
            "strategy": ["C"],
            "n_within_radius": [2],
            "is_open": [1],
        })

        integrated = integrate_hybrid.build_integrated_dataset(df311, business, matches)

        self.assertEqual(len(integrated), 2)
        self.assertEqual(integrated.loc[0, "matched_business_id"], "biz-1")
        self.assertEqual(integrated.loc[0, "business_category_group"], "Food & Restaurants")
        self.assertEqual(integrated.loc[0, "match_distance_m"], 12.0)
        self.assertTrue(pd.isna(integrated.loc[1, "matched_business_id"]))


if __name__ == "__main__":
    unittest.main()
