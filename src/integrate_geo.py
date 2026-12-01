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
    tree._business_positions = coordinates.index.to_list()
    return tree


def _complaint_coordinates(df311):
    if not {"lat", "lon"} <= set(df311.columns):
        return None
    coordinates = df311[["lat", "lon"]].apply(pd.to_numeric, errors="coerce")
    valid = coordinates["lat"].between(-90, 90) & coordinates["lon"].between(-180, 180)
    valid &= coordinates.notna().all(axis=1)
    return coordinates, valid


def match_by_radius(df311, business, tree, radius_m):
    """Count within radius and the 5 nearest businesses."""
    if radius_m < 0:
        raise ValueError("radius_m must be non-negative")
    required = {"business_id", "lat", "lon"}
    missing = required - set(business.columns)
    if missing:
        raise KeyError(f"match_by_radius needs business columns: {sorted(missing)}")
    if "service_request_id" not in df311.columns:
        raise KeyError("match_by_radius needs service_request_id")

    coordinates = business[["lat", "lon"]].apply(pd.to_numeric, errors="coerce")
    valid_business = coordinates["lat"].between(-90, 90) & coordinates["lon"].between(-180, 180)
    valid_business &= coordinates.notna().all(axis=1)

    complaint_coordinates = _complaint_coordinates(df311)
    rows = []
    if complaint_coordinates is not None:
        complaint_points, valid_complaints = complaint_coordinates
        radius_radians = radius_m / EARTH_RADIUS_M
        for position in range(len(df311)):
            if not valid_complaints.iloc[position]:
                continue

            point = complaint_points.iloc[position].to_numpy(dtype=float)
            point_radians = (point * (np.pi / 180.0)).reshape(1, 2)
            within = tree.query_radius(point_radians, r=radius_radians, count_only=True)
            count = int(within[0])

            distances, indices = tree.query(point_radians, k=min(NEAREST_K, tree.data.shape[0]))
            business_positions = getattr(tree, "_business_positions", list(range(tree.data.shape[0])))
            for distance, tree_index in zip(distances[0], indices[0]):
                business_position = business_positions[int(tree_index)]
                rows.append({
                    "service_request_id": df311.iloc[position]["service_request_id"],
                    "business_id": business.iloc[business_position]["business_id"],
                    "distance_m": round(float(distance) * EARTH_RADIUS_M, 3),
                    "similarity": None,
                    "strategy": "A",
                    "n_within_radius": count,
                })

    return pd.DataFrame(rows, columns=[
        "service_request_id", "business_id", "distance_m", "similarity",
        "strategy", "n_within_radius",
    ])


def radius_table(df311, business, tree):
    """Complaints matched at 50, 100, 200 and 400 m."""
    complaint_coordinates = _complaint_coordinates(df311)
    if complaint_coordinates is None:
        raise KeyError("radius_table needs lat and lon")
    complaint_points, valid_complaints = complaint_coordinates
    valid_points = complaint_points.loc[valid_complaints]
    points = valid_points.to_numpy(dtype=float) * (3.141592653589793 / 180.0)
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
        log_shape(df311, "311_clean", "loaded for geo matching")
        log_shape(business, "yelp_business_clean", "loaded for geo matching")
        log_shape(matches, "matches_a_geo", "matches at 100 m with nearest 5")

        MATCH_A.parent.mkdir(parents=True, exist_ok=True)
        matches.to_pickle(MATCH_A)

        table = radius_table(df311, business, tree)
        print(table.to_string(index=False))


if __name__ == "__main__":
    run()
