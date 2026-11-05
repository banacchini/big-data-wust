from typing import List

import numpy as np

from lr import base


class LinearRegressionNumpy(base.LinearRegression):
    """Least squares solved with LAPACK via np.linalg.lstsq."""

    def fit(self, X: List[float], y: List[float]) -> base.LinearRegression:
        x = np.asarray(X, dtype=np.float64)
        y_arr = np.asarray(y, dtype=np.float64)
        if x.shape != y_arr.shape or x.ndim != 1:
            raise ValueError("X and y must be 1-D and have the same length")
        if x.size < 2:
            raise ValueError("At least 2 samples are required")

        A = np.column_stack((np.ones_like(x), x))
        coef, _, rank, _ = np.linalg.lstsq(A, y_arr, rcond=None)
        if rank < 2:
            raise ValueError("X has zero variance, slope is undefined")

        self._coef = (float(coef[0]), float(coef[1]))
        return self
