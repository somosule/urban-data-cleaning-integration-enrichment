"""Phase 2: clean the Yelp business data. Owner: Sarah (S7).

Input: ACQ_BUSINESS, the 14,565 businesses inside the City Limits (acquire.py, D01).
Output: CLEAN_BUSINESS (data/processed, not committed) and three tables in results/tables.

Public functions (see docs/data_contract.md):
    clean_business_fields(df)      trim text, numbers as numbers, rename to the contract
    add_zip_district(df)           ZIP, council district and neighbourhood from each point's location (D04, D16)
    deduplicate_businesses(df)     same business listed twice: keep the open listing (D07)
    normalize_categories(df)       one category_group by the priority rule, plus is_<group> flags (D08)
    category_cluster_check(df)     TF-IDF and k-means on the category labels vs our groups (D22)
    handle_missing(df)             per-column strategy: flag, never invent values (D17)
    run()                          run the stage and save CLEAN_BUSINESS

Outputs:
    data/processed/yelp_business_clean.pkl     CLEAN_BUSINESS (not committed: names and addresses)
    data/processed/business_id_map.csv         dropped duplicate -> kept business_id, for H5 (not committed)
    results/tables/category_cluster_check.csv  clusters x category groups, counts only
    results/tables/category_cluster_summary.csv  k, businesses, adjusted Rand index, top labels per cluster
    results/tables/missing_values_yelp.csv     missing values and the strategy per column
"""
import re

import geopandas as gpd
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score

from src import config
from src.utils import log_shape, stage_timer

ID_MAP = config.DATA_PROCESSED / "business_id_map.csv"
N_SEEDS = 10  # k-means starts for the clustering check (D22)

# Yelp labels that place a business in each group. A business takes the FIRST group, in
# config.CATEGORY_GROUPS order, that any of its labels belongs to (D08). Yelp's own parent
# labels (Restaurants, Shopping, Nightlife ...) are listed first, then common child labels
# for businesses that carry no parent label.
GROUP_LABELS = {
    "Nightlife & Bars": {
        "Nightlife", "Bars", "Pubs", "Lounges", "Cocktail Bars", "Sports Bars", "Wine Bars",
        "Dive Bars", "Beer Bar", "Dance Clubs", "Brewpubs", "Gay Bars", "Karaoke", "Hookah Bars",
        "Whiskey Bars", "Irish Pub", "Speakeasies", "Beer Gardens", "Breweries",
    },
    "Food & Restaurants": {
        "Restaurants", "Food", "Coffee & Tea", "Cafes", "Bakeries", "Desserts", "Food Trucks",
        "Caterers", "Specialty Food", "Grocery", "Delis", "Ice Cream & Frozen Yogurt",
        "Juice Bars & Smoothies", "Wine & Spirits", "Donuts", "Bagels", "Pizza", "Sandwiches",
        "Fast Food", "Food Delivery Services", "Street Vendors", "Farmers Market",
    },
    "Retail": {
        "Shopping", "Fashion", "Convenience Stores", "Drugstores", "Department Stores", "Jewelry",
        "Flowers & Gifts", "Home & Garden", "Books", "Music & Video", "Electronics",
        "Sporting Goods", "Shoe Stores", "Thrift Stores", "Furniture Stores", "Hardware Stores",
        "Mobile Phones", "Discount Store", "Women's Clothing", "Men's Clothing", "Vape Shops",
        "Tobacco Shops", "Arts & Crafts", "Toy Stores",
    },
    "Beauty & Personal Care": {
        "Beauty & Spas", "Hair Salons", "Nail Salons", "Barbers", "Hair Removal", "Waxing",
        "Skin Care", "Massage", "Tattoo", "Day Spas", "Eyelash Service", "Cosmetics & Beauty Supply",
        "Hair Stylists", "Piercing", "Tanning",
    },
    "Health & Medical": {
        "Health & Medical", "Doctors", "Dentists", "General Dentistry", "Pharmacy", "Hospitals",
        "Chiropractors", "Physical Therapy", "Optometrists", "Counseling & Mental Health",
        "Medical Centers", "Urgent Care", "Veterinarians",
    },
    "Automotive": {
        "Automotive", "Auto Repair", "Car Dealers", "Gas Stations", "Parking", "Car Wash", "Towing",
        "Tires", "Auto Parts & Supplies", "Body Shops", "Oil Change Stations", "Car Rental",
    },
    "Home & Local Services": {
        "Home Services", "Local Services", "Professional Services", "Real Estate", "Apartments",
        "Contractors", "Pets", "Pet Services", "Laundry Services", "Dry Cleaning & Laundry",
        "Financial Services", "Banks & Credit Unions", "Public Services & Government", "Education",
        "Movers", "Plumbing", "Electricians", "Self Storage", "Shipping Centers", "Printing Services",
    },
    "Leisure & Culture": {
        "Arts & Entertainment", "Active Life", "Hotels & Travel", "Event Planning & Services",
        "Fitness & Instruction", "Gyms", "Venues & Event Spaces", "Museums", "Parks", "Music Venues",
        "Performing Arts", "Local Flavor", "Religious Organizations", "Mass Media", "Hotels",
        "Yoga", "Art Galleries", "Cinema", "Tours",
    },
}
OTHER = "Other"

# Columns kept in CLEAN_BUSINESS. Nested fields (attributes, hours) are dropped: not used.
KEEP = ["business_id", "name", "address", "zipcode_typed", "lat", "lon", "stars", "review_count",
        "is_open", "categories"]


def clean_business_fields(df):
    """Trim text, make numbers numeric, keep the typed ZIP as 5-digit text, rename to the contract.

    The typed ZIP is kept only for reference as zipcode_typed; zipcode itself comes from the
    point's location in add_zip_district, the same rule as the 311 data.
    """
    out = df.rename(columns={"latitude": "lat", "longitude": "lon"}).copy()
    for col in ["business_id", "name", "address", "categories"]:
        out[col] = out[col].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
        out[col] = out[col].replace("", pd.NA)
    zip5 = out["postal_code"].astype("string").str.strip().str.extract(r"^(\d{5})", expand=False)
    out["zipcode_typed"] = zip5
    for col in ["lat", "lon", "stars"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out["review_count"] = pd.to_numeric(out["review_count"], errors="coerce").astype("Int64")
    out["is_open"] = pd.to_numeric(out["is_open"], errors="coerce").astype("Int64")
    out = out[KEEP]
    return log_shape(out, "yelp_business", "clean fields")


def add_zip_district(df, zip_path=None, district_path=None, neighborhood_path=None):
    """Give each business the ZIP, council district and neighbourhood its point falls in (point in polygon).

    Uses Henrietta's boundary files (D16) with columns renamed by config.BOUNDARY_COLUMN_RENAMES,
    the same rule clean_311 uses, so both datasets share the same 48 ZIP areas, 10 districts
    and 159 neighbourhoods (C1).
    Businesses whose point falls in no polygon keep a missing value (flagged, not guessed).
    """
    zip_path = zip_path or config.ZIP_BOUNDARIES
    district_path = district_path or config.COUNCIL_DISTRICTS
    neighborhood_path = neighborhood_path or config.NEIGHBORHOODS
    points = gpd.GeoDataFrame(df[["business_id"]].copy(),
                              geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs="EPSG:4326")
    out = df.copy()
    for path, col in [(zip_path, "zipcode"), (district_path, "district"),
                      (neighborhood_path, "neighborhood")]:
        shapes = gpd.read_file(path).rename(columns=config.BOUNDARY_COLUMN_RENAMES).to_crs("EPSG:4326")
        joined = gpd.sjoin(points, shapes[[col, "geometry"]], how="left", predicate="within")
        joined = joined[~joined.index.duplicated(keep="first")]  # a point on a shared border: keep one
        out[col] = joined[col].astype("string").str.strip().values
    differs = (out["zipcode_typed"].notna() & out["zipcode"].notna()
               & (out["zipcode_typed"] != out["zipcode"])).sum()
    print(f"ZIP by location: {out['zipcode'].notna().sum():,} matched; "
          f"{int(differs):,} differ from the typed ZIP; district: {out['district'].notna().sum():,} matched; "
          f"neighbourhood: {out['neighborhood'].notna().sum():,} matched")
    return log_shape(out, "yelp_business", "ZIP, district and neighbourhood by location")


def deduplicate_businesses(df, map_path=None):
    """Remove duplicate listings of the same business (D07).

    Duplicate: same name and same address after normalising (lower case, punctuation and extra
    spaces removed). Keep the open listing; if both have the same status, keep the one with more
    reviews; if still tied, the first business_id alphabetically. The map from each dropped
    business_id to the kept one is saved so text_features (H5) can move its reviews across.
    Businesses with no address (mobile services, food trucks) are kept and not deduplicated,
    because the rule needs an address: the same choice as for the 311 data.
    """
    map_path = map_path or ID_MAP
    out = df.copy()
    has_address = out["address"].notna()
    out["_key"] = _normalise(out["name"]) + "|" + _normalise(out["address"])
    out.loc[~has_address, "_key"] = "no address|" + out.loc[~has_address, "business_id"]
    out = out.sort_values(["_key", "is_open", "review_count", "business_id"],
                          ascending=[True, False, False, True])
    keep = ~out.duplicated("_key", keep="first")
    kept_id = out.groupby("_key")["business_id"].transform("first")
    id_map = pd.DataFrame({"dropped_business_id": out.loc[~keep, "business_id"],
                           "kept_business_id": kept_id[~keep]})
    map_path.parent.mkdir(parents=True, exist_ok=True)
    id_map.to_csv(map_path, index=False)
    out = out[keep].drop(columns="_key").sort_index().reset_index(drop=True)
    print(f"Duplicate listings removed: {len(id_map):,} "
          f"({int((~has_address).sum()):,} businesses with no address not checked)")
    return log_shape(out, "yelp_business", "deduplicate (D07)")


def normalize_categories(df):
    """Give each business one category_group by the priority rule, plus is_<group> flags (D08).

    The flags record every group a business belongs to (a restaurant-bar is both), while
    category_group is the single group used to compare businesses, taken in the order of
    config.CATEGORY_GROUPS. Businesses with no matching label, or no labels, are Other.
    """
    out = df.copy()
    # plain Python lists, so newer pandas cannot turn the label sets back into text
    labels = [_split_labels(t) for t in out["categories"].fillna("")]
    groups = [g for g in config.CATEGORY_GROUPS if g != OTHER]
    for g in groups:
        out[_flag(g)] = [bool(ls & GROUP_LABELS[g]) for ls in labels]
    out["category_group"] = OTHER
    for g in reversed(groups):  # reversed, so the highest-priority group is written last
        out.loc[out[_flag(g)], "category_group"] = g
    out[_flag(OTHER)] = out["category_group"] == OTHER
    print("Category groups:", out["category_group"].value_counts().to_dict())
    return log_shape(out, "yelp_business", "category groups (D08)")


def category_cluster_check(df, out_path=None, summary_path=None):
    """Check our category groups against k-means clusters of the raw labels (D22).

    Each business becomes one short text of its Yelp labels; each label is one token, so
    "Coffee & Tea" stays together. TF-IDF, then k-means with k = number of category groups.
    The crosstab and the adjusted Rand index (1 = identical groupings, 0 = chance) show how
    closely the rule-based groups match the structure in the labels. Counts only are saved.
    k is the number of groups that have businesses with labels: Other holds only businesses
    with no labels, which cannot be clustered, so it is left out (k = 8 on the 2022 snapshot).
    Runs 10 seeds and reports the tightest solution plus the range, because k-means on sparse
    label data is sensitive to its starting point.
    """
    out_path = out_path or config.CATEGORY_CLUSTER_CHECK
    summary_path = summary_path or (config.TABLES / "category_cluster_summary.csv")
    data = df[df["categories"].notna()].copy()
    groups = [g for g in config.CATEGORY_GROUPS if g in set(data["category_group"])]
    k = len(groups)
    tfidf = TfidfVectorizer(tokenizer=lambda s: [x for x in s.split("|") if x],
                            token_pattern=None, lowercase=False)
    X = tfidf.fit_transform(["|".join(sorted(_split_labels(s))) for s in data["categories"]])
    # k-means depends on its random start, and on these labels the agreement score moves a lot
    # between starts (about 0.25 to 0.46). So we run 10 seeds, keep the solution with the lowest
    # inertia (the tightest clusters) for the table, and report the score's range across seeds.
    runs = []
    for seed in range(config.RANDOM_SEED, config.RANDOM_SEED + N_SEEDS):
        model = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(X)
        runs.append((model.inertia_, adjusted_rand_score(data["category_group"], model.labels_), model))
    aris = pd.Series([r[1] for r in runs])
    _, ari, km = min(runs, key=lambda r: r[0])
    data["cluster"] = km.labels_ + 1
    terms = tfidf.get_feature_names_out()
    top = {c + 1: ", ".join(terms[i] for i in km.cluster_centers_[c].argsort()[::-1][:5]) for c in range(k)}
    table = pd.crosstab(data["category_group"], data["cluster"])
    table.columns = [f"cluster {c}" for c in table.columns]
    table = table.reindex(groups, fill_value=0)
    for path in (out_path, summary_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    table.reset_index().rename(columns={"category_group": "category_group"}).to_csv(out_path, index=False)
    summary = pd.DataFrame({"cluster": list(top), "top_labels": list(top.values()),
                            "businesses": [int((data["cluster"] == c).sum()) for c in top]})
    summary["k"] = k
    summary["adjusted_rand_index"] = round(ari, 3)
    summary["ari_min_across_seeds"] = round(aris.min(), 3)
    summary["ari_median_across_seeds"] = round(aris.median(), 3)
    summary["ari_max_across_seeds"] = round(aris.max(), 3)
    summary.to_csv(summary_path, index=False)
    print(f"Clustering check: k = {k}, adjusted Rand index = {ari:.3f} for the tightest solution "
          f"(range {aris.min():.3f} to {aris.max():.3f} across {N_SEEDS} seeds)")
    return ari


def handle_missing(df, out_path=None):
    """Record missing values per column and apply the strategy: flag, never invent (D17).

    No business is dropped for missing values. Strategies are written next to each column.
    """
    out_path = out_path or (config.TABLES / "missing_values_yelp.csv")
    out = df.copy()
    out["has_categories"] = out["categories"].notna()
    strategy = {
        "categories": "keep; category_group is Other and has_categories is False",
        "zipcode": "keep missing (point in no ZIP polygon); excluded from ZIP rates",
        "district": "keep missing (point in no district polygon); excluded from district rates",
        "neighborhood": "keep missing (point in no neighbourhood polygon); excluded from neighbourhood counts",
        "zipcode_typed": "reference only; zipcode comes from location",
    }
    cols = [c for c in out.columns if not c.startswith("is_") and c != "has_categories"]
    table = pd.DataFrame({
        "column": cols,
        "missing": [int(out[c].isna().sum()) for c in cols],
        "missing_pct": [round(100 * out[c].isna().mean(), 2) for c in cols],
        "strategy": [strategy.get(c, "none needed" if out[c].isna().sum() == 0 else "keep missing")
                     for c in cols],
    })
    out_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_path, index=False)
    return log_shape(out, "yelp_business", "missing values (D17)")


def run():
    """Run the Yelp cleaning stage and save CLEAN_BUSINESS."""
    with stage_timer("clean_yelp"):
        business = pd.read_pickle(config.ACQ_BUSINESS)
        log_shape(business, "yelp_business", "acquired (inside City Limits)")
        business = clean_business_fields(business)
        business = add_zip_district(business)
        business = deduplicate_businesses(business)
        business = normalize_categories(business)
        business = handle_missing(business)
        business.to_pickle(config.CLEAN_BUSINESS)
    with stage_timer("clean_yelp_cluster_check"):
        category_cluster_check(business)
    print(f"clean_yelp done: {len(business):,} businesses saved to {config.CLEAN_BUSINESS.name}")


# ---------------------------------------------------------------- helpers

def _split_labels(text):
    """'Pizza, Restaurants' -> {'Pizza', 'Restaurants'}"""
    return {x.strip() for x in str(text).split(",") if x.strip()}


def _flag(group):
    """'Food & Restaurants' -> 'is_food_restaurants'"""
    return "is_" + re.sub(r"[^a-z0-9]+", "_", group.lower()).strip("_")


def _normalise(series):
    s = series.fillna("").astype("string").str.lower()
    s = s.str.replace(r"[^a-z0-9 ]", "", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()
    return s


if __name__ == "__main__":
    run()
