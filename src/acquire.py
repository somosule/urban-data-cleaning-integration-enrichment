"""Phase 1: load the raw data and document it. Owner: Sarah (S4).

Public functions (see docs/data_contract.md):
    load_311()                 read the 311 snapshot as text (dtype=str)
    check_311_columns(df)      compare with the brief's 18 columns (D02)
    load_yelp_business()       Philadelphia businesses: city, PA, ZIP 191xx (D01)
    load_yelp_reviews(ids)     stream the review file in chunks, keep Philadelphia (D14)
    write_checksums()          SHA-256 and row counts of the input files
    write_dataset_summary()    sizes, formats, rows, columns, sources, dates
    write_schema_tables()      per-file schemas and the 311 vs Yelp comparison
    run()                      run the stage
"""


def load_311():
    # TODO (S4)
    raise NotImplementedError


def check_311_columns(df):
    # TODO (S4): write results/tables/column_check_311.csv
    raise NotImplementedError


def load_yelp_business():
    # TODO (S4)
    raise NotImplementedError


def load_yelp_reviews(business_ids):
    # TODO (S4): streams YELP_REVIEW in YELP_CHUNKSIZE chunks
    raise NotImplementedError


def write_checksums():
    # TODO (S4): results/tables/data_checksums.csv
    raise NotImplementedError


def write_dataset_summary():
    # TODO (S4, by Tue 1 Dec): results/tables/dataset_summary.csv
    raise NotImplementedError


def write_schema_tables():
    # TODO (S4, by Tue 1 Dec): schema_<dataset>.csv and schema_comparison.csv
    raise NotImplementedError


def run():
    # TODO (S4)
    raise NotImplementedError


if __name__ == "__main__":
    run()
