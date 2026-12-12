"""Unit tests for all 6 zero-key data connectors (equities, crypto, SEC EDGAR, US Treasury, Polymarket, Wall St 2027)."""
from __future__ import annotations

import pytest

from astraterm.data.crypto import get_crypto_candles, get_crypto_orderbook_analytics
from astraterm.data.equities import (
    get_equity_candles,
    get_equity_quote,
    get_multi_asset_screener,
)
from astraterm.data.polymarket import get_macro_prediction_markets, scan_outcome_arbitrage
from astraterm.data.sec_edgar import (
    compute_forensic_quality_flags,
    get_company_financials,
    get_recent_filings,
)
from astraterm.data.treasury import get_yield_curve
from astraterm.data.wallstreet_2027 import (
    compute_2027_consensus_matrix,
    list_bank_outlooks,
)


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "SPY", "QQQ", "GLD", "TLT", "^VIX"])
def test_equity_snapshots_schema_and_quotes(sym: str) -> None:
    data = get_equity_candles(sym, offline=True)
    assert data["symbol"] == sym
    assert len(data["candles"]) >= 100
    assert data["source_mode"] == "offline_snapshot"
    q = get_equity_quote(sym, offline=True)
    assert q["price"] > 0
    assert q["fifty_two_week_high"] >= q["fifty_two_week_low"]


def test_equity_unknown_symbol_raises() -> None:
    with pytest.raises(KeyError):
        get_equity_candles("NONEXISTENT_TICKER_XYZ", offline=True)


def test_multi_asset_screener_offline() -> None:
    rows = get_multi_asset_screener(offline=True)
    assert len(rows) >= 12
    symbols = {r["symbol"] for r in rows}
    assert {"NVDA", "AAPL", "SPY", "BTCUSDT", "ETHUSDT"}.issubset(symbols)


@pytest.mark.parametrize("sym", ["BTCUSDT", "ETHUSDT", "SOLUSDT"])
def test_crypto_candles_and_orderbook_invariants(sym: str) -> None:
    c = get_crypto_candles(sym, offline=True)
    assert len(c["candles"]) >= 100
    ob = get_crypto_orderbook_analytics(sym, offline=True)
    assert ob["best_ask"] >= ob["best_bid"] > 0
    assert ob["best_bid"] <= ob["microprice"] <= ob["best_ask"]
    assert -1.0 <= ob["depth_imbalance"] <= 1.0
    assert ob["spread_bps"] >= 0.0
    assert ob["sweep_100k_buy_vwap"] >= ob["best_ask"]
    assert ob["sweep_100k_sell_vwap"] <= ob["best_bid"]


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"])
def test_sec_edgar_financials_filings_and_forensic_flags(sym: str) -> None:
    fin = get_company_financials(sym, offline=True)
    assert fin["annual_revenue"][-1]["val"] > 1e10
    assert fin["diluted_shares"] > 1e8
    filings = get_recent_filings(sym, limit=5, offline=True)
    assert len(filings) >= 3
    assert all(f["url"].startswith("https://www.sec.gov/Archives/edgar/") for f in filings)
    flags = compute_forensic_quality_flags(fin)
    assert 0.0 <= flags["quality_score_100"] <= 100.0
    assert len(flags["flags"]) == 3


def test_us_treasury_yield_curve_spreads_and_probit() -> None:
    yc = get_yield_curve(offline=True)
    assert len(yc["curve"]) >= 10
    expected_2s10s = round((yc["yield_10y"] - yc["yield_2y"]) * 100.0, 1)
    assert abs(yc["spread_2s10s_bps"] - expected_2s10s) <= 0.2
    assert yc["curve_regime"] in ("INVERTED", "FLAT", "NORMAL", "STEEP")
    assert 0.0 < yc["recession_prob_12m_pct"] < 100.0


def test_polymarket_offline_and_arbitrage_detector() -> None:
    poly = get_macro_prediction_markets(limit=10, offline=True)
    assert poly["count"] == 10
    assert all(0.0 <= m["yes_prob_pct"] <= 100.0 for m in poly["markets"])

    synthetic = [
        {"id": "1", "question": "Overround test", "prices": [0.62, 0.45]},
        {"id": "2", "question": "Fair test", "prices": [0.50, 0.50]},
        {"id": "3", "question": "Underround test", "prices": [0.42, 0.50]},
    ]
    alerts = scan_outcome_arbitrage(synthetic, fee_bps=50)
    assert len(alerts) == 2
    assert alerts[0]["id"] == "3" and alerts[0]["direction"] == "LONG_ALL_UNDERROUND"
    assert alerts[1]["id"] == "1" and alerts[1]["direction"] == "SHORT_ALL_OVERROUND"


def test_wallstreet_2027_consensus_18_banks() -> None:
    ws = compute_2027_consensus_matrix()
    assert ws["bank_count"] == 18
    assert len(ws["matrix"]) == 6
    for row in ws["matrix"]:
        assert row["overweight_count"] + row["neutral_count"] + row["underweight_count"] == 18
        total_pct = row["overweight_pct"] + row["neutral_pct"] + row["underweight_pct"]
        assert abs(total_pct - 100.0) <= 0.3

    ai_ow = list_bank_outlooks(asset_filter="ai", stance_filter="Overweight")
    assert len(ai_ow) >= 10


def test_sec_uses_diluted_shares_and_matched_periods(monkeypatch):
    end = "2026-01-25"
    facts = {}
    for tag, val in {
        "Revenues": 800, "NetCashProvidedByUsedInOperatingActivities": 100,
        "PaymentsToAcquirePropertyPlantAndEquipment": 20, "LongTermDebt": 10,
        "CashAndCashEquivalentsAtCarryingValue": 50, "CashCashEquivalentsAndShortTermInvestments": 80,
        "WeightedAverageNumberOfDilutedSharesOutstanding": 200, "CommonStockSharesOutstanding": 190,
    }.items():
        unit = "shares" if "Shares" in tag else "USD"
        row = dict(form="10-K", fp="FY", end=end, val=val)
        facts[tag] = {"units": {unit: [row]}}
    monkeypatch.setattr("astraterm.data.sec_edgar.cached_get_json",
                        lambda *a, **kw: {"facts": {"us-gaap": facts}})
    fin = get_company_financials("NVDA")
    assert (fin["diluted_shares"], fin["latest_cash"], fin["latest_fcf"]) == (200, 50, 80)
    facts["PaymentsToAcquirePropertyPlantAndEquipment"]["units"]["USD"][0]["end"] = "2025-01-26"
    assert get_company_financials("NVDA")["source_mode"] == "offline_snapshot"


def test_treasury_incomplete_curve_is_not_live(monkeypatch):
    monkeypatch.setattr("astraterm.data.treasury.cached_get_text", lambda *a, **kw: "Date,2 Yr\n01/02/2027,4.0")
    assert get_yield_curve()["source_mode"] == "offline_snapshot"


def test_polymarket_yes_need_not_be_first(monkeypatch):
    market = dict(question="Fed decision", outcomes=["No", "Yes"], outcomePrices=[0.2, 0.8])
    monkeypatch.setattr("astraterm.data.polymarket.cached_get_json", lambda *a, **kw: [market])
    assert get_macro_prediction_markets()["markets"][0]["yes_prob_pct"] == 80
