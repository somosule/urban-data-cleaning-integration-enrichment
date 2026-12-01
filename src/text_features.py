"""Phase 2: complaint summaries and review text features. Owner: Henrietta (H5).

Public functions (see docs/data_contract.md):
    summarize_complaints(df311)    key words, counts, top ZIPs, outcomes, median days per complaint type
    preprocess_text(text)          lower case, tokenize, remove stopwords, lemmatize
    prepare_reviews(reviews, id_map) apply id map, drop exact repeats, keep the D13 window
    category_keywords(reviews, business) top TF-IDF keywords per category group
    business_text_features(reviews) n_reviews and cleanliness_rate per business (D09)
    run()                          run the stage and save BUSINESS_TEXT

Outputs:
    data/processed/yelp_business_text.pkl     BUSINESS_TEXT (not committed)
    results/tables/category_keywords.csv      top keywords per category group (words only)
    results/tables/complaint_summaries.csv    one row per complaint type (counts only)
"""
import re
from functools import lru_cache

import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

from src import config
from src.utils import log_shape, stage_timer

ID_MAP = config.DATA_PROCESSED / "business_id_map.csv"   # written by clean_yelp (S7)
TOP_KEYWORDS = 10             # keywords kept per category group
TFIDF_MIN_DF = config.REVIEW_TFIDF_MIN_DF   # set in config.py (C2)
TFIDF_MAX_FEATURES = config.REVIEW_TFIDF_MAX_FEATURES
SHORT_REVIEW_WORDS = 5        # reviews under 5 words are kept but counted
TOP_ZIPS = 3                  # ZIP codes listed per complaint type
NO_NOTE = "No note"           # status_notes value for blanks (D06)
MIN_LABEL_SHARE = 0.10        # a label term must cover 10% of a type's complaints

_TOKEN = re.compile(r"[a-z]+")


# ---------------------------------------------------------------- complaints

def summarize_complaints(df311):
    """Summarize each complaint type with heuristics (brief, Phase 2: text processing).

    The 311 file has no free-text description (subject is empty), so the summary is built from
    the labels and outcomes: key words and two-word phrases from the complaint_type and
    service_name labels (stopwords removed), the number of complaints, the top ZIP codes, the
    most common status note and the median days to close (closed complaints only).
    Service Not Needed rows are left out (D05). Counts only: no addresses.
    """
    required = {"complaint_type", "service_name", "zipcode", "status_notes", "days_to_close"}
    missing = required - set(df311.columns)
    if missing:
        raise KeyError(f"summarize_complaints needs these CLEAN_311 columns: {sorted(missing)}")

    data = df311
    if "is_service_not_needed" in data.columns:
        data = data[~data["is_service_not_needed"].fillna(False).astype(bool)]
    data = data[data["complaint_type"].notna()]
    total = len(data)

    rows = []
    for complaint_type, group in data.groupby("complaint_type", sort=False):
        names = group["service_name"].dropna().astype(str).value_counts()
        labels = [str(complaint_type)] + names.index.tolist()
        weights = [len(group)] + names.tolist()
        notes = group["status_notes"].astype("string")
        noted = notes[notes.notna() & (notes != NO_NOTE)]
        zips = group["zipcode"].dropna().astype(str).value_counts().head(TOP_ZIPS)
        closed_days = pd.to_numeric(group["days_to_close"], errors="coerce").dropna()
        rows.append({
            "complaint_type": complaint_type,
            "complaints": len(group),
            "pct_of_complaints": round(100 * len(group) / total, 2) if total else 0.0,
            "key_terms": "; ".join(_label_terms(labels, weights, len(group))),
            "top_zipcodes": "; ".join(f"{z} ({n:,})" for z, n in zips.items()),
            "top_status_note": noted.value_counts().index[0] if len(noted) else NO_NOTE,
            "pct_with_note": round(100 * len(noted) / len(group), 1),
            "median_days_to_close": round(float(closed_days.median()), 1) if len(closed_days) else None,
            "closed": len(closed_days),
        })
    summary = pd.DataFrame(rows).sort_values("complaints", ascending=False).reset_index(drop=True)
    return summary


def _label_terms(labels, weights, total):
    """Words and two-word phrases in the labels, weighted by how many complaints use each label.

    A term is kept if the labels containing it cover at least MIN_LABEL_SHARE of the complaints,
    so a service name used by a handful of rows does not add unrelated terms.
    """
    vectorizer = CountVectorizer(ngram_range=(1, 2), stop_words=sorted(_stopwords()), binary=True,
                                 token_pattern=r"[A-Za-z]{2,}", lowercase=True)
    try:
        present = vectorizer.fit_transform(labels)
    except ValueError:   # every word was a stopword
        return []
    weight = present.T.dot(pd.Series(weights, dtype="float64").to_numpy())
    terms = vectorizer.get_feature_names_out()
    keep = [i for i in range(len(terms)) if weight[i] >= MIN_LABEL_SHARE * total]
    keep.sort(key=lambda i: (-weight[i], -len(terms[i].split()), terms[i]))
    return [terms[i] for i in keep[:8]]


# ---------------------------------------------------------------- reviews

def preprocess_text(text):
    """Lower case, regex tokenizer, NLTK stopwords removed, WordNet lemmatizer (nouns).

    Returns a list of tokens: 'The rats were everywhere' -> ['rat', 'everywhere'].
    One-letter words are dropped before and after lemmatizing ("us" becomes "u").
    """
    if text is None or (not isinstance(text, str) and pd.isna(text)):
        return []
    stops = _stopwords()
    lemmas = (_lemma(t) for t in _TOKEN.findall(str(text).lower()) if len(t) > 1 and t not in stops)
    return [lemma for lemma in lemmas if len(lemma) > 1]   # WordNet turns "us" into "u"


def prepare_reviews(reviews, id_map):
    """Apply the duplicate-listing map, drop exact repeats and keep the D13 window.

    1. Reviews of the 22 duplicate listings removed in clean_yelp (D07) move to the kept listing.
    2. Exact repeats (same business and same text) are dropped.
    3. Only reviews from config.REVIEW_START_YEAR onwards are kept (D13).
    Very short reviews (under 5 words) are kept and counted. Row counts go to row_counts.csv.
    """
    out = reviews.copy()
    log_shape(out, "yelp_reviews", "acquired")

    mapping = dict(zip(id_map["dropped_business_id"].astype(str), id_map["kept_business_id"].astype(str)))
    out["business_id"] = out["business_id"].astype(str)
    moved = out["business_id"].isin(mapping.keys())
    out.loc[moved, "business_id"] = out.loc[moved, "business_id"].map(mapping)
    print(f"Reviews moved to the kept listing (D07): {int(moved.sum()):,}")
    log_shape(out, "yelp_reviews", "business id map applied (D07)")

    before = len(out)
    out = out.drop_duplicates(["business_id", "text"]).copy()
    print(f"Exact repeat reviews dropped: {before - len(out):,}")
    log_shape(out, "yelp_reviews", "exact repeats dropped")

    dates = pd.to_datetime(out["date"], errors="coerce")
    out = out[dates.dt.year >= config.REVIEW_START_YEAR].copy()
    print(f"Reviews from {config.REVIEW_START_YEAR} onwards (D13): {len(out):,}")
    log_shape(out, "yelp_reviews", f"from {config.REVIEW_START_YEAR} (D13)")

    short = out["text"].fillna("").str.count(r"\S+") < SHORT_REVIEW_WORDS
    print(f"Very short reviews (under {SHORT_REVIEW_WORDS} words), kept: {int(short.sum()):,}")
    return out.reset_index(drop=True)


def category_keywords(reviews, business, top_n=TOP_KEYWORDS, min_df=TFIDF_MIN_DF,
                      max_features=TFIDF_MAX_FEATURES):
    """Top TF-IDF keywords per category group.

    TF-IDF is fitted on the preprocessed reviews (one document per review). For each category
    group, a word's score is its mean TF-IDF in that group's reviews minus its mean in all other
    groups' reviews, so the list shows words typical of the group rather than words common to
    every review (good, place, great). Words only: no review text is saved.
    """
    data = reviews.merge(business[["business_id", "category_group"]], on="business_id", how="inner")
    docs = _clean_texts(data)
    vectorizer = TfidfVectorizer(token_pattern=r"\S+", lowercase=False, min_df=min_df,
                                 max_features=max_features)
    X = vectorizer.fit_transform(docs)
    terms = vectorizer.get_feature_names_out()
    groups = data["category_group"].to_numpy()

    rows = []
    # Other holds businesses with no category labels, so it has no meaningful keywords
    for group in [g for g in config.CATEGORY_GROUPS if g in set(groups) and g != "Other"]:
        inside = groups == group
        mean_in = X[inside].mean(axis=0).A1
        mean_out = X[~inside].mean(axis=0).A1 if (~inside).any() else 0 * mean_in
        score = mean_in - mean_out
        for rank, i in enumerate(score.argsort()[::-1][:top_n], start=1):
            rows.append({"category_group": group, "rank": rank, "keyword": terms[i],
                         "mean_tfidf": round(float(mean_in[i]), 4),
                         "score": round(float(score[i]), 4), "reviews": int(inside.sum())})
    return pd.DataFrame(rows)


def business_text_features(reviews):
    """n_reviews and cleanliness_rate per business (D09).

    A review mentions cleanliness if any of its lemmatized words is on config.CLEANLINESS_WORDS,
    whether praise or complaint (no negation rule). The lemmatizer handles nouns only, so the
    list spells out other forms (cleaning, cleaned, dirtier, smelled ...). cleanliness_rate = mentions / n_reviews.
    Only businesses with at least config.MIN_REVIEWS_FOR_FEATURES reviews in the window are kept.
    """
    words = set(config.CLEANLINESS_WORDS)
    tokens = _clean_texts(reviews).str.split()
    mentions = tokens.map(lambda ts: not words.isdisjoint(ts))
    per_business = (
        pd.DataFrame({"business_id": reviews["business_id"].to_numpy(), "mention": mentions.to_numpy()})
        .groupby("business_id")["mention"].agg(n_reviews="size", mentions="sum")
        .reset_index()
    )
    per_business = per_business[per_business["n_reviews"] >= config.MIN_REVIEWS_FOR_FEATURES]
    per_business["cleanliness_rate"] = per_business["mentions"] / per_business["n_reviews"]
    out = per_business[["business_id", "n_reviews", "cleanliness_rate"]].reset_index(drop=True)
    out["n_reviews"] = out["n_reviews"].astype("int64")
    return out


# ---------------------------------------------------------------- run

def run():
    """Run the stage: review features, category keywords and complaint summaries."""
    for path, made_by in [(config.ACQ_REVIEWS, "python -m src.acquire"),
                          (ID_MAP, "python -m src.clean_yelp"),
                          (config.CLEAN_BUSINESS, "python -m src.clean_yelp"),
                          (config.CLEAN_311, "python -m src.clean_311")]:
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run {made_by} first")
    _stopwords()   # fail early if the NLTK data is missing

    with stage_timer("text_features"):
        reviews = pd.read_parquet(config.ACQ_REVIEWS, columns=["business_id", "stars", "date", "text"])
        reviews = prepare_reviews(reviews, pd.read_csv(ID_MAP, dtype=str))
        reviews["clean_text"] = reviews["text"].map(lambda t: " ".join(preprocess_text(t)))
        log_shape(reviews, "yelp_reviews", "preprocessed")

        features = business_text_features(reviews)
        features.to_pickle(config.BUSINESS_TEXT)
        log_shape(features, "business_text", "businesses with enough reviews (D09)")
        print(f"BUSINESS_TEXT: {len(features):,} businesses with {config.MIN_REVIEWS_FOR_FEATURES}+ "
              f"reviews from {config.REVIEW_START_YEAR}; median cleanliness_rate "
              f"{features['cleanliness_rate'].median():.3f}; "
              f"{int((features['cleanliness_rate'] == 0).sum()):,} with a rate of 0")

        business = pd.read_pickle(config.CLEAN_BUSINESS)
        keywords = category_keywords(reviews, business)
        keywords.to_csv(config.CATEGORY_KEYWORDS, index=False)

        df311 = pd.read_pickle(config.CLEAN_311)
        summaries = summarize_complaints(df311)
        summaries.to_csv(config.COMPLAINT_SUMMARIES, index=False)
        print(f"Complaint summaries: {len(summaries):,} complaint types; "
              f"category keywords: {keywords['category_group'].nunique()} groups")


# ---------------------------------------------------------------- helpers

def _clean_texts(reviews):
    """The preprocessed text of each review, computed if run() has not done it already."""
    if "clean_text" in reviews.columns:
        return reviews["clean_text"].fillna("").astype(str)
    return reviews["text"].map(lambda t: " ".join(preprocess_text(t)))


@lru_cache(maxsize=1)
def _stopwords():
    try:
        from nltk.corpus import stopwords
        return frozenset(stopwords.words("english"))
    except LookupError as error:
        raise RuntimeError("NLTK data missing: run  python -m nltk.downloader stopwords wordnet") from error


@lru_cache(maxsize=1)
def _lemmatizer():
    from nltk.stem import WordNetLemmatizer
    lemmatizer = WordNetLemmatizer()
    try:
        lemmatizer.lemmatize("rats")
    except LookupError as error:
        raise RuntimeError("NLTK data missing: run  python -m nltk.downloader stopwords wordnet") from error
    return lemmatizer


@lru_cache(maxsize=None)
def _lemma(token):
    """Cached, because the same words repeat across hundreds of thousands of reviews."""
    return _lemmatizer().lemmatize(token)


if __name__ == "__main__":
    run()
