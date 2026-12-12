"""Integration tests for FastAPI Web Terminal endpoints, CLI subcommands, and all 24 MCP server tools."""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pytest
from fastapi.testclient import TestClient

from astraterm.cli import main as cli_main
from astraterm.mcp_server import ALL_MCP_TOOLS
from astraterm.mcp_server import (
    analyze_call_audio_cadence,
    check_strategy_deflated_sharpe,
    compile_tradingview_pinescript_v6,
    compute_risk_metrics,
    compute_volume_profile_and_zones,
    evaluate_watchtower_alerts,
    export_dcf_excel,
    generate_ic_research_memo,
    get_ai_agent_signal_packet,
    get_breaking_market_news,
    get_crypto_orderbook,
    get_historical_candles,
    get_market_fear_and_greed,
    get_market_snapshot,
    get_polymarket_macro_odds,
    get_sec_edgar_financials,
    get_sec_recent_filings,
    get_us_treasury_yield_curve,
    list_bloomberg_command_codes,
    query_wallstreet_2027_consensus,
    run_dcf_valuation,
    run_monte_carlo_cone,
    run_reverse_dcf,
    run_walkforward_backtest,
)
from astraterm.web.app import create_app

client = TestClient(create_app(force_offline=True))


# ── FastAPI Web Routes ──────────────────────────────────────────────────
def test_web_root_and_health() -> None:
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert "ASTRA TERMINAL" in r_root.text
    assert 'closedby="any"' in r_root.text

    r_h = client.get("/api/health")
    assert r_h.status_code == 200
    data = r_h.json()
    assert data["status"] == "ok"
    assert data["model"] == "gpt-6.3-astra"


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "MSFT", "SPY", "BTCUSDT", "ETHUSDT"])
def test_web_terminal_bundle_routes(sym: str) -> None:
    r = client.get(f"/api/terminal/{sym}")
    assert r.status_code == 200
    b = r.json()
    assert b["symbol"] == sym
    assert len(b["candles"]) >= 60
    assert "//@version=6" in b["pinescript_v6"]
    if sym in ("NVDA", "AAPL", "MSFT"):
        assert b["dcf"] is not None and b["sec"] is not None
    if sym.endswith("USDT"):
        assert b["orderbook"] is not None


def test_web_terminal_dcf_override_and_xlsx_download() -> None:
    r = client.get("/api/terminal/NVDA?wacc=0.11&growth=0.15&terminal_growth=0.025")
    assert r.status_code == 200
    assert r.json()["dcf"]["inputs"]["wacc_pct"] == 11.0

    rx = client.get("/api/dcf/NVDA/xlsx")
    assert rx.status_code == 200
    assert rx.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert len(rx.content) > 5000


def test_web_secondary_endpoints() -> None:
    assert client.get("/api/screener").json()["count"] >= 12
    assert client.get("/api/yield-curve").json()["yield_10y"] > 0
    assert client.get("/api/polymarket").json()["count"] >= 5
    assert client.get("/api/wallstreet-2027").json()["bank_count"] == 18
    assert client.get("/api/orderbook/BTCUSDT").json()["microprice"] > 0
    assert "//@version=6" in client.get("/api/pinescript/NVDA").json()["pinescript_v6"]
    assert "INVESTMENT COMMITTEE MEMO" in client.get("/api/memo/NVDA").json()["markdown"]
    assert client.get("/api/terminal/BADSYMBOL999").status_code == 404


# ── CLI Subcommands ─────────────────────────────────────────────────────
@pytest.mark.parametrize("argv", [
    ["quote", "NVDA", "--offline", "--json"],
    ["quote", "BTCUSDT", "--offline", "--json"],
    ["dcf", "AAPL", "--offline", "--json"],
    ["mc", "NVDA", "--days", "15", "--paths", "200", "--offline", "--json"],
    ["yield-curve", "--offline", "--json"],
    ["wallstreet", "--json"],
    ["memo", "MSFT", "--offline", "--json"],
    ["audio-check", "--json"],
    ["screener", "--offline", "--json"],
    ["polymarket", "--limit", "5", "--offline", "--json"],
    ["backtest", "NVDA", "--strategy", "trend_ribbon", "--offline", "--json"],
    ["sentiment", "--offline", "--json"],
    ["news", "NVDA", "--limit", "5", "--offline", "--json"],
    ["watch", "--symbols", "NVDA,BTCUSDT", "--cycles", "1", "--offline", "--json"],
])
def test_cli_json_subcommands(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(argv)
    assert rc == 0
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert parsed is not None


def test_cli_pine_and_xlsx_export(tmp_path: pathlib.Path) -> None:
    pine_file = tmp_path / "nvda.pine"
    assert cli_main(["pine", "NVDA", "--offline", "--out", str(pine_file)]) == 0
    assert "//@version=6" in pine_file.read_text(encoding="utf-8")

    xlsx_file = tmp_path / "nvda.xlsx"
    assert cli_main(["dcf", "NVDA", "--offline", "--xlsx", str(xlsx_file)]) == 0
    assert xlsx_file.exists() and xlsx_file.stat().st_size > 5000


# ── All 24 MCP Server Tools ─────────────────────────────────────────────
def test_mcp_tool_count_is_24() -> None:
    assert len(ALL_MCP_TOOLS) == 24


def test_all_24_mcp_tools_execute_cleanly(tmp_path: pathlib.Path) -> None:
    assert get_market_snapshot("NVDA", offline=True)["price"] > 0
    assert get_historical_candles("NVDA", limit=30, offline=True)["count"] == 30
    assert get_crypto_orderbook("BTCUSDT", offline=True)["spread_bps"] >= 0
    assert get_sec_edgar_financials("NVDA", offline=True)["forensic_flags"]["quality_score_100"] > 0
    assert len(get_sec_recent_filings("NVDA", limit=4, offline=True)) == 4
    assert run_dcf_valuation("NVDA", offline=True)["probability_weighted_price"] > 0
    assert run_reverse_dcf("NVDA", offline=True)["implied_5y_fcf_cagr_pct"] != 0
    ex = export_dcf_excel("NVDA", str(tmp_path / "mcp_nvda.xlsx"), offline=True)
    assert pathlib.Path(ex["xlsx_path"]).exists()
    assert run_monte_carlo_cone("NVDA", horizon_days=20, n_paths=200, offline=True)["median_terminal_price"] > 0
    assert compute_risk_metrics("NVDA", offline=True)["observations"] >= 100
    rng = np.random.default_rng(7)
    dsr_res = check_strategy_deflated_sharpe(list(rng.normal(0.001, 0.01, 200)), n_trials=20)
    assert "verdict" in dsr_res
    assert get_us_treasury_yield_curve(offline=True)["yield_10y"] > 0
    assert get_polymarket_macro_odds(limit=6, offline=True)["count"] == 6
    assert query_wallstreet_2027_consensus()["bank_count"] == 18
    pine_res = compile_tradingview_pinescript_v6("NVDA", offline=True)
    assert "//@version=6" in pine_res["pinescript_v6"]
    assert pine_res["validation"]["valid"] is True
    assert analyze_call_audio_cadence()["hesitation_count"] >= 2
    assert "INVESTMENT COMMITTEE MEMO" in generate_ic_research_memo("NVDA", offline=True)["markdown"]
    assert len(list_bloomberg_command_codes()) >= 14
    assert 0.0 <= get_market_fear_and_greed(offline=True)["composite_score"] <= 100.0
    assert get_breaking_market_news("NVDA", limit=5, offline=True)["count"] >= 3
    vpz = compute_volume_profile_and_zones("NVDA", offline=True)
    assert vpz["volume_profile"]["val_price"] <= vpz["volume_profile"]["poc_price"] <= vpz["volume_profile"]["vah_price"]
    assert 0 <= get_ai_agent_signal_packet("NVDA", offline=True)["conviction_score"] <= 5
    assert run_walkforward_backtest("NVDA", offline=True)["bars"] >= 100
    assert evaluate_watchtower_alerts("NVDA,BTCUSDT", offline=True)["alerts_checked"] >= 1


@pytest.mark.parametrize("path", ["/api/terminal/NVDA", "/api/dcf/NVDA/xlsx"])
def test_invalid_dcf_rates_are_client_errors(path):
    r = client.get(path, params={"wacc": 0.04, "terminal_growth": 0.05})
    assert r.status_code == 422
    assert "WACC" in r.json()["detail"]


def test_offline_lock_blocks_network_and_paid_memo(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Offline mode attempted network access")

    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    for app in (client, TestClient(create_app())):
        monkeypatch.setenv("ASTRATERM_OFFLINE", "1")
        assert app.get("/api/health?offline=false").json()["mode"] == "offline_snapshot"
        assert app.get("/api/memo/NVDA?offline=false").json()["source_mode"] == "offline_snapshot"


def test_concurrent_excel_downloads_keep_their_own_assumptions():
    from concurrent.futures import ThreadPoolExecutor
    from io import BytesIO

    from openpyxl import load_workbook

    def download(wacc):
        r = client.get("/api/dcf/NVDA/xlsx", params={"wacc": wacc})
        return load_workbook(BytesIO(r.content))["DCF_Model"]["B6"].value

    rates = [0.09, 0.10, 0.11, 0.12]
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(download, rates)) == pytest.approx(rates)
