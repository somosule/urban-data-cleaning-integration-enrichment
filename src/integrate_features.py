"""Phase 3, Strategy B: feature-based matching. Owner: Patrick (P4).

Public functions (see docs/data_contract.md):
    build_texts(keyword_map, business, keywords) short texts for complaint types and category groups
    complaint_category_similarity(df311, business) complaint_type x category_group scores between 0 and 1
    match_by_features(df311, similarity, threshold) best category group above the threshold
    run()                          run the stage and save MATCH_B
"""


def build_texts(keyword_map, business, keywords):
    """Short texts for complaint types and category groups."""
    # TODO (P4)
    raise NotImplementedError


def complaint_category_similarity(df311, business):
    """Complaint_type x category_group scores between 0 and 1."""
    # TODO (P4)
    raise NotImplementedError


def match_by_features(df311, similarity, threshold):
    """Best category group above the threshold."""
    # TODO (P4)
    raise NotImplementedError


def run():
    """Run the stage and save MATCH_B."""
    # TODO (P4)
    raise NotImplementedError


if __name__ == "__main__":
    run()
