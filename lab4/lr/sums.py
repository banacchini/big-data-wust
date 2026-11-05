"""Shared building blocks for batch-parallel linear regression.

Simple linear regression depends on the data only through
(n, sum_x, sum_y, sum_xy, sum_xx), and these sums are additive across
batches. Functions are defined at module level so they can be pickled
and sent to worker processes.
"""
from typing import Iterable
from typing import List
from typing import Tuple

Sums = Tuple[int, float, float, float, float]


def partial_sums(X: List[float], y: List[float]) -> Sums:
    """Computes (n, sum_x, sum_y, sum_xy, sum_xx) for one batch."""
    sum_x = sum_y = sum_xy = sum_xx = 0.0
    for xi, yi in zip(X, y):
        sum_x += xi
        sum_y += yi
        sum_xy += xi * yi
        sum_xx += xi * xi
    return len(X), sum_x, sum_y, sum_xy, sum_xx


def combine(parts: Iterable[Sums]) -> Sums:
    """Aggregates partial sums of batches."""
    n = 0
    sum_x = sum_y = sum_xy = sum_xx = 0.0
    for pn, px, py, pxy, pxx in parts:
        n += pn
        sum_x += px
        sum_y += py
        sum_xy += pxy
        sum_xx += pxx
    return n, sum_x, sum_y, sum_xy, sum_xx


def solve(sums: Sums) -> Tuple[float, float]:
    """Returns (intercept, slope) from aggregated sums."""
    n, sum_x, sum_y, sum_xy, sum_xx = sums
    if n < 2:
        raise ValueError("At least 2 samples are required")
    denom = n * sum_xx - sum_x * sum_x
    if denom == 0:
        raise ValueError("X has zero variance, slope is undefined")
    slope = (n * sum_xy - sum_x * sum_y) / denom
    intercept = (sum_y - slope * sum_x) / n
    return intercept, slope


def split_bounds(n: int, num_batches: int) -> List[Tuple[int, int]]:
    """Splits range(n) into num_batches contiguous, near-equal, non-empty slices."""
    num_batches = max(1, min(num_batches, n))
    return [
        (i * n // num_batches, (i + 1) * n // num_batches)
        for i in range(num_batches)
    ]
