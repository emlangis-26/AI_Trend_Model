"""Vectorized OLS with Newey-West (HAC) standard errors for many dependent variables.

Matches statsmodels `OLS(...).fit(cov_type="HAC", cov_kwds={"maxlags": L})` with its
defaults (Bartlett kernel, no small-sample correction, normal p-values).
tests/test_fast.py checks the match.
"""
from __future__ import annotations

import numpy as np
from scipy import stats


def hac_ols(Z: np.ndarray, Y: np.ndarray, lags: int):
    """Z: n x k regressors (include the constant). Y: n x G.
    Returns beta (k x G), se (k x G), residuals (n x G)."""
    n, k = Z.shape
    ZtZ_inv = np.linalg.inv(Z.T @ Z)
    B = ZtZ_inv @ Z.T @ Y
    E = Y - Z @ B
    U = Z[:, :, None] * E[:, None, :]                     # n x k x G scores
    S = np.einsum("tkg,tjg->kjg", U, U)
    for l in range(1, lags + 1):
        w = 1 - l / (lags + 1)
        G_l = np.einsum("tkg,tjg->kjg", U[l:], U[:-l])
        S += w * (G_l + G_l.transpose(1, 0, 2))
    V = np.einsum("ik,kjg,jl->ilg", ZtZ_inv, S, ZtZ_inv)
    se = np.sqrt(np.einsum("iig->ig", V))
    return B, se, E


def normal_p(t: np.ndarray) -> np.ndarray:
    return 2 * stats.norm.sf(np.abs(t))


def orthogonalize(Xc: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Residual of b (n or n x m) on Xc (with constant)."""
    return b - Xc @ np.linalg.lstsq(Xc, b, rcond=None)[0]
