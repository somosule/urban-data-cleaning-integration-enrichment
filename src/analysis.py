"""Phase 4: analysis and findings. Owner: Henrietta (H6).

Public functions (see docs/data_contract.md):
    filter_year(df311, year)         complaints in one calendar year, Eastern time (default STUDY_YEAR)
    analysis_complaints(df311, year) complaints used in every research question (filter_year, no Service Not Needed)
    load_areas()                     ZIP and council district polygons with their area in km2
    area_summary(df311, business, areas) complaints and businesses per area (AREA_SUMMARY_*)
    complaint_hotspots(df311, areas) RQ1: complaints per km2, concentration, monthly counts, maps
    hexbin_map(df311, city)          RQ1: hexbin heat map of located complaints
    zip_clusters(df311, areas)       RQ1 / D22b: ZIPs grouped by complaint mix (k-means, silhouette)
    density_vs_complaints(df311, business, areas) RQ2: Spearman, log-log OLS, interaction, bootstrap
    nearest_business(df311, matches, business, radius_m) RQ3: each complaint's nearest business (Strategy A)
    category_patterns(df311, matches, business) RQ3: complaint mix by nearest category; chi-square
    cleanliness_vs_sanitation(df311, business, business_text, radius_m) RQ4: Spearman around restaurants
    strategy_c_patterns(nearest)     RQ3, Strategy C version: descriptive table, no test (D20)
    load_neighbourhoods()            neighbourhood polygons with area_km2 (S23)
    neighbourhood_hotspots(df311, business, areas) RQ1 by neighbourhood, descriptive (S23)
    write_findings(findings)         findings.csv with descriptive or statistical labels
    strategy_comparison_chart(comparison) A/B/C match rates on located complaints (H7)
    run()                            run every analysis, main and checks (SENSITIVITY_RADIUS_M, open-only)

Every setting comes from config.py (C2). Results are made locally and not committed (D15).
Figures follow the figure standard: takeaway title, labelled axes with units, legend or colour bar,
colour-blind safe palettes, source line.
"""
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402
from scipy import stats  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.metrics import silhouette_score  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from src import config  # noqa: E402
from src.integrate_geo import EARTH_RADIUS_M, build_tree  # noqa: E402  (same haversine rule as Strategy A)
from src.utils import log_shape, stage_timer  # noqa: E402

OKABE_ITO = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7", "#000000"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]
OTHER_TYPES = "Other types"


# ---------------------------------------------------------------- inputs

def filter_year(df311, year=None):
    """Keep complaints whose requested_datetime, in Eastern time (C13), falls in year.

    year defaults to config.STUDY_YEAR (2025). The city's file follows UTC days, so the 2025 file
    starts at 7 p.m. on 31 Dec 2024 Eastern time; those 36 complaints are dropped. P8 reuses this
    with config.ROBUSTNESS_YEAR for the 2021 check.
    """
    year = config.STUDY_YEAR if year is None else year
    local = pd.to_datetime(df311["requested_datetime"], utc=True).dt.tz_convert(config.LOCAL_TZ)
    keep = (local.dt.year == year).to_numpy()
    out = df311[keep].copy()
    out["month_num"] = local[keep].dt.month.astype(int).to_numpy()
    return log_shape(out, "311_analysis", f"complaints in {year} (Eastern time)")


def analysis_complaints(df311, year=None):
    """Complaints used in every research question.

    Service Not Needed rows are left out (C7), then filter_year keeps one calendar year in
    Eastern time (default config.STUDY_YEAR). Adds month_num (1 to 12) for the monthly counts.
    """
    out = df311.copy()
    if "is_service_not_needed" in out.columns:
        out = out[~out["is_service_not_needed"].fillna(False).astype(bool)]
        out = log_shape(out, "311_analysis", "Service Not Needed left out (C7)")
    out = filter_year(out, year)
    for col in ("zipcode", "district"):
        if col in out.columns:
            out[col] = _key(out[col])
    return out


def load_areas():
    """ZIP and council district polygons (H3 boundary files), with area_km2 in the projected CRS."""
    import geopandas as gpd

    areas = {}
    for level, path in (("zipcode", config.ZIP_BOUNDARIES), ("district", config.COUNCIL_DISTRICTS)):
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: download the boundary files (README)")
        shapes = gpd.read_file(path).rename(columns=config.BOUNDARY_COLUMN_RENAMES)
        shapes[level] = _key(shapes[level])
        shapes = shapes[[level, "geometry"]].dissolve(by=level, as_index=False).to_crs(config.PROJECTED_CRS)
        shapes["area_km2"] = shapes.geometry.area / 1e6
        areas[level] = shapes
    return areas


def area_summary(df311, business, areas):
    """Complaints and businesses per area: the AREA_SUMMARY tables (data contract).

    areas is a table with the area key (zipcode or district) and area_km2. business may be None,
    for the complaint columns only. Areas with no complaints or businesses get 0, not missing.
    """
    level = next(c for c in ("zipcode", "district", "neighborhood") if c in areas.columns)
    out = pd.DataFrame(areas).drop(columns="geometry", errors="ignore").copy()
    out[level] = _key(out[level])
    data = df311[df311[level].notna()]
    groups = {
        "complaints": data,
        "complaints_business": data[data["complaint_type"].isin(config.BUSINESS_RELATED_TYPES)],
        "complaints_non_business": data[data["complaint_type"].isin(config.NON_BUSINESS_TYPES)],
    }
    for name, part in groups.items():
        out[name] = out[level].map(part[level].value_counts()).fillna(0).astype(int)
    out["complaints_per_km2"] = out["complaints"] / out["area_km2"]
    out["business_complaints_per_km2"] = out["complaints_business"] / out["area_km2"]
    out["non_business_complaints_per_km2"] = out["complaints_non_business"] / out["area_km2"]
    if business is not None:
        biz = business[business[level].notna()].copy()
        biz[level] = _key(biz[level])
        out["businesses"] = out[level].map(biz[level].value_counts()).fillna(0).astype(int)
        open_biz = biz[biz["is_open"] == 1]
        out["businesses_open"] = out[level].map(open_biz[level].value_counts()).fillna(0).astype(int)
        out["businesses_per_km2"] = out["businesses"] / out["area_km2"]
        out["businesses_open_per_km2"] = out["businesses_open"] / out["area_km2"]
        for group in config.CATEGORY_GROUPS:
            part = biz[biz["category_group"] == group]
            out[f"n_{_slug(group)}"] = out[level].map(part[level].value_counts()).fillna(0).astype(int)
    order = pd.to_numeric(out[level], errors="coerce")
    return out.iloc[order.argsort(kind="stable")].reset_index(drop=True) if order.notna().all() else out


# ---------------------------------------------------------------- RQ1

def complaint_hotspots(df311, areas):
    """RQ1 (descriptive): complaints per km2 by ZIP and district, concentration, monthly counts.

    areas: {"zipcode": ..., "district": ...} tables with area_km2 (and geometry for the maps).
    Returns the findings and saves the tables and figures.
    """
    zips = area_summary(df311, None, areas["zipcode"]).sort_values("complaints", ascending=False)
    with_zip = int(zips["complaints"].sum())
    n_top = max(1, math.ceil(config.CONCENTRATION_TOP_SHARE * len(zips)))
    top_share = 100 * zips["complaints"].head(n_top).sum() / with_zip if with_zip else 0.0
    area_share = 100 * zips["area_km2"].head(n_top).sum() / zips["area_km2"].sum()
    concentration = pd.DataFrame([{
        "zip_codes": len(zips), "top_zip_codes": n_top, "complaints_with_zip": with_zip,
        "top_share_pct": round(top_share, 1), "top_area_share_pct": round(area_share, 1),
        "top_zipcodes": ", ".join(zips["zipcode"].head(n_top)),
    }])
    _save_table(concentration, config.CONCENTRATION)

    monthly = _monthly_counts(df311)
    _save_table(monthly, config.MONTHLY_COUNTS)
    peak = monthly.loc[monthly["complaint_type"] == "All complaints"].sort_values("complaints").iloc[-1]

    findings = [
        _finding("RQ1", f"The top {n_top} of {len(zips)} ZIP codes ({area_share:.0f}% of the area) hold "
                        f"{top_share:.1f}% of complaints with a ZIP", None, None, None),
        _finding("RQ1", f"Complaints peak in {_month_name(peak['month_num'])} "
                        f"({int(peak['complaints']):,} complaints)", None, None, None),
    ]

    if "geometry" in areas["zipcode"].columns:
        zip_map = areas["zipcode"].merge(zips.drop(columns="area_km2"), on="zipcode", how="left")
        top_rate = zips.sort_values("complaints_per_km2").iloc[-1]
        _choropleth(zip_map, "complaints_per_km2", "Complaints per km²",
                    f"Complaint rates are highest in ZIP {top_rate['zipcode']} "
                    f"({top_rate['complaints_per_km2']:,.0f} per km²)", config.FIGURE_FILES["rq1_zip"],
                    extra=f"The {_number_word(n_top)} ZIP codes with the most complaints (by count) hold "
                          f"{top_share:.1f}% of them")
        districts = area_summary(df311, None, areas["district"])
        top_district = districts.sort_values("complaints_per_km2").iloc[-1]
        district_map = areas["district"].merge(districts.drop(columns="area_km2"), on="district", how="left")
        _choropleth(district_map, "complaints_per_km2", "Complaints per km²",
                    f"Council district {top_district['district']} has the most complaints per km² "
                    f"({top_district['complaints_per_km2']:,.0f})", config.FIGURE_FILES["rq1_district"],
                    label_column="district")
        _top_type_maps(df311, areas["zipcode"])
    _monthly_figure(monthly, peak)
    return findings


def hexbin_map(df311, city=None):
    """RQ1 required heat map: located complaints in hexagons of about config.HEXBIN_SIZE_M metres."""
    import geopandas as gpd

    located = _located(df311)
    points = gpd.GeoSeries(gpd.points_from_xy(located["lon"], located["lat"]), crs="EPSG:4326")
    points = points.to_crs(config.PROJECTED_CRS)
    x, y = points.x.to_numpy(), points.y.to_numpy()
    gridsize = max(10, int(round((x.max() - x.min()) / config.HEXBIN_SIZE_M)))
    fig, ax = plt.subplots(figsize=(8, 8))
    hb = ax.hexbin(x, y, gridsize=gridsize, cmap="viridis", mincnt=1, bins="log")
    if city is not None:
        city.to_crs(config.PROJECTED_CRS).boundary.plot(ax=ax, color="black", linewidth=0.8)
    fig.colorbar(hb, ax=ax, shrink=0.7, label=f"Complaints per hexagon (log scale; about "
                                               f"{config.HEXBIN_SIZE_M} m across)")
    peak = int(hb.get_array().max())
    _map_axes(ax)
    _finish(fig, ax, f"Complaints cluster in small hotspots (up to {peak:,} in one hexagon)",
            config.FIGURE_FILES["rq1_hexbin"], extra=f"{len(located):,} located complaints",
            source=config.FIGURE_SOURCE_311)


def zip_clusters(df311, areas):
    """RQ1 / D22b (descriptive): ZIPs grouped by complaint mix.

    Shares of each ZIP's located complaints in the top config.CLUSTER_TOP_TYPES types plus Other
    types; k-means for k in config.CLUSTER_K_RANGE, k chosen by the silhouette score. k-means runs on
    one processor thread so the result is the same on every machine (see D22a). Clusters are named
    by the two complaint types most above the city average.
    """
    data = _located(df311)
    data = data[data["zipcode"].notna()]
    top = data["complaint_type"].value_counts().head(config.CLUSTER_TOP_TYPES).index
    kind = data["complaint_type"].where(data["complaint_type"].isin(top), OTHER_TYPES)
    shares = pd.crosstab(data["zipcode"], kind, normalize="index")
    shares = shares.reindex(columns=list(top) + [OTHER_TYPES], fill_value=0.0)
    city = kind.value_counts(normalize=True).reindex(shares.columns)

    low, high = config.CLUSTER_K_RANGE
    scores = {}
    with threadpool_limits(limits=1):
        for k in range(low, min(high, len(shares) - 1) + 1):
            model = KMeans(n_clusters=k, n_init=20, random_state=config.RANDOM_SEED).fit(shares)
            scores[k] = (silhouette_score(shares, model.labels_), model)
    best_k = max(scores, key=lambda k: scores[k][0])
    silhouette, model = scores[best_k]

    out = shares.copy()
    out.columns = [f"share_{_slug(c)}" for c in shares.columns]
    out.insert(0, "cluster", model.labels_ + 1)
    names = {}
    for c in range(best_k):
        lift = (shares[model.labels_ == c].mean() - city).drop(OTHER_TYPES)   # name by real types only
        names[c + 1] = " and ".join(lift.sort_values(ascending=False).index[:2]) + " above average"
    out.insert(1, "cluster_name", out["cluster"].map(names))
    out = out.reset_index().rename(columns={"index": "zipcode"})
    _save_table(out, config.ZIP_CLUSTERS)
    _save_table(pd.DataFrame({"k": list(scores), "silhouette": [round(scores[k][0], 3) for k in scores]}),
                config.ZIP_CLUSTER_SCORES)

    if "geometry" in areas["zipcode"].columns:
        _cluster_map(areas["zipcode"].merge(out[["zipcode", "cluster", "cluster_name"]], on="zipcode", how="left"),
                     best_k)
    sizes = out["cluster"].value_counts().sort_index()
    detail = "; ".join(f"{c}: {names[c]} ({sizes[c]} ZIP{'s' if sizes[c] != 1 else ''})" for c in sizes.index)
    return [_finding("RQ1", f"{best_k} types of ZIP by complaint mix (silhouette {silhouette:.2f}): {detail}",
                     round(silhouette, 3), None, None)]


# ---------------------------------------------------------------- RQ2

def density_vs_complaints(df311, business, areas, open_only=False, min_area_km2=None):
    """RQ2: business density against business-related and non-business complaints per km2 (per ZIP).

    Spearman and log-log OLS on log(RATE_LOG_OFFSET + rate) for each complaint group; one stacked
    regression with an interaction term (standard errors clustered by ZIP) tests whether the two
    slopes differ; the slope difference is bootstrapped over ZIPs. open_only uses open businesses
    (D13); min_area_km2 drops small ZIPs (sensitivity check).
    """
    zips = area_summary(df311, business, areas["zipcode"])
    if min_area_km2 is not None:
        zips = zips[zips["area_km2"] >= min_area_km2]
    density = "businesses_open_per_km2" if open_only else "businesses_per_km2"
    x = np.log(config.RATE_LOG_OFFSET + zips[density].to_numpy(float))
    rows = []
    for label, col in (("business-related", "business_complaints_per_km2"),
                       ("non-business", "non_business_complaints_per_km2"),
                       ("all", "complaints_per_km2")):
        rho, p_rho = stats.spearmanr(zips[density], zips[col])
        y = np.log(config.RATE_LOG_OFFSET + zips[col].to_numpy(float))
        fit = _ols(np.column_stack([np.ones_like(x), x]), y)
        rows.append({"complaints": label, "zips": len(zips), "spearman_rho": rho, "spearman_p": p_rho,
                     "slope": fit["beta"][1], "slope_ci_low": fit["ci_low"][1],
                     "slope_ci_high": fit["ci_high"][1], "slope_p": fit["p"][1]})

    y_b = np.log(config.RATE_LOG_OFFSET + zips["business_complaints_per_km2"].to_numpy(float))
    y_n = np.log(config.RATE_LOG_OFFSET + zips["non_business_complaints_per_km2"].to_numpy(float))
    stacked = _interaction_test(x, y_b, y_n)
    boot = _bootstrap_slope_difference(x, y_b, y_n)
    table = pd.DataFrame(rows)
    table["open_only"] = open_only
    table["min_area_km2"] = min_area_km2
    table["slope_difference"] = stacked["difference"]
    table["interaction_p"] = stacked["p"]
    table["bootstrap_ci_low"], table["bootstrap_ci_high"] = boot
    return table, zips


# ---------------------------------------------------------------- RQ3

def nearest_business(df311, matches, business, radius_m=None):
    """Each located complaint's nearest business from Strategy A (MATCH_A rank 1), D20.

    Complaints whose nearest business is further than radius_m get config.NO_NEARBY_BUSINESS.
    """
    radius_m = config.NEAREST_RADIUS_M if radius_m is None else radius_m
    located = _located(df311)
    first = matches[matches["rank"] == 1][["service_request_id", "business_id", "distance_m",
                                           "n_within_radius", "is_open"]]
    out = located.merge(first, on="service_request_id", how="inner")
    out = out.merge(business[["business_id", "category_group"]], on="business_id", how="left")
    near = out["distance_m"] <= radius_m
    out["nearest_category_group"] = out["category_group"].where(near, config.NO_NEARBY_BUSINESS)
    return out


def category_patterns(df311, matches, business, radius_m=None, nearest=None):
    """RQ3: complaint mix (top config.RQ3_TOP_TYPES types plus Other types) by nearest category.

    Chi-square test of independence, adjusted standardized residuals and Cramér's V. Complaints
    whose nearest business is in Other (no category labels, C4) are left out of the test.
    Pass nearest to use another nearest-business table (the open-only check).
    """
    data = nearest if nearest is not None else nearest_business(df311, matches, business, radius_m)
    excluded = int((data["nearest_category_group"] == "Other").sum())
    data = data[data["nearest_category_group"] != "Other"]
    top = data["complaint_type"].value_counts().head(config.RQ3_TOP_TYPES).index
    kind = data["complaint_type"].where(data["complaint_type"].isin(top), OTHER_TYPES)
    columns = [g for g in config.CATEGORY_GROUPS if g != "Other"] + [config.NO_NEARBY_BUSINESS]
    table = pd.crosstab(kind, data["nearest_category_group"])
    table = table.reindex(index=list(top) + [OTHER_TYPES], columns=[c for c in columns if c in table.columns],
                          fill_value=0)
    table = table.loc[table.sum(axis=1) > 0, table.sum(axis=0) > 0]   # empty rows or columns have no test
    chi2, p, dof, expected = stats.chi2_contingency(table.to_numpy())
    n = table.to_numpy().sum()
    row = table.sum(axis=1).to_numpy()[:, None] / n
    col = table.sum(axis=0).to_numpy()[None, :] / n
    residuals = (table.to_numpy() - expected) / np.sqrt(expected * (1 - row) * (1 - col))
    residuals = pd.DataFrame(residuals, index=table.index, columns=table.columns)
    v = math.sqrt(chi2 / (n * (min(table.shape) - 1)))
    return {"table": table, "residuals": residuals, "chi2": chi2, "p": p, "dof": dof,
            "cramers_v": v, "n": int(n), "excluded_other": excluded}


# ---------------------------------------------------------------- RQ4

def cleanliness_vs_sanitation(df311, business, business_text, radius_m=None, open_only=False):
    """RQ4: restaurants' cleanliness_rate against sanitation complaints within radius_m.

    The count is made around each restaurant with a haversine BallTree on the located sanitation
    complaints (analysis choices, D18), not from MATCH_A, which would undercount in busy areas.
    Also counts businesses within the same radius, for the density-adjusted check.
    """
    radius_m = config.MATCH_RADIUS_M if radius_m is None else radius_m
    rest = business[business["category_group"] == config.RESTAURANT_GROUP]
    if open_only:
        rest = rest[rest["is_open"] == 1]
    rest = rest.merge(business_text, on="business_id", how="inner")
    rest = rest[rest["lat"].notna() & rest["lon"].notna()].copy()
    complaints = _located(df311)
    sanitation = complaints[complaints["complaint_type"].isin(config.SANITATION_TYPES)]
    points = np.radians(rest[["lat", "lon"]].to_numpy(float))
    rest["sanitation_within"] = _count_within(sanitation, points, radius_m)
    rest["businesses_within"] = _count_within(business, points, radius_m)
    rest["sanitation_per_business"] = rest["sanitation_within"] / rest["businesses_within"].clip(lower=1)
    rho, p = stats.spearmanr(rest["cleanliness_rate"], rest["sanitation_within"])
    rho_adj, p_adj = stats.spearmanr(rest["cleanliness_rate"], rest["sanitation_per_business"])
    result = {"restaurants": len(rest), "radius_m": radius_m, "open_only": open_only,
              "sanitation_complaints": len(sanitation), "spearman_rho": rho, "spearman_p": p,
              "rho_per_business": rho_adj, "p_per_business": p_adj,
              "median_sanitation_within": float(rest["sanitation_within"].median())}
    return result, rest


# ---------------------------------------------------------------- findings

def strategy_c_patterns(nearest):
    """RQ3, Strategy C version (descriptive only, no test: C picks businesses by category, so a test
    would be circular, D20).

    nearest is the COMPLAINT_NEAREST table (top_c_category_group from MATCH_C). Saves the complaint
    type x Strategy C category table for C-matched complaints and returns one descriptive finding.
    """
    data = nearest[nearest["top_c_category_group"].notna()]
    if data.empty:
        return []
    top = data["complaint_type"].value_counts().head(config.RQ3_TOP_TYPES).index
    kind = data["complaint_type"].where(data["complaint_type"].isin(top), OTHER_TYPES)
    table = pd.crosstab(kind, data["top_c_category_group"])
    _save_table(table.reset_index(), config.RQ3_STRATEGY_C)
    same = (data["top_c_category_group"] == data["nearest_category_group"]).mean()
    groups = data["top_c_category_group"].value_counts(normalize=True)
    return [_finding("RQ3", f"Strategy C (descriptive, no test, D20): {len(data):,} complaints matched; its business is "
                            f"in the same category group as the nearest business (Strategy A) for {100 * same:.0f}%; "
                            f"most common group {groups.index[0]} ({100 * groups.iloc[0]:.0f}%)",
                     round(same, 3), None, None)]


def load_neighbourhoods():
    """Neighbourhood polygons (H3 boundary files, S23) with area_km2 in the projected CRS."""
    import geopandas as gpd

    path = config.NEIGHBORHOODS
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: download the boundary files (README)")
    shapes = gpd.read_file(path).rename(columns=config.BOUNDARY_COLUMN_RENAMES)
    shapes["neighborhood"] = _key(shapes["neighborhood"])
    shapes = shapes[["neighborhood", "geometry"]].dissolve(by="neighborhood", as_index=False)
    shapes = shapes.to_crs(config.PROJECTED_CRS)
    shapes["area_km2"] = shapes.geometry.area / 1e6
    return shapes


def neighbourhood_hotspots(df311, business, areas):
    """RQ1 by neighbourhood (descriptive only, S23): AREA_SUMMARY_NEIGHBORHOOD and one finding.

    Neighbourhoods are small, so the ranking uses only those of at least config.MIN_AREA_KM2,
    the same small-area rule as the RQ2 check.
    """
    if "neighborhood" not in df311.columns:
        raise KeyError("neighborhood column missing: re-run clean_311 with the neighbourhood labels (S23)")
    table = area_summary(df311, business, areas)
    _save_table(table, config.AREA_SUMMARY_NEIGHBORHOOD)
    large = table[table["area_km2"] >= config.MIN_AREA_KM2].sort_values("complaints_per_km2", ascending=False)
    top = "; ".join(f"{r.neighborhood} ({r.complaints_per_km2:,.0f})" for r in large.head(3).itertuples())
    with_complaints = int((table["complaints"] > 0).sum())
    return [_finding("RQ1", f"Neighbourhoods (descriptive): {with_complaints} of {len(table)} have complaints; "
                            f"most complaints per km² among those of at least {config.MIN_AREA_KM2:g} km²: {top}",
                     None, None, None)]


def write_findings(findings):
    """findings.csv: one row per finding, labelled descriptive or statistically supported (D18)."""
    out = pd.DataFrame(findings, columns=["rq", "finding", "statistic", "p_value", "effect_size",
                                          "label", "robust_open_only"])
    tested = out["p_value"].notna()
    out.loc[tested, "label"] = np.where(out.loc[tested, "p_value"] < config.SIGNIFICANCE_LEVEL,
                                        "statistically supported", "descriptive")
    out.loc[~tested, "label"] = "descriptive"
    _save_table(out, config.FINDINGS)
    return out


# ---------------------------------------------------------------- run

def strategy_comparison_chart(comparison):
    """H7: match rates of Strategies A, B and C on the located complaints, with B and C at the check thresholds.

    comparison: the one-row STRATEGY_COMPARISON table from integrate_hybrid (P5). Saves the figure and
    returns the rows it plotted (strategy, setting, matched, rate).
    """
    row = comparison.iloc[0]
    located = int(row["located_complaints"])
    t_main = config.SIMILARITY_THRESHOLD
    rows = [("A", f"within {config.MATCH_RADIUS_M} m", row["A_matched"], row["A_match_rate"], True)]
    for s in ("B", "C"):
        for t in config.SIMILARITY_THRESHOLDS_TO_COMPARE:
            main = abs(t - t_main) < 1e-9
            col = f"{s}_matched" if main else f"{s}_matched_{t}"
            rate = f"{s}_match_rate" if main else f"{s}_match_rate_{t}"
            rows.append((s, f"threshold {t}" + (" (main)" if main else " (check)"), row[col], row[rate], main))
    plotted = pd.DataFrame(rows, columns=["strategy", "setting", "matched", "rate", "main"])

    fig, ax = plt.subplots(figsize=(9, 5.5))
    colours = {"A": OKABE_ITO[4], "B": OKABE_ITO[0], "C": OKABE_ITO[2]}
    labels = [f"{r.strategy}: {r.setting}" for r in plotted.itertuples()]
    y = np.arange(len(plotted))[::-1]
    for yi, r in zip(y, plotted.itertuples()):
        ax.barh(yi, 100 * r.rate, color=colours[r.strategy], hatch=None if r.main else "//",
                edgecolor="black" if r.main else colours[r.strategy], linewidth=0.8,
                alpha=1.0 if r.main else 0.55)
        ax.text(100 * r.rate + 0.6, yi, f"{100 * r.rate:.1f}% ({int(r.matched):,})", va="center", fontsize=8)
    ax.set_yticks(y, labels, fontsize=9)
    ax.set_xlim(0, max(100 * plotted["rate"].max() * 1.25, 10))
    ax.set_xlabel(f"Located complaints matched (% of {located:,})")
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor="#999999", edgecolor="black"),
               plt.Rectangle((0, 0), 1, 1, facecolor="#999999", hatch="//", alpha=0.55)]
    ax.legend(handles, ["Main setting", "Check setting"], fontsize=8, loc="lower right")
    main = plotted[plotted["main"]].set_index("strategy")["rate"]
    _finish(fig, ax, f"Distance alone links {100 * main['A']:.0f}% of complaints; "
                     f"needing distance and meaning (C) links {100 * main['C']:.0f}%",
            config.FIGURE_FILES["strategy_comparison"],
            extra="A: distance (D10); B: complaint type and category similarity (D11); C: both (D12)")
    return plotted


def run():
    """Run every analysis: main results, the 200 m re-run, the open-only re-run and the small-ZIP check."""
    for path, made_by in [(config.CLEAN_311, "clean_311"), (config.CLEAN_BUSINESS, "clean_yelp"),
                          (config.BUSINESS_TEXT, "text_features"), (config.MATCH_A, "integrate_geo")]:
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run python -m src.{made_by} first")
    config.TABLES.mkdir(parents=True, exist_ok=True)
    config.FIGURES.mkdir(parents=True, exist_ok=True)

    with stage_timer("analysis"):
        df311 = analysis_complaints(pd.read_pickle(config.CLEAN_311))
        log_shape(_located(df311), "311_analysis", "located complaints")
        business = pd.read_pickle(config.CLEAN_BUSINESS)
        for col in ("zipcode", "district"):
            business[col] = _key(business[col])
        business_text = pd.read_pickle(config.BUSINESS_TEXT)
        matches = pd.read_pickle(config.MATCH_A)
        areas = load_areas()
        city = _city_outline()

        for level, path in (("zipcode", config.AREA_SUMMARY_ZIP), ("district", config.AREA_SUMMARY_DISTRICT)):
            _save_table(area_summary(df311, business, areas[level]), path)
        business["neighborhood"] = _key(business["neighborhood"])
        df311["neighborhood"] = _key(df311["neighborhood"])

        findings = complaint_hotspots(df311, areas)
        findings += neighbourhood_hotspots(df311, business, load_neighbourhoods())
        hexbin_map(df311, city)
        findings += zip_clusters(df311, areas)

        # RQ2: main, open-only and small-ZIP check
        rq2_main, zips = density_vs_complaints(df311, business, areas)
        rq2_open, _ = density_vs_complaints(df311, business, areas, open_only=True)
        rq2_area, _ = density_vs_complaints(df311, business, areas, min_area_km2=config.MIN_AREA_KM2)
        rq2_main["check"], rq2_open["check"], rq2_area["check"] = "main", "open only", "ZIPs >= MIN_AREA_KM2"
        _save_table(pd.concat([rq2_main, rq2_open, rq2_area]), config.RQ2_TESTS)
        _density_figure(zips, rq2_main)
        findings += _rq2_findings(rq2_main, rq2_open, rq2_area)

        # RQ3: main (100 m), 200 m re-run and open-only re-run, all Strategy A (D20)
        nearest = nearest_business(df311, matches, business)
        rq3_main = category_patterns(df311, matches, business, nearest=nearest)
        rq3_200 = category_patterns(df311, matches, business, radius_m=config.SENSITIVITY_RADIUS_M)
        rq3_open = category_patterns(df311, matches, business, nearest=_nearest_open(df311, business))
        rq3_main["table"].to_csv(config.RQ3_CROSSTAB)
        rq3_main["residuals"].round(2).to_csv(config.RQ3_RESIDUALS)
        _save_table(pd.DataFrame([_rq3_row(r, c) for r, c in ((rq3_main, f"main, {config.NEAREST_RADIUS_M} m"),
                    (rq3_200, f"{config.SENSITIVITY_RADIUS_M} m"), (rq3_open, f"open only, {config.NEAREST_RADIUS_M} m"))]),
                    config.RQ3_TESTS)
        _residual_heatmap(rq3_main)
        _category_bar(nearest)
        findings += _rq3_findings(rq3_main, rq3_200, rq3_open)
        findings += strategy_c_patterns(_save_nearest(nearest, df311, business))

        # RQ4: main (100 m), 200 m re-run and open-only re-run
        rq4 = [cleanliness_vs_sanitation(df311, business, business_text),
               cleanliness_vs_sanitation(df311, business, business_text, radius_m=config.SENSITIVITY_RADIUS_M),
               cleanliness_vs_sanitation(df311, business, business_text, open_only=True)]
        _save_table(pd.DataFrame([r for r, _ in rq4]), config.RQ4_TESTS)
        _rq4_figure(rq4[0][1], rq4[0][0])
        findings += _rq4_findings(*[r for r, _ in rq4])

        if config.STRATEGY_COMPARISON.exists():
            strategy_comparison_chart(pd.read_csv(config.STRATEGY_COMPARISON))

        out = write_findings(findings)
        print(out[["rq", "label", "finding"]].to_string(index=False))


# ---------------------------------------------------------------- statistics helpers

def _ols(X, y):
    """Ordinary least squares with classical standard errors, 95% intervals and p-values."""
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    sigma2 = resid @ resid / (n - k)
    se = np.sqrt(np.diag(sigma2 * np.linalg.pinv(X.T @ X)))
    t = beta / se
    crit = stats.t.ppf(0.975, n - k)
    return {"beta": beta, "se": se, "p": 2 * stats.t.sf(np.abs(t), n - k),
            "ci_low": beta - crit * se, "ci_high": beta + crit * se}


def _interaction_test(x, y_b, y_n):
    """Stacked regression y ~ x * is_business with standard errors clustered by ZIP (CR1)."""
    n = len(x)
    xs = np.concatenate([x, x])
    is_b = np.concatenate([np.ones(n), np.zeros(n)])
    X = np.column_stack([np.ones(2 * n), xs, is_b, xs * is_b])
    y = np.concatenate([y_b, y_n])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    bread = np.linalg.pinv(X.T @ X)
    clusters = np.concatenate([np.arange(n), np.arange(n)])
    meat = np.zeros((4, 4))
    for g in range(n):
        score = X[clusters == g].T @ resid[clusters == g]
        meat += np.outer(score, score)
    adj = (n / (n - 1)) * ((2 * n - 1) / (2 * n - 4))
    cov = adj * bread @ meat @ bread
    se = math.sqrt(cov[3, 3])
    t = beta[3] / se
    return {"difference": beta[3], "se": se, "p": 2 * stats.t.sf(abs(t), n - 1)}


def _bootstrap_slope_difference(x, y_b, y_n):
    """95% percentile interval of slope(business) - slope(non-business), resampling ZIPs."""
    rng = np.random.default_rng(config.RANDOM_SEED)
    diffs = []
    for _ in range(config.BOOTSTRAP_RESAMPLES):
        idx = rng.integers(0, len(x), len(x))
        if np.ptp(x[idx]) == 0:
            continue
        diffs.append(np.polyfit(x[idx], y_b[idx], 1)[0] - np.polyfit(x[idx], y_n[idx], 1)[0])
    return tuple(np.percentile(diffs, [2.5, 97.5]))


def _count_within(points_df, centres_rad, radius_m):
    """Number of rows of points_df (lat, lon) within radius_m of each centre (haversine BallTree)."""
    pts = points_df[["lat", "lon"]].apply(pd.to_numeric, errors="coerce").dropna()
    if pts.empty or not len(centres_rad):
        return np.zeros(len(centres_rad), dtype=int)
    tree = build_tree(pts)
    return tree.query_radius(centres_rad, r=radius_m / EARTH_RADIUS_M, count_only=True)


def _nearest_open(df311, business):
    """Nearest open business for each located complaint (open-only check, D13), same haversine rule."""
    located = _located(df311).copy()
    open_biz = business[(business["is_open"] == 1) & business["lat"].notna() & business["lon"].notna()]
    tree = build_tree(open_biz)
    dist, idx = tree.query(np.radians(located[["lat", "lon"]].to_numpy(float)), k=1)
    located["distance_m"] = dist[:, 0] * EARTH_RADIUS_M
    located["category_group"] = open_biz["category_group"].to_numpy()[tree._business_rows[idx[:, 0]]]
    near = located["distance_m"] <= config.NEAREST_RADIUS_M
    located["nearest_category_group"] = located["category_group"].where(near, config.NO_NEARBY_BUSINESS)
    return located


# ---------------------------------------------------------------- findings helpers

def _finding(rq, text, statistic, p_value, effect_size, robust=None):
    return {"rq": rq, "finding": text, "statistic": statistic, "p_value": p_value,
            "effect_size": effect_size, "label": None, "robust_open_only": robust}


def _same_result(p_main, p_check, sign_main, sign_check):
    """'yes' if the check gives the same direction and the same significance decision."""
    alpha = config.SIGNIFICANCE_LEVEL
    return "yes" if (np.sign(sign_main) == np.sign(sign_check)
                     and (p_main < alpha) == (p_check < alpha)) else "no"


def _rq2_findings(main, open_only, small):
    out = []
    for label in ("business-related", "non-business"):
        m = main[main["complaints"] == label].iloc[0]
        o = open_only[open_only["complaints"] == label].iloc[0]
        out.append(_finding("RQ2", f"Business density vs {label} complaints per km² across {int(m['zips'])} "
                                   f"ZIPs: Spearman rho {m['spearman_rho']:.2f}; log-log slope {m['slope']:.2f} "
                                   f"(95% CI {m['slope_ci_low']:.2f} to {m['slope_ci_high']:.2f})",
                            round(m["spearman_rho"], 3), m["spearman_p"], round(m["slope"], 3),
                            _same_result(m["spearman_p"], o["spearman_p"], m["spearman_rho"], o["spearman_rho"])))
    m, o, s = main.iloc[0], open_only.iloc[0], small.iloc[0]
    out.append(_finding("RQ2", f"Slope difference (business-related minus non-business) {m['slope_difference']:.2f}; "
                               f"bootstrap 95% CI {m['bootstrap_ci_low']:.2f} to {m['bootstrap_ci_high']:.2f}; "
                               f"without ZIPs under {config.MIN_AREA_KM2:g} km²: {s['slope_difference']:.2f} "
                               f"({_p_text(s['interaction_p'])})",
                        round(m["slope_difference"], 3), m["interaction_p"], round(m["slope_difference"], 3),
                        _same_result(m["interaction_p"], o["interaction_p"], m["slope_difference"],
                                     o["slope_difference"])))
    return out


def _rq3_row(result, check):
    return {"check": check, "complaints": result["n"], "chi2": round(result["chi2"], 1), "dof": result["dof"],
            "p_value": result["p"], "cramers_v": round(result["cramers_v"], 3),
            "excluded_other": result["excluded_other"]}


def _rq3_findings(main, r200, open_only):
    res = main["residuals"].stack()
    top = res[res.abs() > 2].sort_values(key=abs, ascending=False).head(3)
    cells = "; ".join(f"{t} near {g} ({v:+.1f})" for (t, g), v in top.items()) or "no cell beyond ±2"
    robust = "yes" if (open_only["p"] < config.SIGNIFICANCE_LEVEL) == (main["p"] < config.SIGNIFICANCE_LEVEL) else "no"
    return [
        _finding("RQ3", f"Complaint mix differs by nearest business category within {config.NEAREST_RADIUS_M} m "
                        f"(chi-square {main['chi2']:,.0f}, df {main['dof']}, {main['n']:,} complaints); "
                        f"largest residuals: {cells}",
                 round(main["chi2"], 1), main["p"], round(main["cramers_v"], 3), robust),
        _finding("RQ3", f"Check at {config.SENSITIVITY_RADIUS_M} m: Cramér's V {r200['cramers_v']:.3f} "
                        f"(main {main['cramers_v']:.3f})", round(r200["chi2"], 1), r200["p"],
                 round(r200["cramers_v"], 3)),
    ]


def _rq4_findings(main, r200, open_only):
    robust = _same_result(main["spearman_p"], open_only["spearman_p"], main["spearman_rho"],
                          open_only["spearman_rho"])
    return [
        _finding("RQ4", f"Restaurants' cleanliness_rate vs sanitation complaints within {main['radius_m']} m "
                        f"({main['restaurants']:,} restaurants): Spearman rho {main['spearman_rho']:.2f}; "
                        f"per nearby business rho {main['rho_per_business']:.2f} ({_p_text(main['p_per_business'])})",
                 round(main["spearman_rho"], 3), main["spearman_p"], round(main["spearman_rho"], 3), robust),
        _finding("RQ4", f"Check at {r200['radius_m']} m: Spearman rho {r200['spearman_rho']:.2f}",
                 round(r200["spearman_rho"], 3), r200["spearman_p"], round(r200["spearman_rho"], 3)),
    ]


def _save_nearest(nearest, df311, business):
    """COMPLAINT_NEAREST (data contract), not committed. Strategy C columns come from MATCH_C (P5) when it exists."""
    out = nearest.rename(columns={"business_id": "nearest_business_id", "distance_m": "nearest_distance_m",
                                  "is_open": "nearest_is_open", "n_within_radius": "n_within_100m",
                                  "month_num": "month"})
    out["n_within_200m"] = _count_within(business, np.radians(out[["lat", "lon"]].to_numpy(float)),
                                         config.SENSITIVITY_RADIUS_M)
    out["top_c_business_id"], out["top_c_category_group"] = pd.NA, pd.NA
    if config.MATCH_C.exists():
        top_c = pd.read_pickle(config.MATCH_C)
        if "rank" in top_c.columns:
            top_c = top_c.sort_values("rank")
        top_c = (top_c.drop_duplicates("service_request_id")[["service_request_id", "business_id"]]
                 .merge(business[["business_id", "category_group"]], on="business_id", how="left")
                 .set_index("service_request_id"))
        out["top_c_business_id"] = out["service_request_id"].map(top_c["business_id"])
        out["top_c_category_group"] = out["service_request_id"].map(top_c["category_group"])
    cols = ["service_request_id", "complaint_type", "zipcode", "district", "month", "nearest_business_id",
            "nearest_distance_m", "nearest_category_group", "nearest_is_open", "n_within_100m",
            "n_within_200m", "top_c_business_id", "top_c_category_group"]
    out[cols].to_pickle(config.COMPLAINT_NEAREST)
    log_shape(out[cols], "complaint_nearest", "COMPLAINT_NEAREST")
    return out[cols]


# ---------------------------------------------------------------- figures

def _finish(fig, ax, title, filename, extra=None, source=None):
    ax.set_title(title, fontsize=12, loc="left")
    source = (source or config.FIGURE_SOURCE) + (f". {extra}" if extra else "")
    fig.text(0.01, 0.005, source, fontsize=7, color="#444444", ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(config.FIGURES / filename, dpi=200)
    plt.close(fig)


def _map_axes(ax):
    """Maps show places, not coordinates: no UTM tick numbers (H7); the projection is named in the source line."""
    ax.set_axis_off()


def _choropleth(gdf, column, label, title, filename, label_column=None, extra=None):
    fig, ax = plt.subplots(figsize=(8, 8))
    gdf.plot(column=column, cmap="cividis", linewidth=0.4, edgecolor="white", ax=ax, legend=True,
             legend_kwds={"label": label, "shrink": 0.7},
             missing_kwds={"color": "#dddddd", "label": "No complaints"})
    if label_column:
        for _, r in gdf.iterrows():
            p = r.geometry.representative_point()
            ax.annotate(str(r[label_column]), (p.x, p.y), ha="center", fontsize=7, color="white")
    _map_axes(ax)
    _finish(fig, ax, title, filename, extra=extra, source=config.FIGURE_SOURCE_311)


def _top_type_maps(df311, zip_shapes):
    types = df311["complaint_type"].value_counts().head(config.TOP_TYPES_MAPS).index
    fig, axes = plt.subplots(2, 2, figsize=(11, 11))
    for ax, t in zip(axes.ravel(), types):
        counts = df311[df311["complaint_type"] == t]["zipcode"].value_counts()
        g = zip_shapes.copy()
        g["rate"] = g["zipcode"].map(counts).fillna(0) / g["area_km2"]
        g.plot(column="rate", cmap="cividis", ax=ax, legend=True, linewidth=0.3, edgecolor="white",
               legend_kwds={"label": f"{t} per km²", "shrink": 0.6})
        ax.set_title(t, fontsize=10)
        ax.set_axis_off()
    top = df311["complaint_type"].value_counts().index[0]
    fig.suptitle(f"The four most common complaint types have different hotspots ({top} is the largest)",
                 fontsize=12, x=0.01, ha="left")
    fig.text(0.01, 0.005, config.FIGURE_SOURCE_311 + ". Rates per km² by ZIP code; each panel has its own "
             "colour scale, so compare patterns, not shades, across panels.", fontsize=7, color="#444444")
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
    fig.savefig(config.FIGURES / config.FIGURE_FILES["rq1_top_types"], dpi=200)
    plt.close(fig)


def _monthly_counts(df311):
    top = df311["complaint_type"].value_counts().head(config.TOP_TYPES_MONTHLY).index
    parts = [df311.groupby("month_num").size().rename("complaints").reset_index().assign(complaint_type="All complaints")]
    for t in top:
        part = df311[df311["complaint_type"] == t].groupby("month_num").size()
        part = part.reindex(range(1, 13), fill_value=0).rename("complaints").reset_index()
        parts.append(part.rename(columns={"index": "month_num"}).assign(complaint_type=t))
    return pd.concat(parts, ignore_index=True)[["complaint_type", "month_num", "complaints"]]


def _monthly_figure(monthly, peak):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 8), sharex=True)
    total = monthly[monthly["complaint_type"] == "All complaints"]
    ax1.plot(total["month_num"], total["complaints"], marker="o", color="#000000")
    ax1.set_ylim(bottom=0)
    ax1.set_ylabel("Complaints per month")
    for i, (t, part) in enumerate(monthly[monthly["complaint_type"] != "All complaints"].groupby("complaint_type", sort=False)):
        ax2.plot(part["month_num"], part["complaints"], marker=MARKERS[i], color=OKABE_ITO[i], label=t)
    ax2.set_ylim(bottom=0)
    ax2.set_ylabel("Complaints per month")
    ax2.set_xlabel(f"Month of {config.STUDY_YEAR} (Eastern time)")
    ax2.set_xticks(range(1, 13), [_month_name(m)[:3] for m in range(1, 13)])
    ax2.legend(title="Top complaint types", fontsize=8, title_fontsize=8, ncol=2)
    ax1.set_title(f"Complaints peak in {_month_name(peak['month_num'])}, with seasonal swings by type",
                  fontsize=12, loc="left")
    fig.text(0.01, 0.005, config.FIGURE_SOURCE_311, fontsize=7, color="#444444")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(config.FIGURES / config.FIGURE_FILES["rq1_monthly"], dpi=200)
    plt.close(fig)


def _cluster_map(gdf, k):
    fig, ax = plt.subplots(figsize=(8, 8))
    for c in range(1, k + 1):
        part = gdf[gdf["cluster"] == c]
        part.plot(ax=ax, color=OKABE_ITO[c - 1], edgecolor="white", linewidth=0.4,
                  label=f"{c}: {part['cluster_name'].iloc[0] if len(part) else ''}")
        for _, r in part.iterrows():
            p = r.geometry.representative_point()
            ax.annotate(str(c), (p.x, p.y), ha="center", fontsize=7, color="black")
    if gdf["cluster"].isna().any():
        gdf[gdf["cluster"].isna()].plot(ax=ax, color="#dddddd", edgecolor="white", linewidth=0.4)
    handles = [plt.Rectangle((0, 0), 1, 1, color=OKABE_ITO[c - 1]) for c in range(1, k + 1)]
    labels = [f"{c}: {gdf.loc[gdf['cluster'] == c, 'cluster_name'].iloc[0]}" for c in range(1, k + 1)
              if (gdf["cluster"] == c).any()]
    ax.legend(handles[:len(labels)], labels, title="Cluster (number on map)", fontsize=7, title_fontsize=8,
              loc="lower right")
    _map_axes(ax)
    _finish(fig, ax, f"Philadelphia has {_number_word(k)} types of ZIP code by complaint mix",
            config.FIGURE_FILES["rq1_clusters"], extra="k-means on complaint-type shares; k by silhouette score",
            source=config.FIGURE_SOURCE_311)


def _density_figure(zips, main):
    fig, ax = plt.subplots(figsize=(8, 6))
    x = config.RATE_LOG_OFFSET + zips["businesses_per_km2"]
    for i, (label, col) in enumerate((("business-related", "business_complaints_per_km2"),
                                      ("non-business", "non_business_complaints_per_km2"))):
        y = config.RATE_LOG_OFFSET + zips[col]
        ax.scatter(x, y, color=OKABE_ITO[i * 4], marker=MARKERS[i], alpha=0.8, label=f"{label.capitalize()} complaints")
        row = main[main["complaints"] == label].iloc[0]
        b1, b0 = np.polyfit(np.log(x), np.log(y), 1)   # slope, intercept
        xs = np.linspace(np.log(x).min(), np.log(x).max(), 50)
        ax.plot(np.exp(xs), np.exp(b0 + b1 * xs), color=OKABE_ITO[i * 4], linestyle=["-", "--"][i],
                label=f"Fitted line, slope {row['slope']:.2f}")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Businesses per km² + 1 (log scale)")
    ax.set_ylabel("Complaints per km² + 1 (log scale)")
    ax.legend(fontsize=8)
    m = main.iloc[0]
    steeper = "more" if m["slope_difference"] > 0 else "less"
    if m["interaction_p"] < config.SIGNIFICANCE_LEVEL:
        title = f"Business-related complaints rise {steeper} steeply with business density"
    else:
        title = "Complaints rise with business density, with no clear difference between groups"
    _finish(fig, ax, title, config.FIGURE_FILES["rq2_density"],
            extra=f"One point per ZIP code; interaction p = {m['interaction_p']:.3f}")


def _residual_heatmap(result):
    res = result["residuals"]
    fig, ax = plt.subplots(figsize=(11, 7))
    limit = max(2.0, float(np.nanmax(np.abs(res.to_numpy()))))
    im = ax.imshow(res.to_numpy(), cmap="PuOr_r", norm=TwoSlopeNorm(vcenter=0, vmin=-limit, vmax=limit),
                   aspect="auto")
    for i in range(res.shape[0]):
        for j in range(res.shape[1]):
            v = res.iat[i, j]
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7,
                    color="white" if abs(v) > limit * 0.6 else "black")
    ax.set_xticks(range(res.shape[1]), res.columns, rotation=35, ha="right", fontsize=8)
    ax.set_yticks(range(res.shape[0]), res.index, fontsize=8)
    ax.set_xlabel(f"Category group of the nearest business (within {config.NEAREST_RADIUS_M} m)")
    ax.set_ylabel("Complaint type")
    fig.colorbar(im, ax=ax, shrink=0.8, label="Adjusted standardized residual (beyond ±2 is notable)")
    verdict = ("differs" if result["p"] < config.SIGNIFICANCE_LEVEL else "shows no clear difference")
    _finish(fig, ax, f"Complaint mix {verdict} by nearest business category (Cramér's V = {result['cramers_v']:.2f})",
            config.FIGURE_FILES["rq3_residuals"],
            extra=f"Strategy A nearest business; {result['n']:,} located complaints")


def _category_bar(nearest):
    counts = nearest["nearest_category_group"].value_counts()
    excluded = int(counts.get("Other", 0))
    counts = counts.drop("Other", errors="ignore").sort_values()
    share = 100 * counts / counts.sum()
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.barh(share.index, share.to_numpy(), color=OKABE_ITO[4])
    for i, v in enumerate(share.to_numpy()):
        ax.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=8)
    ax.set_xlim(left=0)
    ax.set_xlabel("Share of located complaints (%)")
    ax.set_ylabel(f"Nearest business category (within {config.NEAREST_RADIUS_M} m)")
    top = share.index[-1]
    title = (f"Most complaints have no business within {config.NEAREST_RADIUS_M} m" if top == config.NO_NEARBY_BUSINESS
             else f"{top} is the most common nearest business category")
    _finish(fig, ax, title, config.FIGURE_FILES["rq3_categories"],
            extra=f"Strategy A; {excluded:,} complaints near an Other business left out, as in RQ3")


def _rq4_figure(rest, result):
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(rest["cleanliness_rate"], rest["sanitation_within"], s=8, alpha=0.25, color=OKABE_ITO[1],
               label="Restaurant")
    bins = pd.qcut(rest["cleanliness_rate"].rank(method="first"), q=config.RQ4_BINS, labels=False)
    binned = rest.groupby(bins).agg(rate=("cleanliness_rate", "mean"), count=("sanitation_within", "mean"))
    ax.plot(binned["rate"], binned["count"], marker="o", color="#000000", label="Mean per tenth of restaurants")
    ax.set_ylim(bottom=0)
    ax.set_xlabel(f"Cleanliness rate (share of {config.REVIEW_START_YEAR}+ reviews mentioning cleanliness)")
    ax.set_ylabel(f"Sanitation complaints within {result['radius_m']} m ({config.STUDY_YEAR})")
    ax.legend(fontsize=8)
    rho, p = result["spearman_rho"], result["spearman_p"]
    if p < config.SIGNIFICANCE_LEVEL:
        strength = "weak" if abs(rho) < 0.3 else "clear"
        title = (f"More cleanliness mentions go with {'more' if rho > 0 else 'fewer'} sanitation complaints\n"
                 f"nearby, but the link is {strength} (rho = {rho:.2f})")
    else:
        title = f"Cleanliness mentions show no clear link to nearby\nsanitation complaints (rho = {rho:.2f})"
    _finish(fig, ax, title, config.FIGURE_FILES["rq4"], extra=f"{result['restaurants']:,} restaurants")


# ---------------------------------------------------------------- small helpers

def _p_text(p):
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def _located(df311):
    has = df311["has_location"].fillna(False).astype(bool) if "has_location" in df311.columns else True
    return df311[has & df311["lat"].notna() & df311["lon"].notna()]


def _key(series):
    """Area codes as text without a trailing .0, so ZIPs and districts join across files."""
    return series.astype("string").str.strip().str.replace(r"\.0$", "", regex=True)


def _slug(text):
    return "".join(ch if ch.isalnum() else "_" for ch in str(text).lower()).strip("_").replace("__", "_")


def _save_table(df, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def _city_outline():
    import geopandas as gpd

    return gpd.read_file(config.CITY_LIMITS) if config.CITY_LIMITS.exists() else None


def _month_name(m):
    return ["January", "February", "March", "April", "May", "June", "July", "August", "September",
            "October", "November", "December"][int(m) - 1]


def _number_word(n):
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
    return words.get(int(n), str(n))


if __name__ == "__main__":
    run()
