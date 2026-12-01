"""Phase 3, Strategy A: geospatial matching. Owner: Patrick (P3).

Public functions (see docs/data_contract.md):
    build_tree(business)           BallTree with the haversine metric on lat/lon in radians
    match_by_radius(df311, business, tree, radius_m) count within radius and the 5 nearest businesses
    radius_table(df311, business, tree) complaints matched at 50, 100, 200 and 400 m
    run()                          run the stage and save MATCH_A
"""

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from .config import (
    CLEAN_311,
    CLEAN_BUSINESS,
    MATCH_A,
    MATCH_RADIUS_M,
    NEAREST_K,
    RADII_TO_COMPARE_M,
    STRATEGY_A_RADIUS,
)
from .utils import log_shape, stage_timer

EARTH_RADIUS_M = 6_371_000.0


def build_tree(business):
    """BallTree with the haversine metric on lat/lon in radians."""
    required = {"lat", "lon"}
    missing = required - set(business.columns)
    if missing:
        raise KeyError(f"build_tree needs business columns: {sorted(missing)}")

    coordinates = business[["lat", "lon"]].apply(pd.to_numeric, errors="coerce")
    valid = coordinates["lat"].between(-90, 90) & coordinates["lon"].between(-180, 180)
    valid &= coordinates.notna().all(axis=1)
    coordinates = coordinates.loc[valid]
    if coordinates.empty:
        raise ValueError("build_tree needs at least one business with valid coordinates")

    radians = coordinates.to_numpy(dtype=float) * (np.pi / 180.0)
    tree = BallTree(radians, metric="haversine")
    tree._business_rows = np.flatnonzero(valid.to_numpy())
    return tree


def _complaint_coordinates(df311):
    if not {"lat", "lon"} <= set(df311.columns):
        return None
    coordinates = df311[["lat", "lon"]].apply(pd.to_numeric, errors="coerce")
    valid = coordinates["lat"].between(-90, 90) & coordinates["lon"].between(-180, 180)
    valid &= coordinates.notna().all(axis=1)
    return coordinates, valid


def match_by_radius(df311, business, tree, radius_m):
    """Count within radius and return the NEAREST_K businesses, ranked nearest first."""
    if radius_m < 0:
        raise ValueError("radius_m must be non-negative")
    required = {"business_id", "is_open", "lat", "lon"}
    missing = required - set(business.columns)
    if missing:
        raise KeyError(f"match_by_radius needs business columns: {sorted(missing)}")
    if "service_request_id" not in df311.columns:
        raise KeyError("match_by_radius needs service_request_id")

    complaint_coordinates = _complaint_coordinates(df311)
    if complaint_coordinates is None:
        raise KeyError("match_by_radius needs lat and lon")
    complaint_points, valid_complaints = complaint_coordinates
    located = valid_complaints.to_numpy()
    points = np.radians(complaint_points.to_numpy(dtype=float)[located])
    k = min(NEAREST_K, tree.data.shape[0])
    columns = [
        "service_request_id", "business_id", "distance_m", "rank", "similarity",
        "strategy", "n_within_radius", "is_open",
    ]
    if not len(points):
        return pd.DataFrame(columns=columns)

    counts = tree.query_radius(points, r=radius_m / EARTH_RADIUS_M, count_only=True)
    distances, indices = tree.query(points, k=k)
    business_rows = tree._business_rows[indices.ravel()]

    return pd.DataFrame({
        "service_request_id": np.repeat(df311["service_request_id"].to_numpy()[located], k),
        "business_id": business["business_id"].to_numpy()[business_rows],
        "distance_m": (distances.ravel() * EARTH_RADIUS_M).round(1),
        "rank": np.tile(np.arange(1, k + 1), len(points)),
        "similarity": np.nan,
        "strategy": "A",
        "n_within_radius": np.repeat(counts, k),
        "is_open": business["is_open"].to_numpy()[business_rows],
    })


def radius_table(df311, business, tree):
    """Complaints matched at 50, 100, 200 and 400 m."""
    complaint_coordinates = _complaint_coordinates(df311)
    if complaint_coordinates is None:
        raise KeyError("radius_table needs lat and lon")
    complaint_points, valid_complaints = complaint_coordinates
    valid_points = complaint_points.loc[valid_complaints]
    points = np.radians(valid_points.to_numpy(dtype=float))
    total = int(valid_complaints.sum())

    rows = []
    for radius_m in RADII_TO_COMPARE_M:
        matched = 0
        if len(points):
            counts = tree.query_radius(points, r=radius_m / EARTH_RADIUS_M, count_only=True)
            matched = int((counts > 0).sum())
        rows.append({
            "radius_m": radius_m,
            "complaints_matched": matched,
            "pct_complaints": round(100 * matched / total, 2) if total else 0.0,
        })
    return pd.DataFrame(rows)


def run():
    """Run the stage and save MATCH_A."""
    with stage_timer("integrate_geo"):
        df311 = pd.read_pickle(CLEAN_311)
        business = pd.read_pickle(CLEAN_BUSINESS)
        tree = build_tree(business)

        matches = match_by_radius(df311, business, tree, MATCH_RADIUS_M)

        complaint_coordinates = _complaint_coordinates(df311)
        if complaint_coordinates is None:
            raise KeyError("run needs 311 lat and lon")
        _, valid_complaints = complaint_coordinates
        located_complaints = df311.iloc[np.flatnonzero(valid_complaints.to_numpy())]
        matched_ids = matches.loc[
            matches["n_within_radius"] > 0, "service_request_id"
        ].drop_duplicates()
        matched_complaints = located_complaints[
            located_complaints["service_request_id"].isin(matched_ids)
        ]
        log_shape(located_complaints, "311_clean", "located complaints")
        log_shape(
            matched_complaints,
            "311_clean",
            f"complaints with business within {MATCH_RADIUS_M} m",
        )
        log_shape(matches, "matches_a_geo", "MATCH_A rows")

        MATCH_A.parent.mkdir(parents=True, exist_ok=True)
        matches.to_pickle(MATCH_A)

        table = radius_table(df311, business, tree)
        STRATEGY_A_RADIUS.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(STRATEGY_A_RADIUS, index=False)
        print(table.to_string(index=False))


if __name__ == "__main__":
    run()
