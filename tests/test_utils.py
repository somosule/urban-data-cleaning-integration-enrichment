import unittest
import csv
import tempfile
from pathlib import Path
from unittest.mock import patch

from src import utils


class TestUtils(unittest.TestCase):
    def test_stage_timer(self):
        with tempfile.TemporaryDirectory() as directory:
            tables = Path(directory)
            with patch.object(utils, "TABLES", tables):
                with utils.stage_timer("clean"):
                    _ = [0] * 100

            with (tables / "runtime_log.csv").open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["stage"], "clean")
            self.assertGreaterEqual(float(rows[0]["seconds"]), 0)
            self.assertGreaterEqual(float(rows[0]["peak_mb"]), 0)
            self.assertIn("T", rows[0]["timestamp"])

    def test_log_shape(self):
        class Frame:
            shape = (2, 2)

        frame = Frame()

        with tempfile.TemporaryDirectory() as directory:
            tables = Path(directory)
            with patch.object(utils, "TABLES", tables):
                result = utils.log_shape(frame, "311", "clean")

            with (tables / "row_counts.csv").open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))

            self.assertIs(result, frame)
            self.assertEqual(rows, [{
                "dataset": "311",
                "step": "clean",
                "rows": "2",
                "columns": "2",
            }])


if __name__ == "__main__":
    unittest.main()
