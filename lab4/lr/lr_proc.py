import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from typing import List
from typing import Optional

from lr import base
from lr import sums


def _get_context():
    # "fork" keeps behaviour identical across Python versions (3.14 changes
    # the default to "forkserver") and avoids re-importing modules in workers.
    if "fork" in multiprocessing.get_all_start_methods():
        return multiprocessing.get_context("fork")
    return multiprocessing.get_context()


class LinearRegressionProcess(base.LinearRegression):
    """Batch-parallel regression: partial sums computed in worker processes.

    The pool is created inside fit(), so process start-up and pickling of
    batches are part of the measured time.
    """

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
        with ProcessPoolExecutor(
            max_workers=len(bounds), mp_context=_get_context()
        ) as pool:
            futures = [
                pool.submit(sums.partial_sums, X[lo:hi], y[lo:hi])
                for lo, hi in bounds
            ]
            parts = [f.result() for f in futures]

        self._coef = sums.solve(sums.combine(parts))
        return self
