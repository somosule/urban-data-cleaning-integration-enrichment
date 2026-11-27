"""Phase 2: clean the Yelp business data. Owner: Sarah (S7).

Public functions (see docs/data_contract.md):
    clean_business_fields(df)      trim text, zipcode 5-digit text, lat/lon numeric, rename to contract
    filter_city_boundary(df)       drop businesses outside the City Limits boundary
    deduplicate_businesses(df)     keep the open listing; write business_id_map.csv
    normalize_categories(df)       category_group by priority rule plus is_<group> flags
    handle_missing(df)             per-column strategy; writes missing_values_yelp.csv
    add_district(df)               spatial join to council districts
    run()                          run the stage and save CLEAN_BUSINESS
"""


def clean_business_fields(df):
    """Trim text, zipcode 5-digit text, lat/lon numeric, rename to contract."""
    # TODO (S7)
    raise NotImplementedError


def filter_city_boundary(df):
    """Drop businesses outside the City Limits boundary."""
    # TODO (S7)
    raise NotImplementedError


def deduplicate_businesses(df):
    """Keep the open listing; write business_id_map.csv."""
    # TODO (S7)
    raise NotImplementedError


def normalize_categories(df):
    """Category_group by priority rule plus is_<group> flags."""
    # TODO (S7)
    raise NotImplementedError


def handle_missing(df):
    """Per-column strategy; writes missing_values_yelp.csv."""
    # TODO (S7)
    raise NotImplementedError


def add_district(df):
    """Spatial join to council districts."""
    # TODO (S7)
    raise NotImplementedError


def run():
    """Run the stage and save CLEAN_BUSINESS."""
    # TODO (S7)
    raise NotImplementedError


if __name__ == "__main__":
    run()
