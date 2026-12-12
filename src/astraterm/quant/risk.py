"""Institutional quantitative risk, fat-tail VaR/CVaR, Deflated Sharpe, Hurst & Kelly analytics."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.stats import kurtosis, norm, skew


def compute_return_series(closes: list[float] | np.ndarray) -> np.ndarray:
    arr = np.asarray(closes, dtype=float)
    if arr.size < 2:
        return np.array([], dtype=float)
    if arr.ndim != 1 or not np.isfinite(arr).all() or np.any(arr <= 0):
        raise ValueError("Expected finite, positive closing prices.")
    return np.diff(arr) / arr[:-1]


def sharpe_ratio(returns: np.ndarray, risk_free_annual: float = 0.045, periods_per_year: int = 252) -> float:
    r = np.asarray(returns, dtype=float)
    if r.size < 2:
        return 0.0
    rf_period = risk_free_annual / periods_per_year
    excess = r - rf_period
    std = float(np.std(excess, ddof=1))
    if std <= 1e-12:
        return 0.0
    return float((np.mean(excess) / std) * math.sqrt(periods_per_year))


def sortino_ratio(returns: np.ndarray, risk_free_annual: float = 0.045, periods_per_year: int = 252) -> float:
    r = np.asarray(returns, dtype=float)
    if r.size < 2:
        return 0.0
    rf_period = risk_free_annual / periods_per_year
    excess = r - rf_period
    downside = np.minimum(excess, 0.0)
    down_std = float(np.sqrt(np.mean(downside ** 2)))
    if down_std <= 1e-12:
        return 0.0
    return float((np.mean(excess) / down_std) * math.sqrt(periods_per_year))


def max_drawdown_details(closes: list[float] | np.ndarray) -> dict[str, Any]:
    arr = np.asarray(closes, dtype=float)
    if arr.size < 2:
        return {"max_drawdown_pct": 0.0, "peak_idx": 0, "trough_idx": 0, "max_days_underwater": 0}
    running_max = np.maximum.accumulate(arr)
    dd = (arr / running_max) - 1.0
    trough_idx = int(np.argmin(dd))
    peak_idx = int(np.argmax(arr[: trough_idx + 1])) if trough_idx > 0 else 0

    underwater = 0
    max_uw = 0
    for val in dd:
        if val < 0:
            underwater += 1
            max_uw = max(max_uw, underwater)
        else:
            underwater = 0

    return {
        "max_drawdown_pct": round(float(dd[trough_idx] * 100.0), 2),
        "peak_idx": peak_idx,
        "trough_idx": trough_idx,
        "max_days_underwater": max_uw,
    }


def calmar_ratio(closes: list[float] | np.ndarray, periods_per_year: int = 252) -> float:
    arr = np.asarray(closes, dtype=float)
    if arr.size < 5 or arr[0] <= 0:
        return 0.0
    years = max((arr.size - 1) / periods_per_year, 1e-3)
    cagr = (arr[-1] / arr[0]) ** (1.0 / years) - 1.0
    mdd = abs(max_drawdown_details(arr)["max_drawdown_pct"]) / 100.0
    if mdd <= 1e-6:
        return 0.0
    return float(cagr / mdd)


def historical_var_cvar(returns: np.ndarray, alpha: float = 0.95) -> tuple[float, float]:
    """Return 1-period positive loss magnitudes (VaR, CVaR/Expected Shortfall) at confidence alpha."""
    r = np.asarray(returns, dtype=float)
    if r.size < 5:
        return (0.0, 0.0)
    q = float(np.percentile(r, (1.0 - alpha) * 100.0))
    tail = r[r <= q]
    var_loss = max(0.0, -q)
    cvar_loss = max(var_loss, float(-np.mean(tail))) if tail.size > 0 else var_loss
    return (var_loss, cvar_loss)


def cornish_fisher_var(returns: np.ndarray, alpha: float = 0.95) -> float:
    """Skewness- and kurtosis-adjusted Cornish-Fisher Value-at-Risk (1-period loss magnitude)."""
    r = np.asarray(returns, dtype=float)
    if r.size < 10:
        return historical_var_cvar(r, alpha)[0]
    mu = float(np.mean(r))
    sigma = float(np.std(r, ddof=1))
    if sigma <= 1e-12:
        return max(0.0, -mu)
    s = float(skew(r, bias=False))
    k = float(kurtosis(r, fisher=True, bias=False))
    z = float(norm.ppf(1.0 - alpha))  # negative
    z_cf = z + (1.0 / 6.0) * (z ** 2 - 1.0) * s + (1.0 / 24.0) * (z ** 3 - 3.0 * z) * k - (1.0 / 36.0) * (2.0 * z ** 3 - 5.0 * z) * (s ** 2)
    return max(0.0, -(mu + z_cf * sigma))


def probabilistic_sharpe_ratio(
    observed_sr_annual: float,
    returns: np.ndarray,
    benchmark_sr_annual: float = 0.0,
    periods_per_year: int = 252,
) -> float:
    """Bailey & Lopez de Prado (2012) Probabilistic Sharpe Ratio (PSR) accounting for skew & kurtosis."""
    r = np.asarray(returns, dtype=float)
    n = r.size
    if n < 10 or np.std(r) <= 1e-12:
        return 0.5
    sr = observed_sr_annual / math.sqrt(periods_per_year)
    sr0 = benchmark_sr_annual / math.sqrt(periods_per_year)
    g3 = float(skew(r, bias=False))
    g4 = float(kurtosis(r, fisher=False, bias=False))  # Pearson kurtosis (normal = 3)
    denom_sq = max(1e-9, 1.0 - g3 * sr + ((g4 - 1.0) / 4.0) * (sr ** 2))
    z = ((sr - sr0) * math.sqrt(n - 1)) / math.sqrt(denom_sq)
    return float(norm.cdf(z))


def deflated_sharpe_ratio(
    observed_sr_annual: float,
    returns: np.ndarray,
    n_trials: int = 20,
    periods_per_year: int = 252,
) -> float:
    """Bailey & Lopez de Prado (2014) Deflated Sharpe Ratio correcting for multiple backtest trials."""
    if n_trials <= 1:
        return probabilistic_sharpe_ratio(observed_sr_annual, returns, 0.0, periods_per_year)
    r = np.asarray(returns, dtype=float)
    n = max(r.size, 10)
    euler_gamma = 0.5772156649
    # Expected max Sharpe across n_trials independent zero-edge strategies
    sr_var = 1.0 / max(n - 1, 1)
    z1 = float(norm.ppf(1.0 - 1.0 / n_trials))
    z2 = float(norm.ppf(1.0 - 1.0 / (n_trials * math.e)))
    expected_max_sr_period = math.sqrt(sr_var) * ((1.0 - euler_gamma) * z1 + euler_gamma * z2)
    expected_max_sr_annual = expected_max_sr_period * math.sqrt(periods_per_year)
    return probabilistic_sharpe_ratio(observed_sr_annual, returns, expected_max_sr_annual, periods_per_year)


def hurst_exponent(closes: list[float] | np.ndarray) -> float:
    """Estimate Hurst exponent via multi-lag RMS displacement scaling (>0.55 trend, <0.45 mean-revert)."""
    arr = np.asarray(closes, dtype=float)
    if arr.size < 30 or np.ptp(arr) == 0:
        return 0.5
    log_p = np.log(arr)
    max_lag = min(20, arr.size // 4)
    lags = np.arange(2, max(4, max_lag))
    tau = [float(np.sqrt(np.mean((log_p[lag:] - log_p[:-lag]) ** 2))) for lag in lags]
    tau_arr = np.maximum(np.asarray(tau), 1e-12)
    poly = np.polyfit(np.log(lags), np.log(tau_arr), 1)
    return float(max(0.05, min(0.95, poly[0])))


def fractional_kelly(
    win_prob: float,
    payoff_ratio: float,
    fraction: float = 0.25,
    max_cap: float = 0.10,
) -> float:
    """Compute capped fractional Kelly bet size: f* = fraction * (p - (1-p)/b), capped at [0, max_cap]."""
    if payoff_ratio <= 0 or not (0.0 <= win_prob <= 1.0):
        return 0.0
    full_kelly = win_prob - ((1.0 - win_prob) / payoff_ratio)
    if full_kelly <= 0:
        return 0.0
    return round(float(min(max_cap, full_kelly * fraction)), 4)


def compute_full_risk_report(
    closes: list[float] | np.ndarray,
    periods_per_year: int = 252,
    n_trials: int = 20,
) -> dict[str, Any]:
    """Compute a complete institutional risk & statistical significance dossier for an asset."""
    arr = np.asarray(closes, dtype=float)
    rets = compute_return_series(arr)
    sr = sharpe_ratio(rets, periods_per_year=periods_per_year)
    so = sortino_ratio(rets, periods_per_year=periods_per_year)
    ca = calmar_ratio(arr, periods_per_year=periods_per_year)
    dd = max_drawdown_details(arr)
    var95, cvar95 = historical_var_cvar(rets, 0.95)
    var99, cvar99 = historical_var_cvar(rets, 0.99)
    cf_var95 = cornish_fisher_var(rets, 0.95)
    psr = probabilistic_sharpe_ratio(sr, rets, 0.0, periods_per_year)
    dsr = deflated_sharpe_ratio(sr, rets, n_trials=n_trials, periods_per_year=periods_per_year)
    h = hurst_exponent(arr)

    wins = rets[rets > 0]
    losses = rets[rets < 0]
    win_rate = float(wins.size / max(rets.size, 1))
    payoff = float(np.mean(wins) / abs(np.mean(losses))) if (wins.size > 0 and losses.size > 0) else 1.0
    kelly_qtr = fractional_kelly(win_rate, payoff, fraction=0.25, max_cap=0.10)

    if h > 0.56:
        regime = "TRENDING (MOMENTUM)"
    elif h < 0.44:
        regime = "MEAN-REVERTING"
    else:
        regime = "RANDOM WALK / MIXED"

    return {
        "observations": int(rets.size),
        "annualized_vol_pct": round(float(np.std(rets, ddof=1) * math.sqrt(periods_per_year) * 100.0), 2) if rets.size > 1 else 0.0,
        "sharpe_ratio": round(sr, 3),
        "sortino_ratio": round(so, 3),
        "calmar_ratio": round(ca, 3),
        "max_drawdown_pct": dd["max_drawdown_pct"],
        "max_days_underwater": dd["max_days_underwater"],
        "var_95_pct": round(var95 * 100.0, 2),
        "cvar_95_pct": round(cvar95 * 100.0, 2),
        "var_99_pct": round(var99 * 100.0, 2),
        "cvar_99_pct": round(cvar99 * 100.0, 2),
        "cornish_fisher_var_95_pct": round(cf_var95 * 100.0, 2),
        "probabilistic_sharpe_prob": round(psr, 4),
        "deflated_sharpe_prob": round(dsr, 4),
        "deflated_sharpe_trials": n_trials,
        "hurst_exponent": round(h, 3),
        "regime": regime,
        "quarter_kelly_size_pct": round(kelly_qtr * 100.0, 2),
    }
