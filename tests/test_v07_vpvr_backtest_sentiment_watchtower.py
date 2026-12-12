"""Tests for v0.7.0 additions: Primary-source 2027 URLs, VPVR, lookahead-free backtest, sentiment, alerts, Pine v6."""
from __future__ import annotations

import copy
import json
import pathlib

import numpy as np
import pytest
from fastapi.testclient import TestClient

from astraterm.astra.persistent_watchtower import (
    AlertRule,
    AlertStore,
    evaluate_alerts,
    run_autonomous_watchtower,
)
from astraterm.data.crypto import get_crypto_candles
from astraterm.data.equities import get_equity_candles
from astraterm.data.sentiment_and_news import (
    get_fear_and_greed_index,
    get_market_news_wire,
)
from astraterm.data.wallstreet_2027 import compute_2027_consensus_matrix
from astraterm.quant.backtest import SUPPORTED_STRATEGIES, run_strategy_backtest
from astraterm.quant.indicators import (
    build_ai_agent_signal_packet,
    compute_volume_profile,
    detect_chart_structure,
    detect_supply_demand_zones,
    trend_ribbon,
)
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.pinescript import (
    compile_astra_pinescript_v6,
    validate_pinescript_v6_syntax,
)
from astraterm.quant.risk import compute_full_risk_report
from astraterm.web.app import create_app


def test_wallstreet_2027_all_18_have_primary_https_sources_and_targets() -> None:
    ws = compute_2027_consensus_matrix()
    assert ws["bank_count"] == 18
    assert ws["source_mode"] == "primary_source_cited"
    for b in ws["banks"]:
        assert b["source_url"].startswith("https://")
        assert len(b["report_title"]) >= 8
    sp = ws["target_dispersion"]["sp500_2027"]
    gd = ws["target_dispersion"]["gold_oz_usd_2027"]
    assert sorted(row["target"] for row in sp["by_bank"]) == [7800, 8200, 8200, 8200, 8700, 8700]
    assert sp["median"] == 8200
    assert {row["bank"]: row["target"] for row in gd["by_bank"]} == {
        "Deutsche Bank Chief Investment Office": 4500,
        "UBS Global Wealth Management": 5000,
    }
    assert gd["median"] == 4750


def test_volume_profile_conservation_and_value_area_ordering() -> None:
    candles = get_equity_candles("NVDA", offline=True)["candles"][-90:]
    vp = compute_volume_profile(candles, n_bins=24, value_area_pct=0.70)
    raw_vol = sum(float(c["volume"]) for c in candles)
    bin_vol = sum(float(b["volume"]) for b in vp["bins"])
    assert bin_vol == pytest.approx(raw_vol, rel=1e-6)
    assert vp["total_volume"] == pytest.approx(raw_vol, rel=1e-6)
    assert vp["val_price"] <= vp["poc_price"] <= vp["vah_price"]
    assert sum(1 for b in vp["bins"] if b["is_poc"]) == 1
    va_vol = sum(b["volume"] for b in vp["bins"] if b["in_value_area"])
    assert va_vol >= 0.70 * raw_vol - 1e-6


def test_supply_demand_zones_trend_ribbon_and_agent_packet() -> None:
    candles = get_equity_candles("NVDA", offline=True)["candles"]
    closes = np.array([c["close"] for c in candles], dtype=float)
    rib = trend_ribbon(closes)
    assert rib["ribbon_state"] in ("BULL_EXPANSION", "BEAR_EXPANSION", "COMPRESSION")
    zones = detect_supply_demand_zones(candles)
    assert zones["supply_zone"]["high"] > zones["supply_zone"]["low"]
    assert zones["demand_zone"]["high"] > zones["demand_zone"]["low"]
    assert zones["supply_zone"]["low"] > zones["demand_zone"]["low"]

    risk = compute_full_risk_report(closes)
    mc = simulate_price_cone(closes, horizon_days=30, n_paths=300, seed=42)
    pkt = build_ai_agent_signal_packet("NVDA", candles, risk, mc)
    assert len(pkt["conviction_checks"]) == 5
    assert 0 <= pkt["conviction_score"] <= 5
    assert pkt["risk_map"]["atr_stop_long"] < pkt["risk_map"]["entry_ref"] < pkt["risk_map"]["target_1_5r_long"] < pkt["risk_map"]["target_3r_long"]


@pytest.mark.parametrize("strategy", list(SUPPORTED_STRATEGIES))
def test_backtest_is_strictly_lookahead_free(strategy: str) -> None:
    candles = get_equity_candles("NVDA", offline=True)["candles"]
    cutoff = len(candles) - 30
    mutated = copy.deepcopy(candles)
    # Wildly distort future bars after cutoff — past equity curve up to cutoff must stay bit-identical
    for bar in mutated[cutoff:]:
        bar["open"] *= 3.5
        bar["high"] *= 3.8
        bar["low"] *= 3.2
        bar["close"] *= 3.6
        bar["volume"] *= 5.0

    r1 = run_strategy_backtest(candles, strategy=strategy, fee_bps=10.0, slippage_bps=5.0)
    r2 = run_strategy_backtest(mutated, strategy=strategy, fee_bps=10.0, slippage_bps=5.0)
    eq1 = [p["strategy_equity"] for p in r1["equity_curve"][:cutoff]]
    eq2 = [p["strategy_equity"] for p in r2["equity_curve"][:cutoff]]
    assert eq1 == eq2


def test_backtest_fees_and_slippage_monotonically_reduce_equity() -> None:
    candles = get_crypto_candles("BTCUSDT", offline=True)["candles"]
    low_cost = run_strategy_backtest(candles, strategy="trend_ribbon", fee_bps=0.0, slippage_bps=0.0, periods_per_year=365)
    high_cost = run_strategy_backtest(candles, strategy="trend_ribbon", fee_bps=35.0, slippage_bps=20.0, periods_per_year=365)
    assert low_cost["trade_count"] >= 1 or low_cost["open_position"]
    assert high_cost["ending_equity"] < low_cost["ending_equity"]
    assert high_cost["total_cost_drag_usd"] > 0.0


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "BTCUSDT"])
def test_pinescript_v6_compiler_and_static_validator(sym: str) -> None:
    candles = get_crypto_candles(sym, offline=True)["candles"] if sym.endswith("USDT") else get_equity_candles(sym, offline=True)["candles"]
    closes = np.array([c["close"] for c in candles], dtype=float)
    risk = compute_full_risk_report(closes, periods_per_year=365 if sym.endswith("USDT") else 252)
    mc = simulate_price_cone(closes, horizon_days=30, n_paths=200, seed=42)
    struct = detect_chart_structure(candles)
    vp = compute_volume_profile(candles[-90:], n_bins=24)
    zones = detect_supply_demand_zones(candles)
    code = compile_astra_pinescript_v6(sym, risk, mc, struct, volume_profile=vp, zones=zones)
    val = validate_pinescript_v6_syntax(code)
    assert val["valid"] is True, val["errors"]
    assert "box.new(" in code and "max_boxes_count" in code

    bad_v5 = '//@version=5\nstudy("Old")\nif bar_index\n    plot(close, transp=50)\n'
    bad_val = validate_pinescript_v6_syntax(bad_v5)
    assert bad_val["valid"] is False
    assert len(bad_val["errors"]) >= 3


def test_sentiment_news_and_offline_network_lock(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    def forbidden(*args, **kwargs):
        pytest.fail("Offline mode attempted network access")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.setenv("ASTRATERM_OFFLINE", "1")

    sent = get_fear_and_greed_index(offline=True)
    assert 0.0 <= sent["composite_score"] <= 100.0
    assert len(sent["factors"]) == 5
    assert sent["source_mode"] == "offline_snapshot"

    wire = get_market_news_wire("NVDA", limit=8, offline=True)
    assert wire["count"] >= 4
    assert any(it["sentiment_tag"] == "FILING" for it in wire["items"])

    app = create_app(force_offline=True, alert_store_path=tmp_path / "alerts.json")
    tc = TestClient(app)
    assert tc.get("/api/sentiment?offline=false").status_code == 200
    assert tc.get("/api/news/NVDA?offline=false").status_code == 200
    assert tc.get("/api/backtest/NVDA?strategy=trend_ribbon&offline=false").status_code == 200
    assert tc.get("/api/alerts?offline=false").status_code == 200


def test_alert_store_crud_and_autonomous_watchtower_jsonl(tmp_path: pathlib.Path) -> None:
    alerts_path = tmp_path / "alerts.json"
    log_path = tmp_path / "watchtower.jsonl"
    store = AlertStore(alerts_path)
    added = store.add_rule("NVDA", "price_above", 1.0, "Guaranteed trigger test")
    assert any(r.id == added.id for r in store.list_rules())

    evaluated = evaluate_alerts(store.list_rules(), offline=True)
    hit = [e for e in evaluated if e["id"] == added.id][0]
    assert hit["triggered"] is True and hit["status"] == "TRIGGERED"

    wt = run_autonomous_watchtower(
        symbols=["NVDA", "BTCUSDT"],
        interval_sec=0.0,
        max_cycles=1,
        alert_store=store,
        log_path=log_path,
        offline=True,
    )
    assert wt["cycles_run"] == 1
    assert wt["total_triggered"] >= 1
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["alerts_checked"] >= 1

    # Web API CRUD check
    app = create_app(force_offline=True, alert_store_path=tmp_path / "web_alerts.json")
    tc = TestClient(app)
    post_r = tc.post("/api/alerts", json={"symbol": "AAPL", "condition": "price_above", "threshold": 10.0, "note": "API test"})
    assert post_r.status_code == 200
    created_id = post_r.json()["created_id"]
    del_r = tc.delete(f"/api/alerts/{created_id}")
    assert del_r.status_code == 200 and del_r.json()["deleted"] is True


@pytest.mark.parametrize("moving,expected_cycles", [(True, 5), (False, 3)])
def test_watchtower_refreshes_quotes_once_per_cycle(monkeypatch, tmp_path, moving, expected_cycles):
    import io
    from astraterm.astra import persistent_watchtower as wt
    from astraterm.data import _http

    now = [1000.0]
    requests = []

    def feed(req, **kwargs):
        if "ticker/24hr" in req.full_url:
            requests.append(now[0])
            price = 100 + len(requests) if moving else 100
            data = dict(lastPrice=price, priceChangePercent=0, quoteVolume=10)
        elif "klines?" in req.full_url:
            data = [[i * 86400000, 100, 101, 99, 100, 10] for i in range(20)]
        else:
            pytest.fail(f"Unexpected request: {req.full_url}")
        return io.BytesIO(json.dumps(data).encode())

    def advance(seconds):
        now[0] += seconds

    monkeypatch.setattr(_http, "_CACHE", {})
    monkeypatch.setattr("time.monotonic", lambda: now[0])
    monkeypatch.setattr("time.sleep", advance)
    monkeypatch.setattr("urllib.request.urlopen", feed)
    monkeypatch.setattr(wt, "get_yield_curve", lambda **kw: {"spread_2s10s_bps": 0, "curve_regime": "FLAT"})
    store = AlertStore(tmp_path / "alerts.json")
    store.save_rules([])
    store.add_rule("BTCUSDT", "price_above", 99)
    result = run_autonomous_watchtower(["BTCUSDT"], interval_sec=60, max_cycles=5, alert_store=store)
    assert len(requests) == result["cycles_run"] == expected_cycles
    assert result["final_guard_status"]["allow_continue"] is moving
    for cycle in result["cycles"]:
        assert cycle["alerts_triggered"][0]["current_value"] == cycle["quotes"]["BTCUSDT"]["price"]


def _bars():
    return [dict(date=str(i), open=100, high=100, low=100, close=100, volume=10) for i in range(45)]


def test_closed_trade_matches_cash_after_both_fills(monkeypatch):
    signal = np.zeros(45)
    signal[0] = 1
    monkeypatch.setattr("astraterm.quant.backtest._generate_signals_no_lookahead", lambda *_: signal)
    result = run_strategy_backtest(_bars(), fee_bps=100, slippage_bps=100, initial_capital=10000)
    trade, = result["round_trips"]
    expected = 10000 / 1.01 / 101 * 99 * 0.99
    assert trade["entry_date"] == "1" and trade["exit_date"] == "2"
    assert trade["net_return_pct"] == result["net_return_pct"]
    assert result["ending_equity"] == round(expected, 2)
    assert result["total_cost_drag_usd"] == round(10000 - expected, 2)


def test_profit_factor_uses_dollar_pnl(monkeypatch):
    signal = np.zeros(45)
    signal[0] = 1
    monkeypatch.setattr("astraterm.quant.backtest._generate_signals_no_lookahead", lambda *_: signal)
    bars = _bars()
    bars[2]["open"] = 200
    assert run_strategy_backtest(bars, fee_bps=0, slippage_bps=0)["profit_factor"] is None
    signal[2] = 1
    bars[4]["open"] = 50
    result = run_strategy_backtest(bars, fee_bps=0, slippage_bps=0)
    assert result["profit_factor"] == 1
    assert result["net_return_pct"] == 0


@pytest.mark.parametrize("kwargs", [dict(fee_bps=10000), dict(slippage_bps=float("nan")),
                                    dict(initial_capital=float("inf")), dict(periods_per_year=0)])
def test_backtest_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        run_strategy_backtest(_bars(), **kwargs)


def test_volume_profile_flat_market_and_invalid_fraction():
    profile = compute_volume_profile(_bars())
    assert profile["poc_price"] == profile["vah_price"] == profile["val_price"] == 100
    with pytest.raises(ValueError):
        compute_volume_profile(_bars(), value_area_pct=1.1)


def test_no_volume_cannot_create_a_signal_or_pine_level():
    bars = _bars()
    for bar in bars:
        bar.update(volume=0, low=95, high=101)
    profile = compute_volume_profile(bars)
    assert profile["poc_price"] is None and not profile["bins"]
    assert not run_strategy_backtest(bars, strategy="poc_breakout")["open_position"]
    packet = build_ai_agent_signal_packet("TEST", bars, {}, {})
    assert packet["action_bias"] == "WAIT_NEUTRAL"
    assert not any(packet["conviction_checks"][i]["passed"] for i in [1, 2, 4])
    cone = dict(p5_terminal_price=90, median_terminal_price=100, p95_terminal_price=110)
    code = compile_astra_pinescript_v6("TEST", {}, cone, detect_chart_structure(bars), profile)
    assert "lnPoc := line.new" not in code
    assert "N/A" in code


def test_poc_first_complete_window_and_no_future_data():
    bars = _bars()
    bars[39].update(close=102, high=102)
    bars[40].update(open=102, high=104, close=104)
    result = run_strategy_backtest(bars, strategy="poc_breakout", fee_bps=0, slippage_bps=0)
    assert result["equity_curve"][40]["strategy_equity"] == round(100000 * 104 / 102, 2)


def test_rvol_is_compared_before_rounding():
    bars = _bars()
    bars[-1]["volume"] = 9.99
    packet = build_ai_agent_signal_packet("TEST", bars, {}, {})
    assert not packet["conviction_checks"][1]["passed"]


def test_live_sentiment_and_news_use_http_cache_and_label_partial_fallback(monkeypatch):
    import io
    from astraterm.data import _http, sentiment_and_news as wire, sec_edgar

    monkeypatch.setattr(_http, "_CACHE", {})
    calls = []

    def serve(req, **kwargs):
        calls.append(req.full_url)
        if req.full_url == wire.FNG_URL:
            return io.BytesIO(b'{"data":[{"value":"37"}]}')
        if req.full_url == wire.COINGECKO_GLOBAL_URL:
            return io.BytesIO(b'{"data":{"market_cap_percentage":{"btc":56.7}}}')
        if req.full_url.startswith("https://feeds.finance.yahoo.com/"):
            return io.BytesIO(b"<rss><channel><item><title>Profit beats</title></item></channel></rss>")
        pytest.fail(req.full_url)

    monkeypatch.setattr("urllib.request.urlopen", serve)
    monkeypatch.setattr(wire, "get_equity_candles", lambda s, **kw: {
        "candles": _bars(), "source_mode": "offline_snapshot" if s == "TLT" else "live"})
    monkeypatch.setattr(wire, "get_yield_curve", lambda **kw: {
        "source_mode": "live", "spread_2s10s_bps": 50, "recession_prob_12m_pct": 10})
    original = sec_edgar.get_company_financials
    monkeypatch.setattr(sec_edgar, "get_company_financials", lambda s, **kw: original(s, offline=True))
    mood = get_fear_and_greed_index()
    news = get_market_news_wire("NVDA")
    assert len(calls) == 3
    assert mood["crypto_fng"]["score"] == 37 and mood["btc_dominance_pct"] == 56.7
    assert mood["source_mode"] == "mixed" and mood["sources"]["tlt"] == "offline_snapshot"
    assert news["source_mode"] == "mixed" and news["items"][-1]["source_mode"] == "live"
    dates = [item["published"] for item in news["items"] if item["source"] == "SEC EDGAR"]
    assert dates == sorted(dates, reverse=True)
    assert get_market_news_wire("NVDA", limit=1)["source_mode"] == "offline_snapshot"
    assert len(calls) == 3


def test_headline_tokens_do_not_match_substrings_or_double_count():
    from astraterm.data.sentiment_and_news import _tag_headline
    assert _tag_headline("Executive committee meets") == "MACRO"
    assert _tag_headline("Growth beats warning on cuts") == "MACRO"
    assert _tag_headline("Earnings beats offset risk") == "MACRO"


def test_watchtower_respects_zero_cycles(tmp_path):
    store = AlertStore(tmp_path / "alerts.json")
    assert run_autonomous_watchtower(["NVDA"], max_cycles=0, alert_store=store, offline=True)["cycles_run"] == 0


def test_watchtower_does_not_sleep_past_deadline(monkeypatch, tmp_path):
    from astraterm.astra import persistent_watchtower as wt
    now = [wt.time.monotonic()]
    start = now[0]
    monkeypatch.setattr(wt.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(wt.time, "sleep", lambda delay: now.__setitem__(0, now[0] + delay))
    store = AlertStore(tmp_path / "alerts.json")
    result = run_autonomous_watchtower(["NVDA"], max_cycles=2, interval_sec=600,
                                       max_hours=1/3600, alert_store=store, offline=True)
    assert result["cycles_run"] == 1
    assert now[0] - start <= 1.01


def test_alert_update_survives_write_failure(monkeypatch, tmp_path):
    store = AlertStore(tmp_path / "alerts.json")
    store.save_rules([])
    def fail(*args):
        raise OSError("replace failed")
    monkeypatch.setattr(pathlib.Path, "replace", fail)
    with pytest.raises(OSError):
        store.add_rule("NVDA", "price_above", 120)
    assert store.list_rules() == []
    assert list(tmp_path.iterdir()) == [store.path]


@pytest.mark.parametrize("sym,cond,threshold", [(" ", "price_above", 1), ("NVDA", "rsi_above", 101),
                                                ("NVDA", "price_below", -1)])
def test_bad_alert_is_not_persisted(tmp_path, sym, cond, threshold):
    path = tmp_path / "alerts.json"
    tc = TestClient(create_app(force_offline=True, alert_store_path=path))
    response = tc.post("/api/alerts", json=dict(symbol=sym, condition=cond, threshold=threshold))
    assert response.status_code == 422 and not path.exists()


def test_backtest_provenance_cli_web_and_mcp(monkeypatch, tmp_path, capsys):
    from astraterm import cli, mcp_server
    monkeypatch.setenv("ASTRATERM_OFFLINE", "1")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: pytest.fail("Network in offline mode"))
    tc = TestClient(create_app(alert_store_path=tmp_path / "alerts.json"))
    for path in ["news/NVDA", "sentiment", "backtest/BTCUSDT"]:
        assert tc.get(f"/api/{path}?offline=false").json()["source_mode"] == "offline_snapshot"
    alert = dict(symbol="NVDA", condition="price_above", threshold=50)
    assert tc.post("/api/alerts?offline=false", json=alert).status_code == 200
    assert cli.main(["backtest", "NVDA", "--offline", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["source_mode"] == "offline_snapshot"
    for tool in (mcp_server.run_walkforward_backtest, mcp_server.get_ai_agent_signal_packet,
                 mcp_server.compute_volume_profile_and_zones, mcp_server.compile_tradingview_pinescript_v6):
        assert tool("NVDA", offline=True)["source_mode"] == "offline_snapshot"


def test_concurrent_alert_updates(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    store = AlertStore(tmp_path / "alerts.json")
    store.save_rules([])
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda i: store.add_rule("NVDA", "price_above", i), range(1, 21)))
    assert sorted(rule.threshold for rule in store.list_rules()) == list(range(1, 21))
