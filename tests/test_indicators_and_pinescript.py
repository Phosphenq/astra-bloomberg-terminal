"""Unit tests for technical indicators, market structure detection, and Pine Script v6 compilation."""
from __future__ import annotations

import numpy as np
import pytest

from astraterm.data.crypto import get_crypto_candles
from astraterm.data.equities import get_equity_candles
from astraterm.quant.indicators import (
    atr,
    bollinger_bands,
    detect_chart_structure,
    ema,
    macd,
    rolling_vwap,
    rsi,
    sma,
)
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.pinescript import compile_astra_pinescript_v6
from astraterm.quant.risk import compute_full_risk_report


def test_sma_and_ema_basic_properties() -> None:
    vals = [10.0] * 30
    s = sma(vals, 10)
    e = ema(vals, 10)
    assert np.isnan(s[0])
    assert np.allclose(s[9:], 10.0)
    assert np.allclose(e, 10.0)


def test_rsi_bounds_monotonic_up_and_down() -> None:
    up = np.linspace(100.0, 200.0, 50)
    dn = np.linspace(200.0, 100.0, 50)
    r_up = rsi(up, 14)
    r_dn = rsi(dn, 14)
    assert np.all((r_up >= 0.0) & (r_up <= 100.0))
    assert r_up[-1] > 90.0
    assert r_dn[-1] < 10.0


def test_macd_components_align() -> None:
    vals = np.linspace(50.0, 90.0, 60) + np.sin(np.linspace(0, 8, 60))
    res = macd(vals)
    assert np.allclose(res["histogram"], res["macd"] - res["signal"])


def test_bollinger_bands_ordering() -> None:
    closes = [c["close"] for c in get_equity_candles("NVDA", offline=True)["candles"]]
    bb = bollinger_bands(closes, 20, 2.0)
    valid = ~np.isnan(bb["middle"])
    assert np.all(bb["upper"][valid] >= bb["middle"][valid])
    assert np.all(bb["middle"][valid] >= bb["lower"][valid])


def test_atr_and_vwap_positivity() -> None:
    candles = get_equity_candles("AAPL", offline=True)["candles"]
    h = [c["high"] for c in candles]
    l = [c["low"] for c in candles]
    c = [x["close"] for x in candles]
    v = [x["volume"] for x in candles]
    a = atr(h, l, c, 14)
    vw = rolling_vwap(h, l, c, v, 20)
    assert np.all(a > 0)
    assert np.all(vw > 0)
    assert min(l) <= vw[-1] <= max(h)


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "MSFT", "SPY", "BTCUSDT", "ETHUSDT"])
def test_detect_structure_and_compile_pinescript_v6(sym: str) -> None:
    candles = (
        get_crypto_candles(sym, offline=True)["candles"]
        if sym.endswith("USDT")
        else get_equity_candles(sym, offline=True)["candles"]
    )
    closes = [c["close"] for c in candles]
    struct = detect_chart_structure(candles)
    assert struct["support_zone"] <= struct["resistance_zone"]
    assert 0.0 <= struct["rsi_14"] <= 100.0
    assert struct["trend_bias"] in ("BULLISH", "BEARISH", "CONSOLIDATION")

    risk = compute_full_risk_report(closes, periods_per_year=365 if sym.endswith("USDT") else 252)
    mc = simulate_price_cone(closes, horizon_days=30, n_paths=300, seed=42)
    pine = compile_astra_pinescript_v6(sym, risk, mc, struct)

    assert pine.startswith("//@version=6")
    assert f'indicator("Astra Institutional Desk Overlay [{sym}]"' in pine
    assert "table.new(" in pine
    assert "ta.vwap(" in pine
    assert pine.count("(") == pine.count(")")
    assert pine.count("[") == pine.count("]")


def test_rsi_first_window_and_flat_market():
    assert rsi(list(range(15)), 14)[-1] == 100
    assert rsi(list(range(15, 0, -1)), 14)[-1] == 0
    assert rsi([100] * 30, 14)[-1] == 50
