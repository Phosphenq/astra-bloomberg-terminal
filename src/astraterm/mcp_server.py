"""Model Context Protocol (MCP) server exposing 24 institutional financial tools to Codex, Claude Code & Cursor."""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import numpy as np
from mcp.server.fastmcp import FastMCP

from astraterm.astra.audio_forensics import analyze_audio_wav
from astraterm.astra.memo_engine import generate_ic_memo
from astraterm.astra.persistent_watchtower import AlertStore, run_watchtower_cycle
from astraterm.data._http import SAMPLE_DIR
from astraterm.data.crypto import get_crypto_candles, get_crypto_orderbook_analytics
from astraterm.data.equities import (
    get_equity_candles,
    get_equity_quote,
    get_multi_asset_screener,
)
from astraterm.data.polymarket import get_macro_prediction_markets
from astraterm.data.sec_edgar import (
    compute_forensic_quality_flags,
    get_company_financials,
    get_recent_filings,
)
from astraterm.data.sentiment_and_news import (
    get_fear_and_greed_index,
    get_market_news_wire,
)
from astraterm.data.treasury import get_yield_curve
from astraterm.data.wallstreet_2027 import compute_2027_consensus_matrix
from astraterm.quant.backtest import run_strategy_backtest
from astraterm.quant.dcf import realized_cagr, run_two_stage_dcf, solve_reverse_dcf
from astraterm.quant.excel_export import export_dcf_workbook
from astraterm.quant.indicators import (
    build_ai_agent_signal_packet,
    compute_volume_profile,
    detect_chart_structure,
    detect_supply_demand_zones,
)
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.pinescript import (
    compile_astra_pinescript_v6,
    validate_pinescript_v6_syntax,
)
from astraterm.quant.risk import (
    compute_full_risk_report,
    deflated_sharpe_ratio,
    sharpe_ratio,
)

mcp = FastMCP("astra-bloomberg-terminal")

BLOOMBERG_CODES = [
    {"code": "DES", "name": "Security Description, VPVR Volume Profile & Risk Dossier", "cli": "astraterm quote NVDA"},
    {"code": "GP", "name": "Candlestick Chart, Trend Ribbon, Supply/Demand & 30D MC Cone", "cli": "astraterm mc NVDA"},
    {"code": "FA", "name": "Audited SEC EDGAR XBRL Financials & Forensic Flags", "cli": "astraterm dcf NVDA"},
    {"code": "DCF", "name": "2-Stage DCF, Reverse-DCF & Live Formula .xlsx Model", "cli": "astraterm dcf NVDA --xlsx nvda.xlsx"},
    {"code": "BT", "name": "Lookahead-Free Walk-Forward Backtest (Fees & Slippage)", "cli": "astraterm backtest NVDA"},
    {"code": "SENT", "name": "Cross-Asset Fear & Greed Index, VIX & BTC Dominance", "cli": "astraterm sentiment"},
    {"code": "NEWS", "name": "Live Yahoo Finance RSS & SEC EDGAR Breaking Wire", "cli": "astraterm news NVDA"},
    {"code": "WATCH", "name": "Local Watchtower Alert Evaluator & Foreground Polling", "cli": "astraterm watch --symbols NVDA,BTCUSDT"},
    {"code": "YCRV", "name": "US Treasury 1M-30Y Yield Curve & Recession Probit", "cli": "astraterm yield-curve"},
    {"code": "WST27", "name": "Wall Street 2027 18 Linked Reports & Scenario Matrix", "cli": "astraterm wallstreet"},
    {"code": "POLY", "name": "Polymarket Live Macro Event Probabilities & Arbitrage", "cli": "astraterm polymarket"},
    {"code": "PINE", "name": "TradingView Pine Script v6 Overlay (static checks)", "cli": "astraterm pine NVDA"},
    {"code": "AUDIO", "name": "CEO / FOMC Call Audio Cadence & Hesitation Forensics", "cli": "astraterm audio-check"},
    {"code": "MEMO", "name": "GPT-6.3 Astra Investment Committee Memo", "cli": "astraterm memo NVDA"},
    {"code": "EQS", "name": "Multi-Asset Equity & Crypto Screener", "cli": "astraterm screener"},
]


@mcp.tool()
def get_market_snapshot(symbol: str, offline: bool = False) -> dict[str, Any]:
    """Tool 1: Fetch institutional quote snapshot, 52W range, beta, and realized volatility."""
    if symbol.upper().endswith("USDT"):
        return get_crypto_candles(symbol, offline=offline)
    return get_equity_quote(symbol, offline=offline)


@mcp.tool()
def get_historical_candles(symbol: str, limit: int = 60, offline: bool = False) -> dict[str, Any]:
    """Tool 2: Fetch OHLCV historical candles for equities, ETFs, or crypto spot pairs."""
    if limit < 1:
        raise ValueError("limit must be positive.")
    sym = symbol.upper()
    if sym.endswith("USDT"):
        data = get_crypto_candles(sym, limit=limit, offline=offline)
    else:
        data = get_equity_candles(sym, offline=offline)
    return {"symbol": sym, "count": len(data["candles"][-limit:]), "candles": data["candles"][-limit:], "source_mode": data["source_mode"]}


@mcp.tool()
def get_crypto_orderbook(symbol: str = "BTCUSDT", offline: bool = False) -> dict[str, Any]:
    """Tool 3: Compute L2 crypto orderbook spread (bps), microprice, imbalance, and $100k sweep VWAP."""
    return get_crypto_orderbook_analytics(symbol, offline=offline)


@mcp.tool()
def get_sec_edgar_financials(symbol: str, offline: bool = False) -> dict[str, Any]:
    """Tool 4: Retrieve audited SEC EDGAR XBRL revenue, operating income, net income, FCF, cash & debt."""
    fin = get_company_financials(symbol, offline=offline)
    return {"financials": fin, "forensic_flags": compute_forensic_quality_flags(fin)}


@mcp.tool()
def get_sec_recent_filings(symbol: str, limit: int = 8, offline: bool = False) -> list[dict[str, Any]]:
    """Tool 5: Return latest 10-K, 10-Q, and 8-K filings with direct SEC.gov archive links."""
    return get_recent_filings(symbol, limit=limit, offline=offline)


@mcp.tool()
def run_dcf_valuation(
    symbol: str,
    wacc: float | None = None,
    base_growth: float | None = None,
    terminal_growth: float = 0.03,
    offline: bool = False,
) -> dict[str, Any]:
    """Tool 6: Run Bull/Base/Bear 2-stage DCF valuation and 5x5 sensitivity matrix from audited SEC XBRL."""
    q = get_equity_quote(symbol, offline=offline)
    fin = get_company_financials(symbol, offline=offline)
    ust = get_yield_curve(offline=offline)
    return run_two_stage_dcf(
        fin,
        current_price=float(q["price"]),
        risk_free_rate=ust["yield_10y"] / 100.0,
        beta=float(q["beta"]),
        wacc_override=wacc,
        base_growth_override=base_growth,
        terminal_growth=terminal_growth,
    )


@mcp.tool()
def run_reverse_dcf(symbol: str, wacc: float = 0.095, terminal_growth: float = 0.03, offline: bool = False) -> dict[str, Any]:
    """Tool 7: Solve for the exact 5-year FCF CAGR priced into today's market price via Brent root-finding."""
    q = get_equity_quote(symbol, offline=offline)
    fin = get_company_financials(symbol, offline=offline)
    growth = solve_reverse_dcf(
        current_price=float(q["price"]),
        latest_fcf=float(fin["latest_fcf"]),
        cash=float(fin["latest_cash"]),
        debt=float(fin["latest_debt"]),
        shares=float(fin["diluted_shares"]),
        wacc=wacc,
        terminal_growth=terminal_growth,
    )
    return {"symbol": symbol.upper(), "sources": {"market": q["source_mode"], "sec": fin["source_mode"]}, "spot_price": q["price"], "wacc_pct": round(wacc * 100, 2), "implied_5y_fcf_cagr_pct": round(realized_cagr(growth, terminal_growth) * 100, 2)}


@mcp.tool()
def export_dcf_excel(symbol: str, output_path: str, offline: bool = False) -> dict[str, Any]:
    """Tool 8: Export a live formula-driven 4-sheet institutional Excel (.xlsx) DCF & Risk workbook."""
    edata = get_equity_candles(symbol, offline=offline)
    q = get_equity_quote(symbol, offline=offline)
    fin = get_company_financials(symbol, offline=offline)
    ust = get_yield_curve(offline=offline)
    closes = np.array([c["close"] for c in edata["candles"]], dtype=float)
    risk = compute_full_risk_report(closes)
    dcf = run_two_stage_dcf(fin, current_price=float(q["price"]), risk_free_rate=ust["yield_10y"] / 100.0, beta=float(q["beta"]))
    saved = export_dcf_workbook(symbol, fin, dcf, risk, output_path)
    return {"symbol": symbol.upper(), "xlsx_path": str(saved), "sheets": ["Executive_Summary", "DCF_Model", "Sensitivity_5x5", "SEC_XBRL_History"]}


@mcp.tool()
def run_monte_carlo_cone(symbol: str, horizon_days: int = 30, n_paths: int = 1000, offline: bool = False) -> dict[str, Any]:
    """Tool 9: Simulate fat-tail Student-t Monte Carlo price fan cones (p5/p25/p50/p75/p95)."""
    sym = symbol.upper()
    candles = get_crypto_candles(sym, offline=offline)["candles"] if sym.endswith("USDT") else get_equity_candles(sym, offline=offline)["candles"]
    closes = np.array([c["close"] for c in candles], dtype=float)
    return simulate_price_cone(closes, horizon_days=horizon_days, n_paths=n_paths, model="student_t", seed=42)


@mcp.tool()
def compute_risk_metrics(symbol: str, n_trials: int = 20, offline: bool = False) -> dict[str, Any]:
    """Tool 10: Compute Sharpe, Sortino, Deflated Sharpe, Cornish-Fisher VaR/CVaR, Hurst & Quarter-Kelly."""
    sym = symbol.upper()
    if sym.endswith("USDT"):
        candles = get_crypto_candles(sym, offline=offline)["candles"]
        ppy = 365
    else:
        candles = get_equity_candles(sym, offline=offline)["candles"]
        ppy = 252
    closes = np.array([c["close"] for c in candles], dtype=float)
    return compute_full_risk_report(closes, periods_per_year=ppy, n_trials=n_trials)


@mcp.tool()
def check_strategy_deflated_sharpe(daily_returns: list[float], n_trials: int = 20) -> dict[str, Any]:
    """Tool 11: Audit a strategy's daily return series for multiple-testing false discovery (Deflated Sharpe)."""
    arr = np.asarray(daily_returns, dtype=float)
    sr = sharpe_ratio(arr)
    dsr = deflated_sharpe_ratio(sr, arr, n_trials=n_trials)
    verdict = "EDGE LOOKS REAL" if dsr >= 0.85 else "PROMISING BUT UNPROVEN" if dsr >= 0.55 else "NO EVIDENCE OF EDGE (OVERFIT RISK)"
    return {"observations": int(arr.size), "sharpe_ratio": round(sr, 3), "n_trials": n_trials, "deflated_sharpe_prob": round(dsr, 4), "verdict": verdict}


@mcp.tool()
def get_us_treasury_yield_curve(offline: bool = False) -> dict[str, Any]:
    """Tool 12: Fetch official US Treasury 1M-30Y yield curve, 2s10s/3m10y spreads & NY Fed recession prob."""
    return get_yield_curve(offline=offline)


@mcp.tool()
def get_polymarket_macro_odds(limit: int = 10, offline: bool = False) -> dict[str, Any]:
    """Tool 13: Fetch live Polymarket prediction-market probabilities and outcome arbitrage alerts."""
    return get_macro_prediction_markets(limit=limit, offline=offline)


@mcp.tool()
def query_wallstreet_2027_consensus() -> dict[str, Any]:
    """Tool 14: Query 18 linked 2027 institutional outlook reports, normalized scenario buckets & target dispersion."""
    return compute_2027_consensus_matrix()


@mcp.tool()
def compile_tradingview_pinescript_v6(symbol: str, offline: bool = False) -> dict[str, Any]:
    """Tool 15: Generate and statically check a Pine Script v6 indicator with Ribbon, VPVR POC, Zones & HUD."""
    sym = symbol.upper()
    feed = get_crypto_candles(sym, offline=offline) if sym.endswith("USDT") else get_equity_candles(sym, offline=offline)
    candles = feed["candles"]
    closes = np.array([c["close"] for c in candles], dtype=float)
    risk = compute_full_risk_report(closes, periods_per_year=365 if sym.endswith("USDT") else 252)
    mc = simulate_price_cone(closes, horizon_days=30, n_paths=1000, seed=42)
    struct = detect_chart_structure(candles)
    vp = compute_volume_profile(candles[-min(95, len(candles)) :], n_bins=24)
    zones = detect_supply_demand_zones(candles)
    code = compile_astra_pinescript_v6(sym, risk, mc, struct, volume_profile=vp, zones=zones)
    return {"symbol": sym, "source_mode": feed["source_mode"], "validation": validate_pinescript_v6_syntax(code), "pinescript_v6": code}


@mcp.tool()
def analyze_call_audio_cadence(wav_path: str = "") -> dict[str, Any]:
    """Tool 16: Analyze a CEO earnings or FOMC .wav clip for hesitation pauses and Q&A spectral shift."""
    target = wav_path or str(SAMPLE_DIR / "sample_fomc_clip.wav")
    return analyze_audio_wav(target)


@mcp.tool()
def generate_ic_research_memo(symbol: str, offline: bool = False) -> dict[str, Any]:
    """Tool 17: Generate a complete institutional Investment Committee research memo for any ticker."""
    return generate_ic_memo(symbol, offline=offline)


@mcp.tool()
def list_bloomberg_command_codes() -> list[dict[str, str]]:
    """Tool 18: Return the Bloomberg Terminal <GO> command map to free Astra Terminal equivalents."""
    return BLOOMBERG_CODES


@mcp.tool()
def get_market_fear_and_greed(offline: bool = False) -> dict[str, Any]:
    """Tool 19: Compute 5-factor Cross-Asset Fear & Greed Index (0-100), CBOE VIX & BTC Dominance %."""
    return get_fear_and_greed_index(offline=offline)


@mcp.tool()
def get_breaking_market_news(symbol: str = "NVDA", limit: int = 10, offline: bool = False) -> dict[str, Any]:
    """Tool 20: Fetch live zero-key Yahoo Finance RSS breaking wire merged with official SEC EDGAR filings."""
    return get_market_news_wire(symbol=symbol, limit=limit, offline=offline)


@mcp.tool()
def compute_volume_profile_and_zones(symbol: str, offline: bool = False) -> dict[str, Any]:
    """Tool 21: Compute Visible Range Volume Profile (POC, VAH, VAL) and Supply/Demand liquidity zones."""
    sym = symbol.upper()
    feed = get_crypto_candles(sym, offline=offline) if sym.endswith("USDT") else get_equity_candles(sym, offline=offline)
    candles = feed["candles"]
    vp = compute_volume_profile(candles[-min(95, len(candles)) :], n_bins=24)
    zones = detect_supply_demand_zones(candles)
    return {"symbol": sym, "source_mode": feed["source_mode"], "volume_profile": vp, "zones": zones}


@mcp.tool()
def get_ai_agent_signal_packet(symbol: str, offline: bool = False) -> dict[str, Any]:
    """Tool 22: Emit a structured AI-agent signal packet with 5 conviction checks & ATR 1.5R/3R risk map."""
    sym = symbol.upper()
    feed = get_crypto_candles(sym, offline=offline) if sym.endswith("USDT") else get_equity_candles(sym, offline=offline)
    candles = feed["candles"]
    closes = np.array([c["close"] for c in candles], dtype=float)
    risk = compute_full_risk_report(closes, periods_per_year=365 if sym.endswith("USDT") else 252)
    mc = simulate_price_cone(closes, horizon_days=30, n_paths=1000, seed=42)
    return {"source_mode": feed["source_mode"], **build_ai_agent_signal_packet(sym, candles, risk, mc)}


@mcp.tool()
def run_walkforward_backtest(
    symbol: str,
    strategy: str = "trend_ribbon",
    fee_bps: float = 10.0,
    slippage_bps: float = 5.0,
    offline: bool = False,
) -> dict[str, Any]:
    """Tool 23: Run a lookahead-free strategy backtest with realistic fees, slippage & Deflated Sharpe audit."""
    sym = symbol.upper()
    is_crypto = sym.endswith("USDT")
    feed = get_crypto_candles(sym, offline=offline) if is_crypto else get_equity_candles(sym, offline=offline)
    candles = feed["candles"]
    return {
        "symbol": sym, "source_mode": feed["source_mode"],
        **run_strategy_backtest(
            candles,
            strategy=strategy,
            fee_bps=fee_bps,
            slippage_bps=slippage_bps,
            periods_per_year=365 if is_crypto else 252,
        ),
    }


@mcp.tool()
def evaluate_watchtower_alerts(symbols: str = "NVDA,BTCUSDT", offline: bool = False) -> dict[str, Any]:
    """Tool 24: Run one deterministic local Watchtower alert check across symbols (no background daemon)."""
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    return run_watchtower_cycle(symbols=syms, alert_store=AlertStore(), offline=offline)


ALL_MCP_TOOLS = [
    get_market_snapshot,
    get_historical_candles,
    get_crypto_orderbook,
    get_sec_edgar_financials,
    get_sec_recent_filings,
    run_dcf_valuation,
    run_reverse_dcf,
    export_dcf_excel,
    run_monte_carlo_cone,
    compute_risk_metrics,
    check_strategy_deflated_sharpe,
    get_us_treasury_yield_curve,
    get_polymarket_macro_odds,
    query_wallstreet_2027_consensus,
    compile_tradingview_pinescript_v6,
    analyze_call_audio_cadence,
    generate_ic_research_memo,
    list_bloomberg_command_codes,
    get_market_fear_and_greed,
    get_breaking_market_news,
    compute_volume_profile_and_zones,
    get_ai_agent_signal_packet,
    run_walkforward_backtest,
    evaluate_watchtower_alerts,
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="astraterm-mcp", description="Astra Bloomberg Terminal MCP Server (24 tools)")
    parser.add_argument("--list-tools", action="store_true", help="List all 24 MCP tools and exit")
    args = parser.parse_args(argv)
    if args.list_tools:
        print(json.dumps([{"name": fn.__name__, "doc": (fn.__doc__ or "").strip()} for fn in ALL_MCP_TOOLS], indent=2))
        return 0
    mcp.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
