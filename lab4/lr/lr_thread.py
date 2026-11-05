import os
from concurrent.futures import ThreadPoolExecutor
from typing import List
from typing import Optional

from lr import base
from lr import sums


class LinearRegressionThreads(base.LinearRegression):
    """Batch-parallel regression: partial sums computed in worker threads."""

    def __init__(self, n_workers: Optional[int] = None):
        super().__init__()
        if n_workers is None:
            n_workers = os.cpu_count() or 1
        if n_workers < 1:
            raise ValueError("n_workers must be >= 1")
        self.n_workers = n_workers

    def fit(self, X: List[float], y: List[float]) -> base.LinearRegression:
        n = len(X)
        if n != len(y):
            raise ValueError("X and y must have the same length")
        if n < 2:
            raise ValueError("At least 2 samples are required")

        bounds = sums.split_bounds(n, self.n_workers)
        with ThreadPoolExecutor(max_workers=len(bounds)) as pool:
            futures = [
                pool.submit(sums.partial_sums, X[lo:hi], y[lo:hi])
                for lo, hi in bounds
            ]
            parts = [f.result() for f in futures]

        self._coef = sums.solve(sums.combine(parts))
        return self
