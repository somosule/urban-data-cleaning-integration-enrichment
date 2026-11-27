"""Shared helpers used by every stage. Owner: Patrick (P1).

Public functions:
    stage_timer(stage_name)        context manager: records seconds and peak memory
    log_shape(df, dataset, step)   records rows and columns after a step; returns df
"""
from contextlib import contextmanager


@contextmanager
def stage_timer(stage_name):
    """Time a pipeline stage and record its peak memory.

    Append stage, seconds, peak_mb and timestamp to results/tables/runtime_log.csv.
    Use time.perf_counter and tracemalloc.
    """
    # TODO (P1)
    raise NotImplementedError
    yield


def log_shape(df, dataset, step):
    """Append dataset, step, rows, columns to results/tables/row_counts.csv and return df."""
    # TODO (P1)
    raise NotImplementedError
