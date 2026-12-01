"""Phase 3, Strategy B: feature-based matching. Owner: Patrick (P4).

Public functions (see docs/data_contract.md):
    build_texts(keyword_map, business, keywords) label texts for complaints and Yelp groups
    complaint_category_similarity(df311, business) cosine and Jaccard scores
    match_by_features(df311, similarity, threshold, keyword_map) matched complaint rows
    run()                                     save MATCH_B and the Strategy B report
"""

import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src import config
from src.clean_yelp import GROUP_LABELS
from src.text_features import preprocess_text
from src.utils import log_shape, stage_timer


SIMILARITY_COLUMNS = [
    "complaint_type", "category_group", "similarity", "jaccard_similarity",
]
MATCH_COLUMNS = [
    "service_request_id", "complaint_type", "category_group", "similarity", "strategy",
]
TOKEN_PATTERN = re.compile(r"(?u)\b\w\w+\b")


def _category_groups():
    return [
        group for group in config.CATEGORY_GROUPS
        if group != "Other" and group in GROUP_LABELS
    ]


def _tokens(text):
    return set(preprocess_text(text))


def _keyword_map_frame(keyword_map=None):
    if keyword_map is None:
        keyword_map = pd.read_csv(config.KEYWORD_MAP)
    required = {"complaint_type", "category_group", "priority"}
    missing = required - set(keyword_map.columns)
    if missing:
        raise KeyError(f"keyword_map needs columns: {sorted(missing)}")
    return keyword_map


def _primary_keyword_groups(keyword_map):
    """Return each complaint type's highest-priority group from the keyword map."""
    data = _keyword_map_frame(keyword_map).copy()
    data["priority"] = pd.to_numeric(data["priority"], errors="raise")
    data = data.sort_values(["complaint_type", "priority"], kind="stable")
    return data.drop_duplicates("complaint_type").set_index("complaint_type")["category_group"]


def build_texts(keyword_map, complaint_types):
    """Complaint and category-group documents for Strategy B (D11).

    Complaint text = the complaint_type label plus its keyword-map keywords.
    Group text = the group's Yelp category labels plus the keywords of the map rows linked to it.
    311 and Yelp labels share almost no words, so the keyword map is the bridge between them.
    'Other' is omitted: it has no category labels.
    """
    km = _keyword_map_frame(keyword_map)
    type_keywords = km.groupby("complaint_type")["keywords"].apply(" ".join)
    labels = list(pd.unique(pd.Series(complaint_types).dropna().astype(str)))
    complaint_texts = {t: f"{t} {type_keywords.get(t, '')}".strip() for t in labels}
    linked = km[km["category_group"] != "No related category"]
    group_keywords = linked.groupby("category_group")["keywords"].apply(" ".join)
    category_texts = {
        g: (" ".join(sorted(GROUP_LABELS[g])) + " " + group_keywords.get(g, "")).strip()
        for g in _category_groups()
    }
    return complaint_texts, category_texts


def complaint_category_similarity(df311, business, keyword_map=None):
    """Return every complaint-type/category-group cosine and Jaccard score."""
    if "complaint_type" not in df311.columns:
        raise KeyError("complaint_category_similarity needs complaint_type")

    complaint_texts, category_texts = build_texts(keyword_map, df311["complaint_type"])
    complaint_labels = list(complaint_texts)
    groups = list(category_texts)
    if not complaint_labels or not groups:
        return pd.DataFrame(columns=SIMILARITY_COLUMNS)

    documents = [complaint_texts[label] for label in complaint_labels]
    documents.extend(category_texts[group] for group in groups)
    vectorizer = TfidfVectorizer(
        tokenizer=preprocess_text, lowercase=False, token_pattern=None,   # same text processing as H5 (D09)
        ngram_range=config.LABEL_TFIDF_NGRAM_RANGE,
        min_df=config.LABEL_TFIDF_MIN_DF,
    )
    vectors = vectorizer.fit_transform(documents)
    scores = cosine_similarity(vectors[:len(complaint_labels)],
                               vectors[len(complaint_labels):])

    rows = []
    for complaint_index, complaint in enumerate(complaint_labels):
        complaint_tokens = _tokens(complaint_texts[complaint])
        for group_index, group in enumerate(groups):
            group_tokens = _tokens(category_texts[group])
            union = complaint_tokens | group_tokens
            jaccard = len(complaint_tokens & group_tokens) / len(union) if union else 0.0
            rows.append({
                "complaint_type": complaint,
                "category_group": group,
                "similarity": float(scores[complaint_index, group_index]),
                "jaccard_similarity": jaccard,
            })
    return pd.DataFrame(rows, columns=SIMILARITY_COLUMNS)


def _best_group_scores(similarity):
    required = {"complaint_type", "category_group", "similarity"}
    missing = required - set(similarity.columns)
    if missing:
        raise KeyError(f"similarity needs columns: {sorted(missing)}")
    groups = {group: index for index, group in enumerate(config.CATEGORY_GROUPS)}
    data = similarity.copy()
    data["similarity"] = pd.to_numeric(data["similarity"], errors="coerce")
    data["_group_order"] = data["category_group"].map(groups).fillna(len(groups))
    data = data.sort_values(
        ["complaint_type", "similarity", "_group_order"],
        ascending=[True, False, True],
        kind="stable",
        na_position="last",
    )
    return data.drop_duplicates("complaint_type").drop(columns="_group_order")


def _matched_types(similarity, threshold, keyword_map):
    primary_groups = _primary_keyword_groups(keyword_map)
    best = _best_group_scores(similarity)
    no_related = primary_groups[primary_groups == "No related category"].index
    best = best[
        best["similarity"].ge(threshold)
        & ~best["complaint_type"].isin(no_related)
        & best["complaint_type"].isin(primary_groups.index)   # types not in the map never match (C9)
        & best["category_group"].ne("Other")
    ]
    return best


def match_by_features(df311, similarity, threshold, keyword_map=None):
    """Match each complaint to its best group if its cosine reaches ``threshold``."""
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1")
    required = {"service_request_id", "complaint_type"}
    missing = required - set(df311.columns)
    if missing:
        raise KeyError(f"match_by_features needs 311 columns: {sorted(missing)}")

    matched = _matched_types(similarity, threshold, keyword_map)
    if matched.empty:
        return pd.DataFrame(columns=MATCH_COLUMNS)

    assignments = matched[["complaint_type", "category_group", "similarity"]]
    output = df311[["service_request_id", "complaint_type"]].merge(
        assignments, on="complaint_type", how="inner", validate="many_to_one",
    )
    output["strategy"] = "B"
    return output[MATCH_COLUMNS]


def _threshold_report(df311, similarity, keyword_map):
    keyword_map = _keyword_map_frame(keyword_map)
    complaint_types = pd.unique(df311["complaint_type"].dropna().astype(str))
    rows = []
    for threshold in config.SIMILARITY_THRESHOLDS_TO_COMPARE:
        matched = _matched_types(similarity, threshold, keyword_map)
        rows.append({
            "threshold": threshold,
            "matched_types": int(matched["complaint_type"].nunique()),
            "total_types": len(complaint_types),
            "match_rate": (
                float(matched["complaint_type"].nunique() / len(complaint_types))
                if len(complaint_types) else 0.0
            ),
        })
    return pd.DataFrame(rows)


def _keyword_map_check(similarity, keyword_map):
    """Share of the seven D21 business-related types matching their primary map group."""
    primary_groups = _primary_keyword_groups(keyword_map)
    expected = primary_groups.reindex(config.BUSINESS_RELATED_TYPES)
    if expected.isna().any():
        missing = expected[expected.isna()].index.tolist()
        raise ValueError(f"keyword map has no primary group for linked types: {missing}")

    best = _best_group_scores(similarity).set_index("complaint_type")
    correct = 0
    for complaint_type in config.BUSINESS_RELATED_TYPES:
        if complaint_type not in best.index:
            continue
        row = best.loc[complaint_type]
        if (
            pd.notna(row["similarity"])
            and row["similarity"] >= config.SIMILARITY_THRESHOLD
            and row["category_group"] == expected.loc[complaint_type]
        ):
            correct += 1
    total = len(config.BUSINESS_RELATED_TYPES)
    return {
        "keyword_map_matches": correct,
        "keyword_map_types": total,
        "keyword_map_match_rate": correct / total if total else 0.0,
    }


def run():
    """Run the stage, save MATCH_B, and report threshold and keyword-map checks."""
    with stage_timer("integrate_features"):
        df311 = pd.read_pickle(config.CLEAN_311)
        business = pd.read_pickle(config.CLEAN_BUSINESS)
        keyword_map = _keyword_map_frame()

        similarity = complaint_category_similarity(df311, business, keyword_map)
        matches = match_by_features(
            df311, similarity, config.SIMILARITY_THRESHOLD, keyword_map=keyword_map,
        )
        log_shape(matches, "matches_b_features", "MATCH_B rows")
        config.MATCH_B.parent.mkdir(parents=True, exist_ok=True)
        matches.to_pickle(config.MATCH_B)

        report = _threshold_report(df311, similarity, keyword_map)
        check = _keyword_map_check(similarity, keyword_map)
        report["keyword_map_matches"] = np.nan
        report["keyword_map_types"] = np.nan
        report["keyword_map_match_rate"] = np.nan
        row_02 = report["threshold"].eq(config.SIMILARITY_THRESHOLD)
        for column, value in check.items():
            report.loc[row_02, column] = value

        config.STRATEGY_B_REPORT.parent.mkdir(parents=True, exist_ok=True)
        report.to_csv(config.STRATEGY_B_REPORT, index=False)
        print(report.to_string(index=False))


if __name__ == "__main__":
    run()
