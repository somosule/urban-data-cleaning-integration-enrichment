"""Phase 2: complaint summaries and review text features. Owner: Henrietta (H5).

Public functions (see docs/data_contract.md):
    summarize_complaints(df311)    key words, counts, top ZIPs, outcomes, median days per complaint type
    preprocess_text(text)          lower case, tokenize, remove stopwords, lemmatize
    prepare_reviews(reviews, id_map) apply id map, drop exact repeats, keep the D13 window
    category_keywords(reviews, business) top TF-IDF keywords per category group
    business_text_features(reviews) cleanliness_rate and parking_rate per business
    run()                          run the stage and save BUSINESS_TEXT
"""


def summarize_complaints(df311):
    """Key words, counts, top ZIPs, outcomes, median days per complaint type."""
    # TODO (H5)
    raise NotImplementedError


def preprocess_text(text):
    """Lower case, tokenize, remove stopwords, lemmatize."""
    # TODO (H5)
    raise NotImplementedError


def prepare_reviews(reviews, id_map):
    """Apply id map, drop exact repeats, keep the D13 window."""
    # TODO (H5)
    raise NotImplementedError


def category_keywords(reviews, business):
    """Top TF-IDF keywords per category group."""
    # TODO (H5)
    raise NotImplementedError


def business_text_features(reviews):
    """Cleanliness_rate and parking_rate per business."""
    # TODO (H5)
    raise NotImplementedError


def run():
    """Run the stage and save BUSINESS_TEXT."""
    # TODO (H5)
    raise NotImplementedError


if __name__ == "__main__":
    run()
