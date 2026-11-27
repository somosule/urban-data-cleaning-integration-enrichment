"""Phase 3, Strategy A: geospatial matching. Owner: Patrick (P3).

Public functions (see docs/data_contract.md):
    build_tree(business)           BallTree with the haversine metric on lat/lon in radians
    match_by_radius(df311, business, tree, radius_m) count within radius and the 5 nearest businesses
    radius_table(df311, business, tree) complaints matched at 50, 100, 200 and 400 m
    run()                          run the stage and save MATCH_A
"""


def build_tree(business):
    """BallTree with the haversine metric on lat/lon in radians."""
    # TODO (P3)
    raise NotImplementedError


def match_by_radius(df311, business, tree, radius_m):
    """Count within radius and the 5 nearest businesses."""
    # TODO (P3)
    raise NotImplementedError


def radius_table(df311, business, tree):
    """Complaints matched at 50, 100, 200 and 400 m."""
    # TODO (P3)
    raise NotImplementedError


def run():
    """Run the stage and save MATCH_A."""
    # TODO (P3)
    raise NotImplementedError


if __name__ == "__main__":
    run()
