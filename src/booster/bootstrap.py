"""
Non-parametric bootstrap confidence interval for the mean.

More robust than the normal CI when the distribution is skewed
(common with EV distributions that have a few high-value pulls).
"""

import random
from typing import List, Tuple


def bootstrap_ci_mean(
    xs: List[float],
    iters: int = 2000,
    alpha: float = 0.05,
) -> Tuple[float, float]:
    """
    Percentile bootstrap CI for the mean.

    Parameters
    ----------
    xs : list of float
        Observed pack values.
    iters : int
        Number of bootstrap resamples.
    alpha : float
        Significance level (0.05 → 95 % CI).

    Returns
    -------
    (lower, upper)
    """
    n = len(xs)
    if n == 0:
        return (float("nan"), float("nan"))

    means: List[float] = []
    for _ in range(iters):
        sample = [xs[random.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)

    means.sort()
    lo_idx = int((alpha / 2) * iters)
    hi_idx = int((1 - alpha / 2) * iters)
    return means[lo_idx], means[min(hi_idx, iters - 1)]
