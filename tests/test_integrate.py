import unittest
import pandas as pd

from src import integrate_geo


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

    @unittest.skip("TODO")
    def test_complaint_category_similarity(self):
        pass

    @unittest.skip("TODO")
    def test_match_by_features(self):
        pass

    @unittest.skip("TODO")
    def test_match_hybrid(self):
        pass

    @unittest.skip("TODO")
    def test_compare_strategies(self):
        pass

    @unittest.skip("TODO")
    def test_build_integrated_dataset(self):
        pass


if __name__ == "__main__":
    unittest.main()
