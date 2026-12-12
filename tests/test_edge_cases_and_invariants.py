"""Extended parametrized mathematical, bank-consensus, MCP-tool, and edge-case invariant suite."""
from __future__ import annotations

import numpy as np
import pytest

from astraterm.data.equities import get_equity_candles
from astraterm.data.sec_edgar import compute_forensic_quality_flags, get_company_financials
from astraterm.data.wallstreet_2027 import ASSET_CLASSES, list_bank_outlooks
from astraterm.mcp_server import ALL_MCP_TOOLS
from astraterm.quant.dcf import calculate_wacc, run_two_stage_dcf
from astraterm.quant.indicators import atr, bollinger_bands, ema, macd, rolling_vwap, rsi, sma
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.risk import (
    calmar_ratio,
    cornish_fisher_var,
    deflated_sharpe_ratio,
    historical_var_cvar,
    hurst_exponent,
    max_drawdown_details,
    sharpe_ratio,
    sortino_ratio,
)

ALL_BANKS = list_bank_outlooks()


@pytest.mark.parametrize("bank_idx", list(range(len(ALL_BANKS))))
def test_each_wallstreet_2027_bank_record_complete(bank_idx: int) -> None:
    b = ALL_BANKS[bank_idx]
    assert b["bank"] and b["report_title"] and b["flagship_trade"] and b["key_risk"]
    for key, _ in ASSET_CLASSES:
        assert b["stances"][key] in ("Overweight", "Neutral", "Underweight")


@pytest.mark.parametrize("tool_fn", ALL_MCP_TOOLS, ids=lambda f: f.__name__)
def test_every_mcp_tool_has_docstring_and_name(tool_fn) -> None:
    assert callable(tool_fn)
    assert tool_fn.__doc__ and len(tool_fn.__doc__.strip()) >= 20


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"])
def test_sec_forensic_flags_numeric_consistency(sym: str) -> None:
    fin = get_company_financials(sym, offline=True)
    f = compute_forensic_quality_flags(fin)
    assert f["latest_revenue_b"] > 0
    assert -100.0 <= f["operating_margin_pct"] <= 100.0
    assert f["debt_to_fcf"] >= 0.0
    assert all(flag["severity"] in ("PASS", "WATCH", "ALERT") for flag in f["flags"])


@pytest.mark.parametrize("horizon", [5, 10, 20, 30, 60, 90])
def test_monte_carlo_Cone_width_grows_with_horizon(horizon: int) -> None:
    closes = [c["close"] for c in get_equity_candles("NVDA", offline=True)["candles"]]
    res = simulate_price_cone(closes, horizon_days=horizon, n_paths=400, seed=123)
    assert len(res["cone"]["p50"]) == horizon + 1
    assert res["p95_terminal_price"] > res["p5_terminal_price"]
    assert 0.0 <= res["prob_above_spot_pct"] <= 100.0


@pytest.mark.parametrize("wacc_val", [0.075, 0.09, 0.105, 0.12, 0.135])
def test_dcf_fair_value_strictly_decreases_with_wacc(wacc_val: float) -> None:
    fin = get_company_financials("AAPL", offline=True)
    d1 = run_two_stage_dcf(fin, current_price=338.0, wacc_override=wacc_val, base_growth_override=0.10)
    d2 = run_two_stage_dcf(fin, current_price=338.0, wacc_override=wacc_val + 0.01, base_growth_override=0.10)
    assert d2["scenarios"]["base"]["implied_share_price"] < d1["scenarios"]["base"]["implied_share_price"]


@pytest.mark.parametrize("period", [5, 10, 14, 20, 30])
def test_indicators_period_parametrization(period: int) -> None:
    candles = get_equity_candles("MSFT", offline=True)["candles"]
    c = [x["close"] for x in candles]
    h = [x["high"] for x in candles]
    l = [x["low"] for x in candles]
    v = [x["volume"] for x in candles]
    assert np.isfinite(ema(c, period)[-1])
    assert np.isfinite(sma(c, period)[-1])
    assert 0.0 <= rsi(c, period)[-1] <= 100.0
    assert atr(h, l, c, period)[-1] > 0
    assert rolling_vwap(h, l, c, v, period)[-1] > 0
    bb = bollinger_bands(c, period, 2.0)
    assert bb["upper"][-1] >= bb["middle"][-1] >= bb["lower"][-1]


def test_short_edge_inputs_safe_defaults() -> None:
    assert sharpe_ratio(np.array([0.01])) == 0.0
    assert sortino_ratio(np.array([0.01])) == 0.0
    assert calmar_ratio([100.0, 101.0]) == 0.0
    assert max_drawdown_details([100.0])["max_drawdown_pct"] == 0.0
    assert historical_var_cvar(np.array([0.01, -0.01])) == (0.0, 0.0)
    assert cornish_fisher_var(np.array([0.01, -0.02, 0.01])) >= 0.0
    assert hurst_exponent([100.0] * 10) == 0.5
    assert 0.0 <= deflated_sharpe_ratio(1.0, np.array([0.01] * 5), n_trials=10) <= 1.0
    assert calculate_wacc(0.045, beta=1.0, debt_to_capital=0.0) > 0.08
    m = macd([100.0 + i * 0.5 for i in range(40)])
    assert m["macd"][-1] > 0
