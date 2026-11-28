"""Shared helpers used by every stage. Owner: Patrick (P1).

Public functions:
    stage_timer(stage_name)        context manager: records seconds and peak memory
    log_shape(df, dataset, step)   records rows and columns after a step; returns df
"""
import csv
import time
import tracemalloc
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import TABLES


@contextmanager
def stage_timer(stage_name):
    """Time a pipeline stage and record its peak memory.

    Append stage, seconds, peak_mb and timestamp to results/tables/runtime_log.csv.
    Use time.perf_counter and tracemalloc.
    """
    TABLES.mkdir(parents=True, exist_ok=True)
    path = TABLES / "runtime_log.csv"
    tracemalloc.start()
    started = time.perf_counter()

    try:
        yield
    finally:
        seconds = time.perf_counter() - started
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        fieldnames = ["stage", "seconds", "peak_mb", "timestamp"]
        with path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            if path.stat().st_size == 0:
                writer.writeheader()
            writer.writerow({
                "stage": stage_name,
                "seconds": seconds,
                "peak_mb": peak_bytes / (1024 * 1024),
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })


def log_shape(df, dataset, step):
    """Append dataset, step, rows, columns to results/tables/row_counts.csv and return df."""
    TABLES.mkdir(parents=True, exist_ok=True)
    path = TABLES / "row_counts.csv"
    rows, columns = df.shape
    fieldnames = ["dataset", "step", "rows", "columns"]

    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        if path.stat().st_size == 0:
            writer.writeheader()
        writer.writerow({
            "dataset": dataset,
            "step": step,
            "rows": rows,
            "columns": columns,
        })

    return df
