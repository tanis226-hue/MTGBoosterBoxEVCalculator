"""
Basic statistics helpers for EV reporting.
"""

import math
from typing import List, Tuple


def mean(xs: List[float]) -> float:
    """Arithmetic mean."""
    if not xs:
        return 0.0
    return sum(xs) / len(xs)


def stdev_sample(xs: List[float]) -> float:
    """Sample standard deviation (Bessel-corrected)."""
    n = len(xs)
    if n < 2:
        return 0.0
    m = mean(xs)
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    return math.sqrt(var)


def ci95_mean_normal(xs: List[float]) -> Tuple[float, float]:
    """
    95 % confidence interval for the mean using a normal approximation.

    Returns (lower, upper).  Accurate when n ≳ 30.
    """
    n = len(xs)
    if n == 0:
        return (float("nan"), float("nan"))
    m = mean(xs)
    s = stdev_sample(xs)
    half = 1.96 * (s / math.sqrt(n)) if n > 1 else 0.0
    return (m - half, m + half)
