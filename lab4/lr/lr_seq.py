from typing import List

from lr import base


class LinearRegressionSequential(base.LinearRegression):
    """Reference implementation: pure Python, single pass, no external libs."""

    def fit(self, X: List[float], y: List[float]) -> base.LinearRegression:
        n = len(X)
        if n != len(y):
            raise ValueError("X and y must have the same length")
        if n < 2:
            raise ValueError("At least 2 samples are required")

        sum_x = sum_y = sum_xy = sum_xx = 0.0
        for xi, yi in zip(X, y):
            sum_x += xi
            sum_y += yi
            sum_xy += xi * yi
            sum_xx += xi * xi

        denom = n * sum_xx - sum_x * sum_x
        if denom == 0:
            raise ValueError("X has zero variance, slope is undefined")

        slope = (n * sum_xy - sum_x * sum_y) / denom
        intercept = (sum_y - slope * sum_x) / n
        self._coef = (intercept, slope)
        return self
