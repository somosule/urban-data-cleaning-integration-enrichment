"""Phase 4: analysis and findings. Owner: Henrietta (H6).

Public functions (see docs/data_contract.md):
    complaint_hotspots(df311, areas) complaints per km2 by ZIP and district; maps
    density_vs_complaints(df311, business, areas) Spearman and log-log regression; all vs open-only
    category_patterns(df311, matches, business) complaint mix by category group; chi-square
    write_findings(findings)       findings.csv with descriptive or statistical labels
    run()                          run all analyses
"""


def complaint_hotspots(df311, areas):
    """Complaints per km2 by ZIP and district; maps."""
    # TODO (H6)
    raise NotImplementedError


def density_vs_complaints(df311, business, areas):
    """Spearman and log-log regression; all vs open-only."""
    # TODO (H6)
    raise NotImplementedError


def category_patterns(df311, matches, business):
    """Complaint mix by category group; chi-square."""
    # TODO (H6)
    raise NotImplementedError


def write_findings(findings):
    """Findings.csv with descriptive or statistical labels."""
    # TODO (H6)
    raise NotImplementedError


def run():
    """Run all analyses."""
    # TODO (H6)
    raise NotImplementedError


if __name__ == "__main__":
    run()
