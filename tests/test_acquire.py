"""Tests for src/acquire.py (S4). They use tiny made-up files, so no real data is needed.

log_shape is replaced with a pass-through, so these tests do not depend on utils.py.
Run: python -m unittest tests.test_acquire -v
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

from src import acquire, config


def _passthrough(df, dataset, step):
    return df


@mock.patch("src.acquire.log_shape", _passthrough)
class TestAcquire(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    # ---- helpers ----
    def _write_jsonl(self, name, records):
        path = self.dir / name
        with open(path, "w") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")
        return path

    def _business_file(self):
        rows = [
            {"business_id": "b1", "city": "Philadelphia", "state": "PA", "postal_code": "19103"},
            {"business_id": "b2", "city": " philadelphia ", "state": "PA", "postal_code": "19147"},  # spaces and case
            {"business_id": "b3", "city": "Philadelphia", "state": "PA", "postal_code": "19004"},  # outside city ZIPs
            {"business_id": "b4", "city": "Philadelphia", "state": "NJ", "postal_code": "19103"},  # wrong state
            {"business_id": "b5", "city": "Tampa", "state": "FL", "postal_code": "33602"},
            {"business_id": "b6", "city": "Philadelphia", "state": "PA", "postal_code": ""},       # no ZIP
        ]
        return self._write_jsonl("business.json", rows)

    # ---- tests ----
    def test_load_311(self):
        path = self.dir / "311.csv"
        path.write_text("service_request_id,zipcode,lat\n0001,19103,39.9\n0002,,\n")
        df = acquire.load_311(path)
        self.assertEqual(df.shape, (2, 3))
        self.assertEqual(df.loc[0, "service_request_id"], "0001")  # leading zeros kept: read as text
        self.assertEqual(df.loc[0, "zipcode"], "19103")
        self.assertTrue(pd.isna(df.loc[1, "zipcode"]))

    def test_check_311_columns(self):
        cols = [c for c in config.EXPECTED_311_COLUMNS if c != "media_url"] + ["service_type"]
        df = pd.DataFrame([["x"] * len(cols)], columns=cols)
        df["subject"] = ""  # present but empty
        out = self.dir / "column_check.csv"
        table = acquire.check_311_columns(df, out_path=out).set_index("column")
        self.assertTrue(out.exists())
        self.assertEqual(table.loc["media_url", "status"], "missing from file")
        self.assertEqual(table.loc["service_type", "status"], "extra (not in brief)")
        self.assertEqual(table.loc["service_request_id", "status"], "present")
        self.assertEqual(table.loc["subject", "empty_pct"], 100.0)
        self.assertIn("100% empty", table.loc["subject", "note"])
        self.assertEqual(len(table), len(config.EXPECTED_311_COLUMNS) + 1)

    def test_load_yelp_business(self):
        df = acquire.load_yelp_business(self._business_file())
        self.assertEqual(sorted(df["business_id"]), ["b1", "b2"])

    def test_load_yelp_business_keeps_zip_as_text(self):
        df = acquire.load_yelp_business(self._business_file())
        self.assertEqual(df.loc[df["business_id"] == "b1", "postal_code"].iloc[0], "19103")

    def test_load_yelp_reviews(self):
        reviews = []
        for i in range(25):
            reviews.append({"review_id": f"r{i}", "user_id": f"u{i}", "business_id": "b1" if i % 5 == 0 else "zz",
                            "stars": 4, "useful": 0, "funny": 0, "cool": 0, "text": "Clean and friendly.",
                            "date": "2019-05-01 12:00:00"})
        path = self._write_jsonl("review.json", reviews)
        # chunksize 7 forces several chunks, so rows kept from every chunk are tested
        df = acquire.load_yelp_reviews(["b1"], path=path, chunksize=7)
        self.assertEqual(len(df), 5)
        self.assertEqual(list(df.columns), acquire.REVIEW_COLUMNS)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(df["date"]))
        self.assertEqual(acquire._ROW_COUNTS["yelp_review_raw"], 25)

    def test_schema_has_no_example_values(self):
        df = pd.DataFrame({"name": ["Joe's Diner", None], "attributes": [{"a": 1}, None]})
        schema = acquire._schema(df)
        self.assertEqual(list(schema.columns), ["column", "dtype", "non_empty", "empty_pct", "distinct_values"])
        self.assertNotIn("Joe's Diner", schema.to_string())
        self.assertEqual(schema.loc[schema["column"] == "name", "empty_pct"].iloc[0], 50.0)

    def test_sha256(self):
        path = self.dir / "a.txt"
        path.write_bytes(b"abc")
        self.assertEqual(acquire._sha256(path),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")


if __name__ == "__main__":
    unittest.main()
