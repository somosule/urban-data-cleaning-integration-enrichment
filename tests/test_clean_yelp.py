"""Tests for src/clean_yelp.py (S7). Tiny made-up businesses, so no real data is needed.

log_shape is replaced with a pass-through, so these tests do not write the shared logs.
Run: python -m unittest tests.test_clean_yelp -v
"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from src import clean_yelp, config


def _passthrough(df, dataset, step):
    return df


def _raw(rows):
    cols = ["business_id", "name", "address", "city", "state", "postal_code", "latitude",
            "longitude", "stars", "review_count", "is_open", "attributes", "categories", "hours"]
    return pd.DataFrame(rows, columns=cols)


@mock.patch("src.clean_yelp.log_shape", _passthrough)
class TestCleanYelp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _clean(self, rows):
        return clean_yelp.clean_business_fields(_raw(rows))

    def test_clean_business_fields(self):
        df = self._clean([
            ["b1", "  Joe's   Diner ", "1 Main St", "Philadelphia", "PA", "19103-1234", "39.95", "-75.16",
             4.5, 10, 1, None, "Restaurants, Diners", None],
            ["b2", "Shop", "", "Phila", "PA", "", 39.96, -75.17, 3.0, 5, 0, None, None, None],
        ])
        self.assertEqual(list(df.columns), clean_yelp.KEEP)
        self.assertEqual(df.loc[0, "name"], "Joe's Diner")          # spaces trimmed and collapsed
        self.assertEqual(df.loc[0, "zipcode_typed"], "19103")       # ZIP+4 cut to 5 digits, kept as text
        self.assertTrue(pd.isna(df.loc[1, "zipcode_typed"]))        # blank ZIP becomes missing
        self.assertTrue(pd.isna(df.loc[1, "address"]))              # blank address becomes missing
        self.assertAlmostEqual(df.loc[0, "lat"], 39.95)             # text coordinates become numbers

    def test_add_zip_district(self):
        zips = gpd.GeoDataFrame({"CODE": ["19001", "19002"]},
                                geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:4326")
        districts = gpd.GeoDataFrame({"DISTRICT": ["5"]}, geometry=[box(0, 0, 2, 1)], crs="EPSG:4326")
        hoods = gpd.GeoDataFrame({"LISTNAME": ["Hood A"]}, geometry=[box(0, 0, 1, 1)], crs="EPSG:4326")
        zip_path, district_path = self.dir / "z.geojson", self.dir / "d.geojson"
        hood_path = self.dir / "n.geojson"
        zips.to_file(zip_path, driver="GeoJSON")
        districts.to_file(district_path, driver="GeoJSON")
        hoods.to_file(hood_path, driver="GeoJSON")
        df = pd.DataFrame({"business_id": ["a", "b", "c"], "lat": [0.5, 0.5, 5.0], "lon": [0.5, 1.5, 5.0],
                           "zipcode_typed": ["19001", "19099", "19001"]})
        out = clean_yelp.add_zip_district(df, zip_path=zip_path, district_path=district_path,
                                          neighborhood_path=hood_path)
        self.assertEqual(out.loc[0, "zipcode"], "19001")
        self.assertEqual(out.loc[1, "zipcode"], "19002")   # location wins over the typed ZIP
        self.assertTrue(pd.isna(out.loc[2, "zipcode"]))    # in no polygon: missing, not guessed
        self.assertEqual(out.loc[0, "district"], "5")
        self.assertEqual(out.loc[0, "neighborhood"], "Hood A")   # LISTNAME renamed (D16)
        self.assertTrue(pd.isna(out.loc[1, "neighborhood"]))     # in no neighbourhood: missing (C6)

    def test_deduplicate_businesses(self):
        df = pd.DataFrame({
            "business_id": ["old", "new", "x1", "x2", "t1", "t2"],
            "name": ["Bridget Foy's", "Bridget Foys", "Cafe", "Cafe", "Food Truck", "Food Truck"],
            "address": ["200 South St", "200 South St.", "5 Elm St", "5 Elm St", None, None],
            "is_open": [0, 1, 1, 1, 1, 1],
            "review_count": [312, 18, 50, 80, 10, 10],
        })
        map_path = self.dir / "map.csv"
        out = clean_yelp.deduplicate_businesses(df, map_path=map_path)
        kept = set(out["business_id"])
        self.assertIn("new", kept)        # the open listing wins over more reviews
        self.assertNotIn("old", kept)
        self.assertIn("x2", kept)         # same status: more reviews wins
        self.assertTrue({"t1", "t2"} <= kept)  # no address: not deduplicated
        id_map = pd.read_csv(map_path)
        self.assertEqual(dict(zip(id_map["dropped_business_id"], id_map["kept_business_id"])),
                         {"old": "new", "x1": "x2"})

    def test_normalize_categories(self):
        df = pd.DataFrame({"categories": ["Restaurants, Bars, Nightlife", "Pizza, Restaurants",
                                          "Hair Salons", "Something Unusual", None]})
        out = clean_yelp.normalize_categories(df)
        self.assertEqual(list(out["category_group"]),
                         ["Nightlife & Bars", "Food & Restaurants", "Beauty & Personal Care", "Other", "Other"])
        self.assertTrue(out.loc[0, "is_food_restaurants"])  # flags keep every group a business is in
        self.assertTrue(out.loc[0, "is_nightlife_bars"])
        self.assertTrue(out.loc[3, "is_other"])

    def test_every_group_has_labels(self):
        for group in config.CATEGORY_GROUPS:
            if group != clean_yelp.OTHER:
                self.assertIn(group, clean_yelp.GROUP_LABELS)

    def test_category_cluster_check(self):
        labels = ["Restaurants, Pizza", "Hair Salons, Beauty & Spas", "Auto Repair, Automotive",
                  "Shopping, Fashion", "Bars, Nightlife", "Doctors, Health & Medical",
                  "Home Services, Contractors", "Museums, Arts & Entertainment", "Coffee & Tea, Food"]
        df = pd.DataFrame({"categories": labels * 4 + [None, None]})   # two with no labels (Other)
        df = clean_yelp.normalize_categories(df)
        out_path, summary_path = self.dir / "check.csv", self.dir / "summary.csv"
        ari = clean_yelp.category_cluster_check(df, out_path=out_path, summary_path=summary_path)
        self.assertTrue(-1 <= ari <= 1)
        table = pd.read_csv(out_path)
        self.assertEqual(table.drop(columns="category_group").to_numpy().sum(), len(df) - 2)
        self.assertNotIn("Other", set(table["category_group"]))   # unlabelled businesses cannot be clustered
        summary = pd.read_csv(summary_path)
        self.assertEqual(summary["k"].iloc[0], 8)                 # k = groups that have labelled businesses
        self.assertNotIn("name", table.columns)   # counts only

    def test_handle_missing(self):
        df = pd.DataFrame({"business_id": ["a", "b"], "categories": ["Pizza", None],
                           "zipcode": ["19103", None], "is_open": [1, 0]})
        out_path = self.dir / "missing.csv"
        out = clean_yelp.handle_missing(df, out_path=out_path)
        self.assertEqual(len(out), 2)                          # nothing dropped
        self.assertEqual(list(out["has_categories"]), [True, False])
        table = pd.read_csv(out_path).set_index("column")
        self.assertEqual(table.loc["zipcode", "missing"], 1)


if __name__ == "__main__":
    unittest.main()
