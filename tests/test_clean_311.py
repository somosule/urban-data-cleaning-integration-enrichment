import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src import clean_311


class TestClean311(unittest.TestCase):
    def test_drop_unused_columns(self):
        original = [
            "objectid", "service_request_id", "subject", "status", "status_notes",
            "service_name", "service_code", "agency_responsible", "service_notice",
            "requested_datetime", "updated_datetime", "expected_datetime",
            "closed_datetime", "address", "zipcode", "media_url", "lat", "lon",
            "gdb_geomattr_data", "service_type",
        ]
        df = pd.DataFrame(columns=original)

        result = clean_311.drop_unused_columns(df)

        self.assertEqual(result.shape[1], 12)
        self.assertIn("service_type", result.columns)
        self.assertNotIn("subject", result.columns)

    def test_drop_information_requests(self):
        df = pd.DataFrame({
            "service_name": ["Information Request", "Pothole Repair", " information request "],
        })

        result = clean_311.drop_information_requests(df)

        self.assertEqual(result["service_name"].tolist(), ["Pothole Repair"])

    def test_standardize_columns(self):
        df = pd.DataFrame(columns=["Service Name", "Requested-Datetime", "lat"])

        result = clean_311.standardize_columns(df)

        self.assertEqual(
            result.columns.tolist(),
            ["service_name", "requested_datetime", "lat"],
        )

    def test_normalize_complaint_types(self):
        df = pd.DataFrame({
            "service_type": ["Pothole Repair", "Service Not Needed", None],
            "status_notes": ["Issue Resolved", "Service Not Needed", "Other"],
        })

        result = clean_311.normalize_complaint_types(df)

        self.assertNotIn("service_type", result.columns)
        self.assertEqual(result["complaint_type"].iloc[0], "Pothole Repair")
        self.assertTrue(result["is_service_not_needed"].tolist()[1])
        self.assertFalse(result["is_service_not_needed"].tolist()[0])

    def test_clean_coordinates(self):
        df = pd.DataFrame({
            "lat": ["39.95", "0", "-75.16", "40.50", None],
            "lon": ["-75.16", "0", "39.95", "-75.16", "-75.16"],
        })

        result = clean_311.clean_coordinates(df)

        self.assertTrue(result.loc[0, "has_location"])
        self.assertFalse(result.loc[1, "has_location"])
        self.assertFalse(result.loc[2, "has_location"])
        self.assertFalse(result.loc[3, "has_location"])
        self.assertTrue(result.loc[[1, 2, 3, 4], ["lat", "lon"]].isna().all().all())

    def test_clean_addresses(self):
        df = pd.DataFrame({"address": ["-", " 123 Main St ", "", None]})

        result = clean_311.clean_addresses(df)

        self.assertTrue(result["address"].isna().iloc[[0, 2, 3]].all())
        self.assertEqual(result["address"].iloc[1], "123 Main St")

    def test_clean_zip_codes(self):
        df = pd.DataFrame({"zipcode": ["19103", "19103-1234", "19046", "191", None]})

        result = clean_311.clean_zip_codes(df)

        self.assertEqual(result["zipcode"].iloc[0], "19103")
        self.assertEqual(result["zipcode"].iloc[1], "19103")
        self.assertTrue(result["zipcode"].iloc[2:].isna().all())

    @unittest.skipUnless(clean_311.gpd is not None, "geopandas is required")
    def test_add_district(self):
        df = pd.DataFrame({
            "lat": [39.963169, None],
            "lon": [-75.166457, None],
        })

        result = clean_311.add_district(df)

        self.assertIn("district", result.columns)
        if clean_311.COUNCIL_DISTRICTS.exists():
            self.assertEqual(str(result["district"].iloc[0]), "5")
            self.assertTrue(pd.isna(result["district"].iloc[1]))

    def test_deduplicate(self):
        df = pd.DataFrame({
            "service_request_id": ["later", "earliest", "different-address", "missing"],
            "complaint_type": ["Pothole Repair", "Pothole Repair", "Pothole Repair", "Pothole Repair"],
            "address": ["123 Main St", "123 Main St", "456 Oak St", None],
            "requested_datetime": [
                "2025-01-02T15:00:00Z",
                "2025-01-02T14:00:00Z",
                "2025-01-02T14:30:00Z",
                None,
            ],
        })

        result = clean_311.deduplicate(df)

        self.assertEqual(set(result["service_request_id"]), {"earliest", "different-address", "missing"})
        self.assertEqual(len(result), 3)

    def test_flag_close_outliers(self):
        durations = [30] + [day * 86400 for day in range(1, 11)] + [500 * 86400]
        df = pd.DataFrame({
            "requested_datetime": ["2025-01-01T00:00:00Z"] * len(durations),
            "closed_datetime": [
                (pd.Timestamp("2025-01-01T00:00:00Z") + pd.to_timedelta(seconds, unit="s")).isoformat()
                for seconds in durations
            ],
        })

        result = clean_311.flag_close_outliers(df)

        self.assertTrue(result["auto_closed"].iloc[0])
        self.assertFalse(result["auto_closed"].iloc[1])
        self.assertTrue(result["close_outlier"].iloc[-1])

    def test_handle_missing(self):
        df = pd.DataFrame({
            "status": [None, "Closed"],
            "status_notes": [None, "Resolved"],
            "complaint_type": ["Pothole", None],
            "address": ["-", None],
            "zipcode": ["19103", None],
            "lat": ["39.95", None],
            "lon": ["-75.16", None],
            "has_location": [True, False],
        })

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(clean_311, "TABLES", Path(directory)):
                result = clean_311.handle_missing(df)
                report = pd.read_csv(Path(directory) / "missing_values_311.csv")

        self.assertEqual(result["status"].tolist()[0], "Unknown")
        self.assertEqual(result["complaint_type"].tolist()[1], "Unknown")
        self.assertTrue(result["address"].isna().iloc[0])
        self.assertIn("missing_pct", report.columns)
        self.assertIn("strategy", report.columns)

    def test_add_date_columns(self):
        df = pd.DataFrame({
            "requested_datetime": ["2025-01-02T05:30:00Z"],
            "closed_datetime": ["2025-01-02T17:30:00Z"],
        })

        result = clean_311.add_date_columns(df)

        self.assertEqual(result["days_to_close"].iloc[0], 0.5)
        self.assertEqual(result["month"].iloc[0], "January")
        self.assertEqual(result["weekday"].iloc[0], "Thursday")
        self.assertEqual(result["hour"].iloc[0], 0)

    def test_run(self):
        df = pd.DataFrame({
            "objectid": ["1"],
            "service_request_id": ["REQ-1"],
            "subject": [None],
            "status": ["Closed"],
            "status_notes": ["Resolved"],
            "service_name": ["Pothole Repair"],
            "service_code": ["1"],
            "agency_responsible": ["Streets"],
            "service_notice": [None],
            "requested_datetime": ["2025-01-02T15:00:00Z"],
            "updated_datetime": [None],
            "expected_datetime": [None],
            "closed_datetime": ["2025-01-02T16:00:00Z"],
            "address": ["123 Main St"],
            "zipcode": ["19103"],
            "media_url": [None],
            "lat": ["39.95"],
            "lon": ["-75.16"],
            "gdb_geomattr_data": [None],
            "service_type": ["Pothole Repair"],
        })

        with tempfile.TemporaryDirectory() as directory:
            acquired = Path(directory) / "311_acquired.pkl"
            output = Path(directory) / "311_clean.pkl"
            tables = Path(directory) / "tables"
            df.to_pickle(acquired)

            with (
                patch.object(clean_311, "ACQ_311", acquired),
                patch.object(clean_311, "CLEAN_311", output),
                patch.object(clean_311, "TABLES", tables),
                patch.object(clean_311, "stage_timer", lambda _stage: nullcontext()),
                patch.object(clean_311, "log_shape", lambda frame, _dataset, _step: frame),
                patch.object(clean_311, "add_district", lambda frame: frame.assign(district="5")),
            ):
                clean_311.run()

            result = pd.read_pickle(output)

        self.assertEqual(len(result), 1)
        self.assertEqual(result["service_request_id"].iloc[0], "REQ-1")
        self.assertEqual(result["complaint_type"].iloc[0], "Pothole Repair")
        self.assertIn("days_to_close", result.columns)


if __name__ == "__main__":
    unittest.main()
