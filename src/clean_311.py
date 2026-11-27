"""Phase 2: clean the 311 data. Owner: Patrick (P2).

Public functions (see docs/data_contract.md):
    drop_unused_columns(df)        drop the 8 unused columns (20 to 12)
    drop_information_requests(df)  drop Information Requests (518,841 to 233,365 rows)
    standardize_columns(df)        snake_case column names
    normalize_complaint_types(df)  complaint_type from service_type; flag Service Not Needed
    clean_coordinates(df)          invalid, zero, swapped and outside-city points become missing
    clean_addresses(df)            the '-' placeholder becomes missing
    clean_zip_codes(df)            5-digit text; non-191 codes become missing
    add_district(df)               spatial join to council districts
    deduplicate(df)                same complaint_type, address and Eastern-time day; keep earliest
    flag_close_outliers(df)        auto_closed and close_outlier flags (IQR rule)
    handle_missing(df)             per-column strategy; writes missing_values_311.csv
    add_date_columns(df)           Eastern time, days_to_close, month, weekday, hour
    run()                          run the stage and save CLEAN_311
"""


def drop_unused_columns(df):
    """Drop the 8 unused columns (20 to 12)."""
    # TODO (P2)
    raise NotImplementedError


def drop_information_requests(df):
    """Drop Information Requests (518,841 to 233,365 rows)."""
    # TODO (P2)
    raise NotImplementedError


def standardize_columns(df):
    """Snake_case column names."""
    # TODO (P2)
    raise NotImplementedError


def normalize_complaint_types(df):
    """Complaint_type from service_type; flag Service Not Needed."""
    # TODO (P2)
    raise NotImplementedError


def clean_coordinates(df):
    """Invalid, zero, swapped and outside-city points become missing."""
    # TODO (P2)
    raise NotImplementedError


def clean_addresses(df):
    """The '-' placeholder becomes missing."""
    # TODO (P2)
    raise NotImplementedError


def clean_zip_codes(df):
    """5-digit text; non-191 codes become missing."""
    # TODO (P2)
    raise NotImplementedError


def add_district(df):
    """Spatial join to council districts."""
    # TODO (P2)
    raise NotImplementedError


def deduplicate(df):
    """Same complaint_type, address and Eastern-time day; keep earliest."""
    # TODO (P2)
    raise NotImplementedError


def flag_close_outliers(df):
    """Auto_closed and close_outlier flags (IQR rule)."""
    # TODO (P2)
    raise NotImplementedError


def handle_missing(df):
    """Per-column strategy; writes missing_values_311.csv."""
    # TODO (P2)
    raise NotImplementedError


def add_date_columns(df):
    """Eastern time, days_to_close, month, weekday, hour."""
    # TODO (P2)
    raise NotImplementedError


def run():
    """Run the stage and save CLEAN_311."""
    # TODO (P2)
    raise NotImplementedError


if __name__ == "__main__":
    run()
