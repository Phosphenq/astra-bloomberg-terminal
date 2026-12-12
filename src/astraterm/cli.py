"""Command-line interface for Astra Bloomberg Terminal (`astra-terminal` / `astraterm`)."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
from typing import Any

import numpy as np

from astraterm import __version__
from astraterm.astra.audio_forensics import analyze_audio_wav
from astraterm.astra.memo_engine import generate_ic_memo
from astraterm.astra.persistent_watchtower import (
    AlertStore,
    run_autonomous_watchtower,
)
from astraterm.data._http import SAMPLE_DIR
from astraterm.data.crypto import get_crypto_candles, get_crypto_orderbook_analytics
from astraterm.data.equities import (
    get_equity_candles,
    get_equity_quote,
    get_multi_asset_screener,
)
from astraterm.data.polymarket import get_macro_prediction_markets
from astraterm.data.sec_edgar import compute_forensic_quality_flags, get_company_financials
from astraterm.data.sentiment_and_news import (
    get_fear_and_greed_index,
    get_market_news_wire,
)
from astraterm.data.treasury import get_yield_curve
from astraterm.data.wallstreet_2027 import compute_2027_consensus_matrix
from astraterm.quant.backtest import SUPPORTED_STRATEGIES, run_strategy_backtest
from astraterm.quant.dcf import run_two_stage_dcf
from astraterm.quant.excel_export import export_dcf_workbook
from astraterm.quant.indicators import (
    compute_volume_profile,
    detect_chart_structure,
    detect_supply_demand_zones,
)
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.pinescript import (
    compile_astra_pinescript_v6,
    validate_pinescript_v6_syntax,
)
from astraterm.quant.risk import compute_full_risk_report


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2))


def _cmd_launch(args: argparse.Namespace) -> int:
    import uvicorn

    if args.offline:
        os.environ["ASTRATERM_OFFLINE"] = "1"
    print(f"Astra Bloomberg Terminal v{__version__} (GPT-6.3 Astra)")
    print(f"Open in browser: http://{args.host}:{args.port}")
    print("Quick <GO> commands: NVDA DCF | BTCUSDT GP | NVDA BT | SENT | WST27 | AAPL PINE | Ctrl+K")
    uvicorn.run("astraterm.web.app:app", host=args.host, port=args.port, log_level="warning")
    return 0


def _cmd_quote(args: argparse.Namespace) -> int:
    sym = args.symbol.upper()
    if sym.endswith("USDT"):
        cdata = get_crypto_candles(sym, offline=args.offline)
        closes = np.array([c["close"] for c in cdata["candles"]], dtype=float)
        risk = compute_full_risk_report(closes, periods_per_year=365)
        ob = get_crypto_orderbook_analytics(sym, offline=args.offline)
        payload = {"symbol": sym, "price": cdata["price"], "change_24h_pct": cdata["price_change_pct_24h"], "risk": risk, "orderbook": ob, "source_mode": cdata["source_mode"]}
        if args.json:
            _print_json(payload)
            return 0
        print(f"=== {sym} CRYPTO SNAPSHOT ({cdata['source_mode']}) ===")
        print(f"Spot: ${cdata['price']:,.2f} ({cdata['price_change_pct_24h']:+.2f}% 24h) | Microprice: ${ob['microprice']:,.2f} | Spread: {ob['spread_bps']:.2f} bps")
        print(f"Sharpe: {risk['sharpe_ratio']:.2f} | 95% CF-VaR: {risk['cornish_fisher_var_95_pct']:.2f}% | Max DD: {risk['max_drawdown_pct']:.1f}% | Regime: {risk['regime']}")
        return 0

    edata = get_equity_candles(sym, offline=args.offline)
    q = get_equity_quote(sym, offline=args.offline)
    closes = np.array([c["close"] for c in edata["candles"]], dtype=float)
    risk = compute_full_risk_report(closes, periods_per_year=252)
    payload = {"quote": q, "risk": risk}
    if args.json:
        _print_json(payload)
        return 0
    print(f"=== {q['symbol']} | {q['name']} ({q['source_mode']}) ===")
    print(f"Price: ${q['price']:.2f} ({q['change_pct']:+.2f}%) | 52W: ${q['fifty_two_week_low']:.2f} - ${q['fifty_two_week_high']:.2f} | Ann Vol: {q['annualized_vol_pct']:.1f}%")
    print(f"Sharpe: {risk['sharpe_ratio']:.2f} | Sortino: {risk['sortino_ratio']:.2f} | DSR(20): {risk['deflated_sharpe_prob']*100:.1f}% | 95% CF-VaR: {risk['cornish_fisher_var_95_pct']:.2f}% | Hurst: {risk['hurst_exponent']:.2f} ({risk['regime']})")
    return 0


def _cmd_dcf(args: argparse.Namespace) -> int:
    sym = args.symbol.upper()
    edata = get_equity_candles(sym, offline=args.offline)
    q = get_equity_quote(sym, offline=args.offline)
    fin = get_company_financials(sym, offline=args.offline)
    ust = get_yield_curve(offline=args.offline)
    closes = np.array([c["close"] for c in edata["candles"]], dtype=float)
    risk = compute_full_risk_report(closes, periods_per_year=252)
    forensic = compute_forensic_quality_flags(fin)
    dcf = run_two_stage_dcf(
        fin,
        current_price=float(q["price"]),
        risk_free_rate=ust["yield_10y"] / 100.0,
        beta=float(q["beta"]),
        wacc_override=args.wacc,
        base_growth_override=args.growth,
        terminal_growth=args.terminal_growth,
    )
    xlsx_written = None
    if args.xlsx:
        xlsx_written = str(export_dcf_workbook(sym, fin, dcf, risk, args.xlsx))

    payload = {"dcf": dcf, "forensic": forensic, "xlsx_path": xlsx_written}
    if args.json:
        _print_json(payload)
        return 0

    print(f"=== {sym} SEC EDGAR XBRL DCF VALUATION ({fin['source_mode']}) ===")
    print(f"Spot: ${dcf['current_price']:.2f} | Mkt Cap: ${dcf['market_cap_b']:.1f}B | WACC: {dcf['inputs']['wacc_pct']:.2f}% | Base FCF CAGR: {dcf['scenarios']['base']['fcf_cagr_pct']:.1f}%")
    print(
        f"Bear: ${dcf['scenarios']['bear']['implied_share_price']:.2f} | "
        f"Base: ${dcf['scenarios']['base']['implied_share_price']:.2f} ({dcf['upside_base_pct']:+.1f}%) | "
        f"Bull: ${dcf['scenarios']['bull']['implied_share_price']:.2f} | "
        f"Prob-Weighted: ${dcf['probability_weighted_price']:.2f}"
    )
    print(f"Reverse-DCF Implied 5Y FCF CAGR: {dcf['reverse_dcf_implied_cagr_pct']:.1f}% | Verdict: {dcf['valuation_verdict']}")
    print(f"Forensic Quality Score: {forensic['quality_score_100']}/100 (FCF/NI={forensic['fcf_to_net_income']:.2f}x, Net Cash=${forensic['net_cash_b']:+.1f}B)")
    if xlsx_written:
        print(f"Exported live formula workbook: {xlsx_written}")
    return 0


def _cmd_mc(args: argparse.Namespace) -> int:
    sym = args.symbol.upper()
    if sym.endswith("USDT"):
        candles = get_crypto_candles(sym, offline=args.offline)["candles"]
    else:
        candles = get_equity_candles(sym, offline=args.offline)["candles"]
    closes = np.array([c["close"] for c in candles], dtype=float)
    res = simulate_price_cone(closes, horizon_days=args.days, n_paths=args.paths, model=args.model, seed=args.seed)
    if args.json:
        _print_json(res)
        return 0
    print(f"=== {sym} FAT-TAIL MONTE CARLO ({res['n_paths']} paths, {res['horizon_days']}D, {res['model']}, df={res['calibrated_student_t_df']}) ===")
    print(f"Spot: ${res['spot_price']:,.2f} | P05: ${res['p5_terminal_price']:,.2f} | Median: ${res['median_terminal_price']:,.2f} | P95: ${res['p95_terminal_price']:,.2f}")
    print(f"P(Finish > Spot): {res['prob_above_spot_pct']:.1f}% | P(+10%): {res['prob_up_10pct']:.1f}% | P(-10%): {res['prob_down_10pct']:.1f}%")
    return 0


def _cmd_yield_curve(args: argparse.Namespace) -> int:
    res = get_yield_curve(offline=args.offline)
    if args.json:
        _print_json(res)
        return 0
    print(f"=== US TREASURY YIELD CURVE ({res['as_of_date']} | {res['source_mode']}) ===")
    print(f"3M: {res['yield_3m']:.2f}% | 2Y: {res['yield_2y']:.2f}% | 10Y: {res['yield_10y']:.2f}% | 30Y: {res['yield_30y']:.2f}%")
    print(f"2s10s: {res['spread_2s10s_bps']:+.1f} bps | 3m10y: {res['spread_3m10y_bps']:+.1f} bps | Regime: {res['curve_regime']} | 12M Recession Prob: {res['recession_prob_12m_pct']:.1f}%")
    return 0


def _cmd_wallstreet(args: argparse.Namespace) -> int:
    res = compute_2027_consensus_matrix()
    if args.json:
        _print_json(res)
        return 0
    print(res["source_note"])
    print(f"=== WALL STREET 2027 ({res['bank_count']} LINKED REPORTS, NORMALIZED SCENARIOS) ===")
    sp = res["target_dispersion"]["sp500_2027"]
    gd = res["target_dispersion"]["gold_oz_usd_2027"]
    print(f"S&P 500 Targets: {sp['min']}-{sp['max']} (Median {sp['median']}) | Gold Targets: ${gd['min']}-${gd['max']}/oz")
    print(f"Top Crowded Trade: {res['most_crowded_trade']} | Most Divided: {res['highest_dispersion_asset']}")
    for row in res["matrix"]:
        print(
            f"  {row['asset_label']:26s} | OW {row['overweight_pct']:5.1f}% | NEU {row['neutral_pct']:5.1f}% | UW {row['underweight_pct']:5.1f}% | {row['consensus_label']}"
        )
    return 0


def _cmd_pine(args: argparse.Namespace) -> int:
    sym = args.symbol.upper()
    if sym.endswith("USDT"):
        candles = get_crypto_candles(sym, offline=args.offline)["candles"]
        ppy = 365
    else:
        candles = get_equity_candles(sym, offline=args.offline)["candles"]
        ppy = 252
    closes = np.array([c["close"] for c in candles], dtype=float)
    risk = compute_full_risk_report(closes, periods_per_year=ppy)
    mc = simulate_price_cone(closes, horizon_days=30, n_paths=1000, seed=42)
    struct = detect_chart_structure(candles)
    vp = compute_volume_profile(candles[-min(95, len(candles)) :], n_bins=24)
    zones = detect_supply_demand_zones(candles)
    code = compile_astra_pinescript_v6(sym, risk, mc, struct, volume_profile=vp, zones=zones)
    validation = validate_pinescript_v6_syntax(code)
    if args.json:
        _print_json({"symbol": sym, "validation": validation, "pinescript_v6": code})
        return 0
    if args.out:
        pathlib.Path(args.out).write_text(code, encoding="utf-8")
        print(f"Wrote Pine Script v6 indicator to {args.out} (static checks passed={validation['valid']})")
        return 0
    print(code)
    return 0


def _cmd_memo(args: argparse.Namespace) -> int:
    res = generate_ic_memo(args.symbol, offline=args.offline, model=args.model)
    if args.json:
        _print_json(res)
        return 0
    print(res["markdown"])
    return 0


def _cmd_audio_check(args: argparse.Namespace) -> int:
    target = args.wav_file or str(SAMPLE_DIR / "sample_fomc_clip.wav")
    res = analyze_audio_wav(target)
    if args.json:
        _print_json(res)
        return 0
    print(f"=== CALL AUDIO FORENSICS: {res['file']} ({res['duration_sec']}s @ {res['sample_rate_hz']}Hz) ===")
    print(f"Hesitation Pauses (>=450ms): {res['hesitation_count']} | Second-half spectral shift: {res['qa_spectral_shift_pct']:+.1f}% | Verdict: {res['verdict']}")
    for w in res["hesitation_windows"]:
        print(f"  Pause {w['start_sec']:.2f}s -> {w['end_sec']:.2f}s ({w['duration_ms']:.0f} ms)")
    return 0


def _cmd_screener(args: argparse.Namespace) -> int:
    rows = get_multi_asset_screener(offline=args.offline)
    if args.json:
        _print_json(rows)
        return 0
    print("=== ASTRA MULTI-ASSET SCREENER ===")
    for r in rows:
        print(f"  {r['symbol']:8s} | {r['asset_class']:11s} | ${r['price']:10,.2f} | {r['change_pct']:+6.2f}% | Vol {r['ann_vol_pct']:5.1f}% | RSI {r['rsi_14']:4.1f} | SR {r['sharpe']:+5.2f}")
    return 0


def _cmd_polymarket(args: argparse.Namespace) -> int:
    res = get_macro_prediction_markets(limit=args.limit, offline=args.offline)
    if args.json:
        _print_json(res)
        return 0
    print(f"=== POLYMARKET LIVE MACRO ODDS ({res['source_mode']}) ===")
    for m in res["markets"]:
        print(f"  YES {m['yes_prob_pct']:5.1f}% | Vol ${m['volume_usd']/1e6:6.1f}M | {m['question'][:78]}")
    return 0


def _cmd_backtest(args: argparse.Namespace) -> int:
    sym = args.symbol.upper()
    if sym.endswith("USDT"):
        feed = get_crypto_candles(sym, offline=args.offline)
        ppy = 365
    else:
        feed = get_equity_candles(sym, offline=args.offline)
        ppy = 252
    res = run_strategy_backtest(
        feed["candles"],
        strategy=args.strategy,
        fee_bps=args.fee_bps,
        slippage_bps=args.slippage_bps,
        periods_per_year=ppy,
    )
    res["source_mode"] = feed["source_mode"]
    if args.json:
        _print_json({"symbol": sym, **res})
        return 0
    print(f"=== {sym} WALK-FORWARD BACKTEST ({res['source_mode']} | {res['strategy']} | Fee {res['fee_bps']}bps | Slip {res['slippage_bps']}bps) ===")
    print(f"Net Return: {res['net_return_pct']:+.2f}% vs Buy&Hold {res['buy_and_hold_return_pct']:+.2f}% | Excess: {res['excess_return_pct']:+.2f}%")
    print(f"Sharpe: {res['sharpe_ratio']:.2f} | DSR(3): {res['deflated_sharpe_prob']*100:.1f}% | MaxDD: {res['max_drawdown_pct']:.1f}% | Trades: {res['trade_count']} | WinRate: {res['win_rate_pct']:.1f}% | Cost Drag: ${res['total_cost_drag_usd']:,.2f}")
    return 0


def _cmd_sentiment(args: argparse.Namespace) -> int:
    res = get_fear_and_greed_index(offline=args.offline)
    if args.json:
        _print_json(res)
        return 0
    print(f"=== CROSS-ASSET FEAR & GREED INDEX ({res['source_mode']}) ===")
    print(f"Composite: {res['composite_score']}/100 ({res['classification']}) | VIX: {res['vix_spot']} | BTC Dom: {res['btc_dominance_pct']}% | Crypto F&G: {res['crypto_fng']['score']}")
    for f in res["factors"]:
        print(f"  {f['label']:28s} | {f['score_100']:5.1f}/100 | {f['reading']:18s} | {f['bias']}")
    return 0


def _cmd_news(args: argparse.Namespace) -> int:
    res = get_market_news_wire(symbol=args.symbol, limit=args.limit, offline=args.offline)
    if args.json:
        _print_json(res)
        return 0
    print(f"=== MARKET & SEC WIRE: {res['symbol']} ({res['source_mode']}) ===")
    for item in res["items"]:
        print(f"  [{item['sentiment_tag']:7s}] {item['title'][:86]} ({item['source']})")
    return 0


def _cmd_watch(args: argparse.Namespace) -> int:
    syms = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    store = AlertStore(args.alerts_file) if args.alerts_file else AlertStore()
    res = run_autonomous_watchtower(
        symbols=syms,
        interval_sec=args.interval,
        max_cycles=args.cycles,
        max_hours=args.max_hours,
        max_budget_usd=args.max_budget,
        alert_store=store,
        log_path=args.log_file,
        offline=args.offline,
    )
    if args.json:
        _print_json(res)
        return 0
    print(f"=== ASTRA WATCHTOWER ({res['cycles_run']} cycle(s), {res['total_triggered']} alert(s) triggered) ===")
    for c in res["cycles"]:
        print(f"  [{c['timestamp_utc']}] UST 2s10s {c['ust_2s10s_bps']:+.1f}bps | Alerts checked: {c['alerts_checked']} | Triggered: {len(c['alerts_triggered'])}")
        for t in c["alerts_triggered"]:
            print(f"    TRIGGERED: {t['symbol']} {t['condition']} {t['threshold']} (now {t['current_value']}) - {t['note']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="astraterm",
        description="Astra Bloomberg Terminal - Open-source institutional terminal powered by GPT-6.3 Astra.",
    )
    p.add_argument("--version", action="version", version=f"astra-bloomberg-terminal {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    p_launch = sub.add_parser("launch", help="Launch the live multi-panel Web Bloomberg Terminal")
    p_launch.add_argument("--host", default="127.0.0.1")
    p_launch.add_argument("--port", type=int, default=8765)
    p_launch.add_argument("--offline", action="store_true")
    p_launch.set_defaults(func=_cmd_launch)

    p_q = sub.add_parser("quote", help="Institutional quote & fat-tail risk dossier")
    p_q.add_argument("symbol")
    p_q.add_argument("--offline", action="store_true")
    p_q.add_argument("--json", action="store_true")
    p_q.set_defaults(func=_cmd_quote)

    p_dcf = sub.add_parser("dcf", help="SEC EDGAR XBRL 2-stage DCF, Reverse-DCF & .xlsx exporter")
    p_dcf.add_argument("symbol")
    p_dcf.add_argument("--wacc", type=float, default=None)
    p_dcf.add_argument("--growth", type=float, default=None)
    p_dcf.add_argument("--terminal-growth", type=float, default=0.03)
    p_dcf.add_argument("--xlsx", default=None, help="Output path for live formula-driven .xlsx workbook")
    p_dcf.add_argument("--offline", action="store_true")
    p_dcf.add_argument("--json", action="store_true")
    p_dcf.set_defaults(func=_cmd_dcf)

    p_mc = sub.add_parser("mc", help="Fat-tail Student-t Monte Carlo price cone")
    p_mc.add_argument("symbol")
    p_mc.add_argument("--days", type=int, default=30)
    p_mc.add_argument("--paths", type=int, default=1000)
    p_mc.add_argument("--model", choices=["student_t", "gbm"], default="student_t")
    p_mc.add_argument("--seed", type=int, default=42)
    p_mc.add_argument("--offline", action="store_true")
    p_mc.add_argument("--json", action="store_true")
    p_mc.set_defaults(func=_cmd_mc)

    p_yc = sub.add_parser("yield-curve", help="US Treasury 1M-30Y yield curve & recession probability")
    p_yc.add_argument("--offline", action="store_true")
    p_yc.add_argument("--json", action="store_true")
    p_yc.set_defaults(func=_cmd_yield_curve)

    p_ws = sub.add_parser("wallstreet", help="Wall Street 2027 18 linked reports & normalized scenario matrix")
    p_ws.add_argument("--json", action="store_true")
    p_ws.set_defaults(func=_cmd_wallstreet)

    p_pine = sub.add_parser("pine", help="Generate a Pine Script v6 overlay and run static checks")
    p_pine.add_argument("symbol")
    pine_output = p_pine.add_mutually_exclusive_group()
    pine_output.add_argument("--out", default=None)
    pine_output.add_argument("--json", action="store_true")
    p_pine.add_argument("--offline", action="store_true")
    p_pine.set_defaults(func=_cmd_pine)

    p_memo = sub.add_parser("memo", help="Generate GPT-6.3 Astra Investment Committee memo")
    p_memo.add_argument("symbol")
    p_memo.add_argument("--model", default="gpt-6.3-astra")
    p_memo.add_argument("--offline", action="store_true")
    p_memo.add_argument("--json", action="store_true")
    p_memo.set_defaults(func=_cmd_memo)

    p_aud = sub.add_parser("audio-check", help="Analyze CEO/FOMC call .wav cadence & hesitation spikes")
    p_aud.add_argument("wav_file", nargs="?", default=None)
    p_aud.add_argument("--json", action="store_true")
    p_aud.set_defaults(func=_cmd_audio_check)

    p_scr = sub.add_parser("screener", help="Multi-asset institutional screener")
    p_scr.add_argument("--offline", action="store_true")
    p_scr.add_argument("--json", action="store_true")
    p_scr.set_defaults(func=_cmd_screener)

    p_poly = sub.add_parser("polymarket", help="Live Polymarket macro & event probabilities")
    p_poly.add_argument("--limit", type=int, default=10)
    p_poly.add_argument("--offline", action="store_true")
    p_poly.add_argument("--json", action="store_true")
    p_poly.set_defaults(func=_cmd_polymarket)

    p_bt = sub.add_parser("backtest", help="Lookahead-free walk-forward strategy backtester with fees & slippage")
    p_bt.add_argument("symbol")
    p_bt.add_argument("--strategy", choices=list(SUPPORTED_STRATEGIES), default="trend_ribbon")
    p_bt.add_argument("--fee-bps", type=float, default=10.0)
    p_bt.add_argument("--slippage-bps", type=float, default=5.0)
    p_bt.add_argument("--offline", action="store_true")
    p_bt.add_argument("--json", action="store_true")
    p_bt.set_defaults(func=_cmd_backtest)

    p_sent = sub.add_parser("sentiment", help="Cross-asset Fear & Greed Index, VIX & BTC Dominance")
    p_sent.add_argument("--offline", action="store_true")
    p_sent.add_argument("--json", action="store_true")
    p_sent.set_defaults(func=_cmd_sentiment)

    p_news = sub.add_parser("news", help="Live Yahoo Finance RSS & SEC EDGAR breaking wire")
    p_news.add_argument("symbol", nargs="?", default="NVDA")
    p_news.add_argument("--limit", type=int, default=10)
    p_news.add_argument("--offline", action="store_true")
    p_news.add_argument("--json", action="store_true")
    p_news.set_defaults(func=_cmd_news)

    p_watch = sub.add_parser("watch", help="Local Watchtower alert evaluator & foreground polling (--cycles, --interval)")
    p_watch.add_argument("--symbols", default="NVDA,BTCUSDT")
    p_watch.add_argument("--cycles", type=int, default=1)
    p_watch.add_argument("--interval", type=float, default=0.0)
    p_watch.add_argument("--max-hours", type=float, default=24.0)
    p_watch.add_argument("--max-budget", type=float, default=5.0)
    p_watch.add_argument("--alerts-file", default=None)
    p_watch.add_argument("--log-file", default=None)
    p_watch.add_argument("--offline", action="store_true")
    p_watch.add_argument("--json", action="store_true")
    p_watch.set_defaults(func=_cmd_watch)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
