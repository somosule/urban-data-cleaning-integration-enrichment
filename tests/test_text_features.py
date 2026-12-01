import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src import config, text_features


class TestTextFeatures(unittest.TestCase):
    def setUp(self):
        # log_shape appends to results/tables/row_counts.csv: send it to a temporary folder
        self._tmp = tempfile.TemporaryDirectory()
        self._patch = patch.object(text_features, "log_shape", lambda df, dataset, step: df)
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self._tmp.cleanup()

    def test_summarize_complaints(self):
        df311 = pd.DataFrame({
            "complaint_type": ["Illegal Dumping"] * 4 + ["Pothole Repair"] * 2 + ["Service Not Needed"],
            "service_name": ["Illegal Dumping"] * 4 + ["Pothole Repair", "Street Defect"] + ["Service Not Needed"],
            "zipcode": ["19134", "19134", "19140", None, "19103", "19103", "19103"],
            "status_notes": ["Issue Resolved", "Issue Resolved", "No note", "Referred", "No note", "No note", "No note"],
            "days_to_close": [1.0, 3.0, None, 5.0, 10.0, 20.0, 0.1],
            "is_service_not_needed": [False] * 6 + [True],
        })

        summary = text_features.summarize_complaints(df311).set_index("complaint_type")

        self.assertNotIn("Service Not Needed", summary.index)           # flagged rows left out
        dumping = summary.loc["Illegal Dumping"]
        self.assertEqual(dumping["complaints"], 4)
        self.assertIn("illegal dumping", dumping["key_terms"])           # two-word phrase
        self.assertTrue(dumping["top_zipcodes"].startswith("19134 (2)"))
        self.assertEqual(dumping["top_status_note"], "Issue Resolved")   # "No note" ignored
        self.assertEqual(dumping["median_days_to_close"], 3.0)           # open case excluded
        self.assertEqual(summary.loc["Pothole Repair", "top_status_note"], "No note")
        self.assertIn("street defect", summary.loc["Pothole Repair", "key_terms"])  # 50% of its rows
        self.assertNotIn("address", summary.columns)                     # counts only

    def test_rare_label_terms_left_out(self):
        df311 = pd.DataFrame({
            "complaint_type": ["Rubbish Collection"] * 20,
            "service_name": ["Rubbish Collection"] * 19 + ["Sanitation Dumpster Violation"],
            "zipcode": ["19147"] * 20, "status_notes": ["No note"] * 20, "days_to_close": [1.0] * 20,
        })

        terms = text_features.summarize_complaints(df311)["key_terms"].iloc[0]

        self.assertIn("rubbish collection", terms)
        self.assertNotIn("dumpster", terms)           # used by 1 of 20 complaints (5%)

    def test_preprocess_text(self):
        tokens = text_features.preprocess_text("The RATS were everywhere, and the kitchen smells!")

        self.assertIn("rat", tokens)          # lower case and lemmatized
        self.assertIn("kitchen", tokens)
        self.assertIn("smell", tokens)
        self.assertNotIn("the", tokens)       # stopwords removed
        self.assertNotIn("and", tokens)
        self.assertEqual(text_features.preprocess_text(None), [])

    def test_no_one_letter_lemmas(self):
        tokens = text_features.preprocess_text("The bartender treated us really well")

        self.assertNotIn("u", tokens)         # WordNet lemmatizes "us" to "u"
        self.assertTrue(all(len(t) > 1 for t in tokens))

    def test_prepare_reviews(self):
        reviews = pd.DataFrame({
            "business_id": ["dup", "keep", "keep", "keep", "keep"],
            "stars": [5, 4, 4, 3, 2],
            "date": ["2019-05-01", "2020-01-01", "2020-01-01", "2016-03-01", "2021-07-07"],
            "text": ["great food", "nice", "nice", "old review", "dirty floors"],
        })
        id_map = pd.DataFrame({"dropped_business_id": ["dup"], "kept_business_id": ["keep"]})

        out = text_features.prepare_reviews(reviews, id_map)

        self.assertEqual(set(out["business_id"]), {"keep"})          # duplicate listing moved
        self.assertEqual(len(out), 3)                                  # repeat and 2016 review dropped
        self.assertEqual(sorted(out["text"]), ["dirty floors", "great food", "nice"])

    def test_category_keywords(self):
        reviews = pd.DataFrame({
            "business_id": ["r1"] * 4 + ["s1"] * 4,
            "text": ["delicious pasta and pizza", "pizza was delicious", "great pasta, great pizza",
                     "delicious dessert"] +
                    ["nice haircut and friendly stylist", "best haircut", "stylist was friendly",
                     "haircut was quick"],
        })
        business = pd.DataFrame({"business_id": ["r1", "s1"],
                                 "category_group": ["Food & Restaurants", "Beauty & Personal Care"]})

        keywords = text_features.category_keywords(reviews, business, top_n=2, min_df=1)

        food = keywords[keywords["category_group"] == "Food & Restaurants"]["keyword"].tolist()
        beauty = keywords[keywords["category_group"] == "Beauty & Personal Care"]["keyword"].tolist()
        self.assertEqual(len(food), 2)
        self.assertTrue(set(food) <= {"delicious", "pizza", "pasta", "great", "dessert"})
        self.assertTrue(set(beauty) <= {"haircut", "stylist", "friendly", "nice", "best", "quick"})
        self.assertNotIn("text", keywords.columns)                     # words only

    def test_category_keywords_skip_other(self):
        reviews = pd.DataFrame({"business_id": ["r1", "r1", "o1"], "text": ["tasty pizza", "pizza", "odd"]})
        business = pd.DataFrame({"business_id": ["r1", "o1"], "category_group": ["Food & Restaurants", "Other"]})

        keywords = text_features.category_keywords(reviews, business, top_n=1, min_df=1)

        self.assertEqual(set(keywords["category_group"]), {"Food & Restaurants"})

    def test_business_text_features(self):
        texts_a = ["The floor was dirty"] * 3 + ["Great tacos"] * 7     # 10 reviews, 3 mentions
        texts_b = ["Saw rats near the door"] + ["Lovely staff"] * 8     # 9 reviews: too few
        reviews = pd.DataFrame({"business_id": ["a"] * 10 + ["b"] * 9, "text": texts_a + texts_b})

        out = text_features.business_text_features(reviews)

        self.assertEqual(out.columns.tolist(), ["business_id", "n_reviews", "cleanliness_rate"])
        self.assertEqual(out["business_id"].tolist(), ["a"])            # b has under 10 reviews
        self.assertEqual(out["n_reviews"].iloc[0], 10)
        self.assertAlmostEqual(out["cleanliness_rate"].iloc[0], 0.3)

    def test_cleanliness_counts_plurals_and_praise(self):
        reviews = pd.DataFrame({
            "business_id": ["c"] * 10,
            "text": ["Roaches everywhere", "Very clean place", "Mice in the kitchen"] + ["Tasty"] * 7,
        })

        out = text_features.business_text_features(reviews)

        self.assertAlmostEqual(out["cleanliness_rate"].iloc[0], 0.3)    # roaches, clean, mice

    def test_cleanliness_counts_other_word_forms(self):
        reviews = pd.DataFrame({
            "business_id": ["d"] * 10,
            "text": ["The cleaning was poor", "Tables were dirtier than last time", "It smelled odd",
                     "Recently cleaned"] + ["Tasty"] * 6,
        })

        out = text_features.business_text_features(reviews)

        self.assertAlmostEqual(out["cleanliness_rate"].iloc[0], 0.4)    # forms the lemmatizer misses

    def test_run_needs_inputs(self):
        with patch.object(config, "CLEAN_311", Path(self._tmp.name) / "missing.pkl"):
            with self.assertRaises(FileNotFoundError):
                text_features.run()


if __name__ == "__main__":
    unittest.main()
