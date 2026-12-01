"""Phase 3, Strategy C and the comparison. Owner: Patrick (P5).

Public functions (see docs/data_contract.md):
    match_hybrid(df311, business, tree, similarity, ...) rank nearby eligible businesses
    compare_strategies(...)              compare match rates and agreement
    build_integrated_dataset(...)       enrich every complaint with its Strategy C match
    run()                                save MATCH_C and local integrated outputs
"""

import numpy as np
import pandas as pd

from src import config, integrate_features, integrate_geo
from src.utils import log_shape, stage_timer


EARTH_RADIUS_M = integrate_geo.EARTH_RADIUS_M
MATCH_COLUMNS = [
    "service_request_id", "business_id", "distance_m", "rank", "similarity",
    "strategy", "n_within_radius", "is_open",
]


def _located_complaints(df311):
    required = {"service_request_id", "complaint_type", "lat", "lon"}
    missing = required - set(df311.columns)
    if missing:
        raise KeyError(f"Strategy C needs 311 columns: {sorted(missing)}")
    coordinates = df311[["lat", "lon"]].apply(pd.to_numeric, errors="coerce")
    valid = coordinates["lat"].between(-90, 90) & coordinates["lon"].between(-180, 180)
    valid &= coordinates.notna().all(axis=1)
    return coordinates, valid


def _validate_similarity(similarity, include_jaccard=False):
    required = {"complaint_type", "category_group", "similarity"}
    if include_jaccard:
        required.add("jaccard_similarity")
    missing = required - set(similarity.columns)
    if missing:
        raise KeyError(f"similarity needs columns: {sorted(missing)}")
    columns = ["complaint_type", "category_group", "similarity"]
    if include_jaccard:
        columns.append("jaccard_similarity")
    result = similarity[columns].copy()
    if result.duplicated(["complaint_type", "category_group"]).any():
        raise ValueError("similarity must have one row per complaint_type/category_group pair")
    for column in columns[2:]:
        result[column] = pd.to_numeric(result[column], errors="coerce")
    return result


def _best_group_per_type(similarity, score_column):
    groups = {group: index for index, group in enumerate(config.CATEGORY_GROUPS)}
    data = similarity[["complaint_type", "category_group", score_column]].copy()
    data["_group_order"] = data["category_group"].map(groups).fillna(len(groups))
    data = data.sort_values(
        ["complaint_type", score_column, "_group_order"],
        ascending=[True, False, True],
        kind="stable",
        na_position="last",
    )
    return data.drop_duplicates("complaint_type").drop(columns="_group_order")


def _group_scores_by_type(similarity):
    scores = {}
    for row in similarity.itertuples(index=False):
        if pd.notna(row.similarity):
            scores.setdefault(row.complaint_type, {})[row.category_group] = float(row.similarity)
    return scores


def match_hybrid(
    df311, business, tree, similarity, threshold=config.SIMILARITY_THRESHOLD,
    radius_m=config.MATCH_RADIUS_M, keyword_map=None,
):
    """Choose the highest-scoring category-eligible business within ``radius_m``."""
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1")
    if not np.isfinite(radius_m) or radius_m <= 0:
        raise ValueError("radius_m must be a positive finite number")
    required_business = {"business_id", "category_group", "is_open", "lat", "lon"}
    missing = required_business - set(business.columns)
    if missing:
        raise KeyError(f"match_hybrid needs business columns: {sorted(missing)}")

    coordinates, valid_complaints = _located_complaints(df311)
    scores_by_type = _group_scores_by_type(_validate_similarity(similarity))
    if keyword_map is None:
        keyword_map = pd.read_csv(config.KEYWORD_MAP)
    primary_groups = _primary_keyword_groups(keyword_map)
    no_related_types = set(
        primary_groups[primary_groups == "No related category"].index
    )
    if not len(tree.data):
        raise ValueError("match_hybrid needs a tree containing valid business coordinates")
    if not hasattr(tree, "_business_rows"):
        raise ValueError("tree must be created by integrate_geo.build_tree")

    located_positions = np.flatnonzero(valid_complaints.to_numpy())
    if not len(located_positions):
        return pd.DataFrame(columns=MATCH_COLUMNS)

    points = np.radians(coordinates.to_numpy(dtype=float)[located_positions])
    nearby_indices, nearby_distances = tree.query_radius(
        points,
        r=radius_m / EARTH_RADIUS_M,
        return_distance=True,
        sort_results=False,
    )
    business_rows = tree._business_rows
    business_groups = business["category_group"].to_numpy()
    business_ids = business["business_id"].to_numpy()
    business_open = business["is_open"].to_numpy()
    complaint_types = df311["complaint_type"].to_numpy()
    request_ids = df311["service_request_id"].to_numpy()
    rows = []

    for point_index, (candidate_indices, angular_distances) in enumerate(
        zip(nearby_indices, nearby_distances)
    ):
        if not len(candidate_indices):
            continue
        complaint_position = located_positions[point_index]
        complaint_type = complaint_types[complaint_position]
        category_scores = (
            {} if complaint_type in no_related_types or complaint_type not in primary_groups.index
            else scores_by_type.get(complaint_type, {})
        )   # types not in the keyword map never match (C9)
        candidates = []
        for tree_index, angular_distance in zip(candidate_indices, angular_distances):
            business_position = int(business_rows[tree_index])
            similarity_score = category_scores.get(business_groups[business_position])
            if similarity_score is None or similarity_score < threshold:
                continue
            distance_m = float(angular_distance * EARTH_RADIUS_M)
            score = similarity_score * (1 - distance_m / radius_m)
            candidates.append((score, distance_m, business_position, similarity_score))
        if not candidates:
            continue

        # Stable input order breaks any remaining ties after the specified nearer-first tie-break.
        score, distance_m, business_position, similarity_score = min(
            candidates,
            key=lambda candidate: (-round(candidate[0], 12), candidate[1], candidate[2]),
        )
        rows.append({
            "service_request_id": request_ids[complaint_position],
            "business_id": business_ids[business_position],
            "distance_m": round(distance_m, 1),
            "rank": 1,
            "similarity": similarity_score,
            "strategy": "C",
            "n_within_radius": len(candidate_indices),
            "is_open": business_open[business_position],
        })

    return pd.DataFrame(rows, columns=MATCH_COLUMNS)


def _primary_keyword_groups(keyword_map):
    required = {"complaint_type", "category_group", "priority"}
    missing = required - set(keyword_map.columns)
    if missing:
        raise KeyError(f"keyword_map needs columns: {sorted(missing)}")
    data = keyword_map[["complaint_type", "category_group", "priority"]].copy()
    data["priority"] = pd.to_numeric(data["priority"], errors="raise")
    data = data.sort_values(["complaint_type", "priority"], kind="stable")
    return data.drop_duplicates("complaint_type").set_index("complaint_type")["category_group"]


def _match_rate(match_ids, located_ids):
    return len(set(match_ids) & located_ids) / len(located_ids) if located_ids else 0.0


def compare_strategies(
    match_a, match_b, match_c, df311, business, similarity, keyword_map=None, tree=None,
):
    """Compare A, B and C on located complaints, including threshold and type checks."""
    if keyword_map is None:
        keyword_map = pd.read_csv(config.KEYWORD_MAP)
    similarity = _validate_similarity(similarity, include_jaccard=True)
    _, valid_complaints = _located_complaints(df311)
    located = df311.loc[valid_complaints]
    located_ids = set(located["service_request_id"].dropna())
    total_located = len(located_ids)
    if tree is None:
        tree = integrate_geo.build_tree(business)

    required_a = {"service_request_id", "business_id", "n_within_radius", "rank"}
    missing_a = required_a - set(match_a.columns)
    if missing_a:
        raise KeyError(f"match_a needs columns: {sorted(missing_a)}")
    missing_b = {"service_request_id", "complaint_type", "category_group"} - set(match_b.columns)
    if missing_b:
        raise KeyError(f"match_b needs columns: {sorted(missing_b)}")
    missing_c = {"service_request_id", "business_id"} - set(match_c.columns)
    if missing_c:
        raise KeyError(f"match_c needs columns: {sorted(missing_c)}")

    a_matched = match_a.loc[
        match_a["n_within_radius"].gt(0), "service_request_id",
    ].dropna()
    b_matched = match_b["service_request_id"].dropna()
    c_matched = match_c["service_request_id"].dropna()

    primary_groups = _primary_keyword_groups(keyword_map)
    expected_groups = primary_groups.reindex(config.BUSINESS_RELATED_TYPES)
    if expected_groups.isna().any():
        missing_types = expected_groups[expected_groups.isna()].index.tolist()
        raise ValueError(f"keyword map has no primary group for linked types: {missing_types}")
    b_groups = match_b.dropna(subset=["complaint_type", "category_group"])
    b_groups = b_groups.drop_duplicates("complaint_type").set_index("complaint_type")[
        "category_group"
    ]
    b_map_matches = sum(
        complaint_type in b_groups.index
        and b_groups.loc[complaint_type] == expected_groups.loc[complaint_type]
        for complaint_type in config.BUSINESS_RELATED_TYPES
    )
    b_map_types = len(config.BUSINESS_RELATED_TYPES)

    cosine_best = _best_group_per_type(similarity, "similarity").set_index("complaint_type")
    jaccard_best = _best_group_per_type(similarity, "jaccard_similarity").set_index(
        "complaint_type"
    )
    common_types = cosine_best.index.intersection(jaccard_best.index)
    jaccard_agreements = sum(
        cosine_best.loc[complaint_type, "category_group"]
        == jaccard_best.loc[complaint_type, "category_group"]
        for complaint_type in common_types
    )

    a_nearest = match_a.sort_values(["service_request_id", "rank"], kind="stable")
    a_nearest = a_nearest.drop_duplicates("service_request_id")
    a_nearest = a_nearest[a_nearest["n_within_radius"].gt(0)][
        ["service_request_id", "business_id"]
    ].rename(columns={"business_id": "a_business_id"})
    c_top = match_c[["service_request_id", "business_id"]].drop_duplicates(
        "service_request_id"
    ).rename(columns={"business_id": "c_business_id"})
    category_by_business = business.drop_duplicates("business_id").set_index(
        "business_id"
    )["category_group"]
    pairs = a_nearest.merge(c_top, on="service_request_id", how="inner")
    pairs = pairs[
        pairs["service_request_id"].isin(located_ids)
    ].copy()
    pairs["a_category_group"] = pairs["a_business_id"].map(category_by_business)
    pairs["c_category_group"] = pairs["c_business_id"].map(category_by_business)
    comparable_pairs = pairs.dropna(subset=["a_category_group", "c_category_group"])
    same_category = comparable_pairs["a_category_group"].eq(
        comparable_pairs["c_category_group"]
    )
    agreement_total = len(comparable_pairs)
    agreement_matches = int(same_category.sum())

    result = {
        "located_complaints": total_located,
        "A_matched": len(set(a_matched) & located_ids),
        "A_match_rate": _match_rate(a_matched, located_ids),
        "B_matched": len(set(b_matched) & located_ids),
        "B_match_rate": _match_rate(b_matched, located_ids),
        "C_matched": len(set(c_matched) & located_ids),
        "C_match_rate": _match_rate(c_matched, located_ids),
        "A_C_comparable": agreement_total,
        "A_C_same_category": agreement_matches,
        "A_C_category_agreement": (
            agreement_matches / agreement_total if agreement_total else 0.0
        ),
        "B_map_matches": b_map_matches,
        "B_map_types": b_map_types,
        "B_map_accuracy": b_map_matches / b_map_types if b_map_types else 0.0,
        "jaccard_cosine_agreeing_types": int(jaccard_agreements),
        "jaccard_cosine_types": len(common_types),
        "jaccard_cosine_agreement": (
            jaccard_agreements / len(common_types) if len(common_types) else 0.0
        ),
    }

    for threshold in (0.1, 0.3):
        b_threshold_matches = integrate_features.match_by_features(
            df311, similarity, threshold, keyword_map=keyword_map,
        )
        c_threshold_matches = match_hybrid(
            df311, business, tree, similarity, threshold=threshold,
            keyword_map=keyword_map,
        )
        b_rate = _match_rate(b_threshold_matches["service_request_id"], located_ids)
        c_rate = _match_rate(c_threshold_matches["service_request_id"], located_ids)
        label = f"{threshold:.1f}"
        result[f"B_matched_{label}"] = len(
            set(b_threshold_matches["service_request_id"]) & located_ids
        )
        result[f"B_match_rate_{label}"] = b_rate
        result[f"C_matched_{label}"] = len(
            set(c_threshold_matches["service_request_id"]) & located_ids
        )
        result[f"C_match_rate_{label}"] = c_rate

    return pd.DataFrame([result])


def build_integrated_dataset(df311, business, matches):
    """Return one enriched row per complaint, retaining unmatched complaints."""
    if "service_request_id" not in df311.columns:
        raise KeyError("build_integrated_dataset needs service_request_id in df311")
    required_matches = {"service_request_id", "business_id", "distance_m", "similarity"}
    missing = required_matches - set(matches.columns)
    if missing:
        raise KeyError(f"matches needs columns: {sorted(missing)}")
    if "business_id" not in business.columns:
        raise KeyError("build_integrated_dataset needs business_id in business")
    if business["business_id"].duplicated().any():
        raise ValueError("business must have one row per business_id")
    if matches["service_request_id"].duplicated().any():
        raise ValueError("matches must have at most one Strategy C match per complaint")

    match_fields = matches.copy().rename(columns={
        "business_id": "matched_business_id",
        "distance_m": "match_distance_m",
        "similarity": "match_similarity",
        "strategy": "match_strategy",
        "n_within_radius": "businesses_within_radius",
        "is_open": "matched_business_is_open",
    })
    business_fields = business.drop(columns="business_id").rename(
        columns={column: f"business_{column}" for column in business.columns
                 if column != "business_id"}
    )
    business_fields.insert(0, "matched_business_id", business["business_id"].to_numpy())
    enriched = df311.reset_index(drop=True).merge(
        match_fields, on="service_request_id", how="left", sort=False,
        validate="one_to_one",
    )
    enriched = enriched.merge(
        business_fields, on="matched_business_id", how="left", sort=False,
        validate="many_to_one",
    )
    return enriched


def _integrated_summary(integrated):
    matched = integrated["matched_business_id"].notna()
    return pd.DataFrame({
        "metric": ["complaints", "complaints_matched", "match_rate"],
        "value": [
            len(integrated),
            int(matched.sum()),
            float(matched.mean()) if len(integrated) else 0.0,
        ],
    })


def run():
    """Save MATCH_C, the comparison report and the full local integrated dataset."""
    with stage_timer("integrate_hybrid"):
        df311 = pd.read_pickle(config.CLEAN_311)
        business = pd.read_pickle(config.CLEAN_BUSINESS)
        keyword_map = pd.read_csv(config.KEYWORD_MAP)
        tree = integrate_geo.build_tree(business)
        similarity = integrate_features.complaint_category_similarity(
            df311, business, keyword_map,
        )
        matches = match_hybrid(
            df311, business, tree, similarity, keyword_map=keyword_map,
        )
        log_shape(matches, "matches_c_hybrid", "MATCH_C rows")
        config.MATCH_C.parent.mkdir(parents=True, exist_ok=True)
        matches.to_pickle(config.MATCH_C)

        match_a = pd.read_pickle(config.MATCH_A)
        match_b = pd.read_pickle(config.MATCH_B)
        comparison = compare_strategies(
            match_a, match_b, matches, df311, business, similarity,
            keyword_map=keyword_map, tree=tree,
        )
        config.STRATEGY_COMPARISON.parent.mkdir(parents=True, exist_ok=True)
        comparison.to_csv(config.STRATEGY_COMPARISON, index=False)
        print(comparison.to_string(index=False))

        integrated = build_integrated_dataset(df311, business, matches)
        config.INTEGRATED.parent.mkdir(parents=True, exist_ok=True)
        integrated.to_pickle(config.INTEGRATED)
        summary = _integrated_summary(integrated)
        config.INTEGRATED_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(config.INTEGRATED_SUMMARY, index=False)
        log_shape(integrated, "integrated_dataset", "Strategy C enrichment")
        print(f"Integrated dataset saved locally: {config.INTEGRATED}")


if __name__ == "__main__":
    run()
