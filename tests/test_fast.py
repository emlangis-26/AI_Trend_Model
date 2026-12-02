import numpy as np
import statsmodels.api as sm

from aibarra.fast import hac_ols, normal_p


def test_hac_matches_statsmodels():
    rng = np.random.default_rng(1)
    n, k, G = 120, 4, 3
    X = rng.normal(size=(n, k - 1))
    e = rng.normal(size=(n, G))
    e[1:] += 0.5 * e[:-1]                                    # autocorrelated errors
    Y = X @ rng.normal(size=(k - 1, G)) + e
    Z = np.column_stack([np.ones(n), X])
    B, se, _ = hac_ols(Z, Y, lags=5)
    for g in range(G):
        ref = sm.OLS(Y[:, g], Z).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
        assert np.allclose(B[:, g], ref.params)
        assert np.allclose(se[:, g], ref.bse, rtol=1e-10)
        assert np.allclose(normal_p(B[:, g] / se[:, g]), ref.pvalues)
