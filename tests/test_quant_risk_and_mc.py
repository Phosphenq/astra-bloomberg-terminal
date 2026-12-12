"""Unit tests for fat-tail risk analytics, VaR/CVaR, Deflated Sharpe, Hurst, Kelly & Student-t Monte Carlo."""
from __future__ import annotations

import numpy as np
import pytest

from astraterm.data.equities import get_equity_candles
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.risk import (
    calmar_ratio,
    compute_full_risk_report,
    compute_return_series,
    cornish_fisher_var,
    deflated_sharpe_ratio,
    fractional_kelly,
    historical_var_cvar,
    hurst_exponent,
    max_drawdown_details,
    probabilistic_sharpe_ratio,
    sharpe_ratio,
    sortino_ratio,
)


def test_compute_return_series_basic() -> None:
    rets = compute_return_series([100.0, 110.0, 99.0])
    assert np.allclose(rets, [0.10, -0.10], atol=1e-9)


def test_sharpe_and_sortino_positive_on_uptrend() -> None:
    rng = np.random.default_rng(7)
    rets = rng.normal(0.003, 0.008, size=500)
    assert sharpe_ratio(rets) > 1.0
    assert sortino_ratio(rets) > 1.0


def test_max_drawdown_exact_value() -> None:
    closes = [100.0, 120.0, 90.0, 60.0, 110.0, 125.0]
    dd = max_drawdown_details(closes)
    assert dd["max_drawdown_pct"] == -50.0
    assert dd["peak_idx"] == 1
    assert dd["trough_idx"] == 3
    assert dd["max_days_underwater"] == 3


def test_calmar_positive_for_growing_series() -> None:
    closes = np.linspace(100.0, 160.0, 252) + np.sin(np.linspace(0, 20, 252)) * 5.0
    assert calmar_ratio(closes) > 0.5


@pytest.mark.parametrize("alpha", [0.90, 0.95, 0.99])
def test_cvar_always_geq_var(alpha: float) -> None:
    rng = np.random.default_rng(123)
    rets = rng.standard_t(df=4, size=500) * 0.02
    var_l, cvar_l = historical_var_cvar(rets, alpha=alpha)
    assert var_l > 0
    assert cvar_l >= var_l


def test_cornish_fisher_var_penalizes_negative_skew_fat_tails() -> None:
    rng = np.random.default_rng(42)
    normal_rets = rng.normal(0.0, 0.015, size=1000)
    # Inject left-tail crash shocks
    crash_rets = normal_rets.copy()
    crash_rets[:20] = -0.09
    assert cornish_fisher_var(crash_rets, 0.95) > cornish_fisher_var(normal_rets, 0.95)


def test_deflated_sharpe_decreases_as_trials_increase() -> None:
    rng = np.random.default_rng(11)
    rets = rng.normal(0.0007, 0.012, size=252)
    sr = sharpe_ratio(rets)
    dsr_1 = deflated_sharpe_ratio(sr, rets, n_trials=1)
    dsr_10 = deflated_sharpe_ratio(sr, rets, n_trials=10)
    dsr_100 = deflated_sharpe_ratio(sr, rets, n_trials=100)
    assert 0.0 <= dsr_100 <= dsr_10 <= dsr_1 <= 1.0
    assert dsr_1 > dsr_100


def test_probabilistic_sharpe_bounds() -> None:
    rng = np.random.default_rng(9)
    rets = rng.normal(0.001, 0.01, size=200)
    psr = probabilistic_sharpe_ratio(sharpe_ratio(rets), rets)
    assert 0.5 < psr <= 1.0


def test_hurst_exponent_distinguishes_trend_vs_mean_reversion() -> None:
    t = np.arange(300, dtype=float)
    trending = 100.0 * np.exp(0.005 * t + np.cumsum(np.full(300, 0.001)))
    oscillating = 100.0 + 4.0 * np.sin(t * 0.9)
    assert hurst_exponent(trending) > 0.65
    assert hurst_exponent(oscillating) < 0.45


@pytest.mark.parametrize("win_p,payoff,expected_zero", [
    (0.40, 1.0, True),
    (0.50, 1.0, True),
    (0.55, 1.0, False),
    (0.65, 2.0, False),
    (0.95, 5.0, False),
])
def test_fractional_kelly_bounds_and_cap(win_p: float, payoff: float, expected_zero: bool) -> None:
    k = fractional_kelly(win_p, payoff, fraction=0.25, max_cap=0.10)
    if expected_zero:
        assert k == 0.0
    else:
        assert 0.0 < k <= 0.10


@pytest.mark.parametrize("model", ["student_t", "gbm"])
def test_monte_carlo_quantile_ordering_and_reproducibility(model: str) -> None:
    closes = [c["close"] for c in get_equity_candles("NVDA", offline=True)["candles"]]
    r1 = simulate_price_cone(closes, horizon_days=30, n_paths=500, model=model, seed=99)
    r2 = simulate_price_cone(closes, horizon_days=30, n_paths=500, model=model, seed=99)
    assert r1["median_terminal_price"] == r2["median_terminal_price"]
    assert r1["p5_terminal_price"] < r1["median_terminal_price"] < r1["p95_terminal_price"]
    assert len(r1["cone"]["p50"]) == 31
    for i in range(1, 31):
        assert r1["cone"]["p5"][i] <= r1["cone"]["p25"][i] <= r1["cone"]["p50"][i] <= r1["cone"]["p75"][i] <= r1["cone"]["p95"][i]


def test_monte_carlo_validation_errors() -> None:
    with pytest.raises(ValueError):
        simulate_price_cone([100.0, 101.0, 102.0])
    with pytest.raises(ValueError):
        simulate_price_cone(list(range(100, 130)), horizon_days=0)


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "SPY", "GLD", "TLT"])
def test_full_risk_report_all_fields_valid(sym: str) -> None:
    closes = [c["close"] for c in get_equity_candles(sym, offline=True)["candles"]]
    rep = compute_full_risk_report(closes)
    assert rep["observations"] >= 100
    assert rep["annualized_vol_pct"] > 0
    assert rep["cvar_95_pct"] >= rep["var_95_pct"]
    assert 0.0 <= rep["deflated_sharpe_prob"] <= 1.0
    assert 0.0 <= rep["quarter_kelly_size_pct"] <= 10.0


def test_gbm_log_drift_is_applied_once():
    prices = [110, 90] * 5 + [110]
    result = simulate_price_cone(prices, 1, 10000, "gbm", seed=42)
    assert result["median_terminal_price"] == pytest.approx(110, abs=0.8)
    assert simulate_price_cone([100] * 20)["p95_terminal_price"] == 100
    with pytest.raises(ValueError):
        simulate_price_cone([100] * 20 + [0])


def test_sortino_includes_zero_shortfalls():
    assert sortino_ratio(np.array([-0.01, 0.03]), 0, 1) == pytest.approx(np.sqrt(2))
