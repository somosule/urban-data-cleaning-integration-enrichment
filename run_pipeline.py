"""Run the pipeline: python run_pipeline.py [--stage STAGE]

Stages run in order: acquire, clean, text, integrate, analyze.
"""
import argparse

from src import config
from src import (acquire, analysis, clean_311, clean_yelp, integrate_features,
                 integrate_geo, integrate_hybrid, text_features)

STAGES = {
    "acquire": [acquire.run],
    "clean": [clean_311.run, clean_yelp.run],
    "text": [text_features.run],
    "integrate": [integrate_geo.run, integrate_features.run, integrate_hybrid.run],
    "analyze": [analysis.run],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=STAGES)
    args = parser.parse_args()
    if not args.stage:   # a full run starts fresh logs, so they hold this run only
        for name in ("row_counts.csv", "runtime_log.csv"):
            (config.TABLES / name).unlink(missing_ok=True)
    for name in [args.stage] if args.stage else STAGES:
        for step in STAGES[name]:
            step()


if __name__ == "__main__":
    main()
