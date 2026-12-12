"""Fat-tail Student-t and GBM Monte Carlo probability cone simulation engine."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.stats import kurtosis


def simulate_price_cone(
    closes: list[float] | np.ndarray,
    horizon_days: int = 30,
    n_paths: int = 1000,
    model: str = "student_t",
    seed: int = 42,
) -> dict[str, Any]:
    """Simulate fat-tail Student-t or Gaussian GBM price paths and return daily quantile cones."""
    arr = np.asarray(closes, dtype=float)
    if model not in ("gbm", "student_t"):
        raise ValueError("model must be gbm or student_t.")
    if arr.ndim != 1 or not np.isfinite(arr).all() or np.any(arr <= 0):
        raise ValueError("Expected finite, positive closing prices.")
    if arr.size < 10:
        raise ValueError("Need at least 10 closing prices to calibrate Monte Carlo simulation.")
    if horizon_days < 1 or n_paths < 50:
        raise ValueError("horizon_days must be >= 1 and n_paths must be >= 50.")

    log_rets = np.diff(np.log(arr))
    mu = float(np.mean(log_rets))
    sigma = float(np.std(log_rets, ddof=1))

    # Calibrate Student-t degrees of freedom from excess kurtosis (excess_k = 6 / (df - 4))
    ex_kurt = float(kurtosis(log_rets, fisher=True, bias=False)) if sigma > 1e-12 else 0.0
    if ex_kurt > 0.25:
        df = 4.0 + (6.0 / ex_kurt)
    else:
        df = 30.0
    df = float(max(3.5, min(30.0, df)))

    rng = np.random.default_rng(seed)
    if model == "student_t":
        raw_shocks = rng.standard_t(df=df, size=(n_paths, horizon_days))
        # Normalize Student-t variance df/(df-2) to unit variance before scaling by sigma
        scale_norm = math.sqrt((df - 2.0) / df)
        shocks = raw_shocks * scale_norm
    else:
        shocks = rng.standard_normal(size=(n_paths, horizon_days))

    # mu already estimates the mean log increment, including the volatility adjustment.
    step_returns = mu + sigma * shocks
    cum_returns = np.cumsum(step_returns, axis=1)
    spot = float(arr[-1])
    paths = spot * np.exp(cum_returns)

    # Prepend day-0 spot so cone aligns smoothly with last candle
    spot_col = np.full((n_paths, 1), spot)
    full_paths = np.concatenate([spot_col, paths], axis=1)

    quantiles = [5, 10, 25, 50, 75, 90, 95]
    q_vals = np.percentile(full_paths, quantiles, axis=0)
    cone = {f"p{q}": [round(float(x), 4) for x in q_vals[i]] for i, q in enumerate(quantiles)}

    terminal = paths[:, -1]
    return {
        "spot_price": round(spot, 4),
        "horizon_days": horizon_days,
        "n_paths": n_paths,
        "model": model,
        "calibrated_daily_drift_bps": round(mu * 10_000.0, 2),
        "calibrated_daily_vol_pct": round(sigma * 100.0, 3),
        "calibrated_student_t_df": round(df, 2),
        "expected_terminal_price": round(float(np.mean(terminal)), 4),
        "median_terminal_price": round(float(np.median(terminal)), 4),
        "p5_terminal_price": round(float(np.percentile(terminal, 5)), 4),
        "p95_terminal_price": round(float(np.percentile(terminal, 95)), 4),
        "prob_above_spot_pct": round(float(np.mean(terminal > spot) * 100.0), 1),
        "prob_up_10pct": round(float(np.mean(terminal >= spot * 1.10) * 100.0), 1),
        "prob_down_10pct": round(float(np.mean(terminal <= spot * 0.90) * 100.0), 1),
        "cone": cone,
    }
