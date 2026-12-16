from itertools import product

import numpy as np

from bench.recheck import interval


def test_discrete_bootstrap_against_enumeration():
    for values in [[2, 2, 2], [-2, 0, 1, 6], [2, 2, 2, 1, 1]]:
        all_means = np.array(
            [sum(s) * 1000 / (64 * len(s)) for s in product(values, repeat=len(values))]
        )
        want = np.quantile(all_means, [0.025, 0.975], method="inverted_cdf")
        np.testing.assert_allclose(interval(np.array(values), 1)["limits_ms"], want)
