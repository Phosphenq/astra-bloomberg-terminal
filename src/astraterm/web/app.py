"""FastAPI backend for the Astra Bloomberg Terminal web workspace."""
from __future__ import annotations

import os
import pathlib
from io import BytesIO
from typing import Any
from urllib.parse import quote as urlquote

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from astraterm import __version__
from astraterm.astra.memo_engine import generate_ic_memo
from astraterm.astra.persistent_watchtower import AlertStore, evaluate_alerts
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
)
from astraterm.data.sentiment_and_news import (
    get_fear_and_greed_index,
    get_market_news_wire,
)
from astraterm.data.treasury import get_yield_curve
from astraterm.data.wallstreet_2027 import compute_2027_consensus_matrix
from astraterm.quant.backtest import run_strategy_backtest
from astraterm.quant.dcf import run_two_stage_dcf
from astraterm.quant.excel_export import export_dcf_workbook
from astraterm.quant.indicators import (
    bollinger_bands,
    build_ai_agent_signal_packet,
    compute_volume_profile,
    detect_chart_structure,
    detect_supply_demand_zones,
    ema,
    macd,
    rolling_vwap,
    rsi,
    trend_ribbon,
)
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.pinescript import (
    compile_astra_pinescript_v6,
    validate_pinescript_v6_syntax,
)
from astraterm.quant.risk import compute_full_risk_report

STATIC_DIR = pathlib.Path(__file__).resolve().parent / "static"


class AlertCreateRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=16)
    condition: str = Field(..., min_length=3, max_length=32)
    threshold: float
    note: str = Field(default="", max_length=140)


def _default_offline() -> bool:
    return os.environ.get("ASTRATERM_OFFLINE", "").strip().lower() in ("1", "true", "yes")


def create_app(
    force_offline: bool | None = None,
    alert_store_path: pathlib.Path | str | None = None,
) -> FastAPI:
    app = FastAPI(
        title="Astra Bloomberg Terminal",
        version=__version__,
        description="Open-source institutional market terminal powered by GPT-6.3 Astra.",
    )
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    alert_store = AlertStore(alert_store_path)

    def resolve_offline(offline_param: bool | None) -> bool:
        locked = force_offline if force_offline is not None else _default_offline()
        return locked or bool(offline_param)

    @app.get("/", response_class=HTMLResponse)
    def root() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health(offline: bool | None = Query(default=None)) -> dict[str, Any]:
        off = resolve_offline(offline)
        return {
            "status": "ok",
            "version": __version__,
            "mode": "offline_snapshot" if off else "live_with_fallback",
            "model": "gpt-6.3-astra",
            "openai_key_configured": bool(os.environ.get("OPENAI_API_KEY")),
            "feeds": [
                "yahoo_equities",
                "binance_vision",
                "sec_edgar_xbrl",
                "us_treasury",
                "polymarket_gamma",
                "alternative_me_fng",
                "coingecko_global",
                "yahoo_rss_wire",
            ],
        }

    @app.get("/api/terminal/{symbol}")
    def terminal_bundle(
        symbol: str,
        offline: bool | None = Query(default=None),
        wacc: float | None = Query(default=None, ge=0.04, le=0.25),
        growth: float | None = Query(default=None, ge=-0.20, le=0.50),
        terminal_growth: float = Query(default=0.03, ge=0.005, le=0.05),
        mc_days: int = Query(default=30, ge=5, le=120),
    ) -> dict[str, Any]:
        off = resolve_offline(offline)
        sym = symbol.upper().strip()
        is_crypto = sym.endswith("USDT")

        try:
            ust = get_yield_curve(offline=off)
            rf = ust["yield_10y"] / 100.0
            sources = {"treasury": ust["source_mode"]}
            if is_crypto:
                cdata = get_crypto_candles(sym, offline=off)
                candles = cdata["candles"]
                closes = np.array([c["close"] for c in candles], dtype=float)
                highs = np.array([c["high"] for c in candles], dtype=float)
                lows = np.array([c["low"] for c in candles], dtype=float)
                vols = np.array([c["volume"] for c in candles], dtype=float)
                quote = {
                    "symbol": sym,
                    "name": f"{sym.replace('USDT', '')} / USD Spot",
                    "exchange": "Binance Spot",
                    "sector": "Digital Assets",
                    "currency": "USD",
                    "price": cdata["price"],
                    "change_pct": cdata["price_change_pct_24h"],
                    "fifty_two_week_high": round(float(np.max(highs)), 2),
                    "fifty_two_week_low": round(float(np.min(lows)), 2),
                    "annualized_vol_pct": round(float(np.std(np.diff(np.log(closes)), ddof=1) * np.sqrt(365) * 100.0), 2),
                    "beta": 1.9,
                    "last_date": candles[-1]["date"],
                    "source_mode": cdata["source_mode"],
                }
                risk = compute_full_risk_report(closes, periods_per_year=365)
                orderbook = get_crypto_orderbook_analytics(sym, offline=off)
                sources["orderbook"] = orderbook["source_mode"]
                dcf = None
                sec_summary = None
                forensic = None
            else:
                edata = get_equity_candles(sym, offline=off)
                quote = get_equity_quote(sym, offline=off)
                sources["candles"] = edata["source_mode"]
                candles = edata["candles"]
                closes = np.array([c["close"] for c in candles], dtype=float)
                highs = np.array([c["high"] for c in candles], dtype=float)
                lows = np.array([c["low"] for c in candles], dtype=float)
                vols = np.array([c["volume"] for c in candles], dtype=float)
                risk = compute_full_risk_report(closes, periods_per_year=252)
                orderbook = None
                try:
                    fin = get_company_financials(sym, offline=off)
                    sources["sec"] = fin["source_mode"]
                    forensic = compute_forensic_quality_flags(fin)
                    dcf = run_two_stage_dcf(
                        fin,
                        current_price=float(quote["price"]),
                        risk_free_rate=rf,
                        beta=float(quote["beta"]),
                        wacc_override=wacc,
                        base_growth_override=growth,
                        terminal_growth=terminal_growth,
                    )
                    sec_summary = {
                        "cik": fin["cik"],
                        "company_name": fin["company_name"],
                        "sic_description": fin.get("sic_description", ""),
                        "annual_revenue": fin.get("annual_revenue", []),
                        "annual_operating_income": fin.get("annual_operating_income", []),
                        "annual_net_income": fin.get("annual_net_income", []),
                        "latest_fcf_b": round(float(fin.get("latest_fcf", 0.0)) / 1e9, 2),
                        "latest_cash_b": round(float(fin.get("latest_cash", 0.0)) / 1e9, 2),
                        "latest_debt_b": round(float(fin.get("latest_debt", 0.0)) / 1e9, 2),
                        "recent_filings": fin.get("recent_filings", [])[:6],
                        "source_mode": fin.get("source_mode", "offline_snapshot"),
                    }
                except KeyError:
                    dcf = None
                    sec_summary = None
                    forensic = None

            bb = bollinger_bands(closes, 20, 2.0)
            ema20 = ema(closes, 20)
            rib = trend_ribbon(closes)
            mc_ind = macd(closes)
            vwap20 = rolling_vwap(highs, lows, closes, vols, 20)
            r14 = rsi(closes, 14)

            mc = simulate_price_cone(closes, horizon_days=mc_days, n_paths=1000, model="student_t", seed=42)
            struct = detect_chart_structure(candles)
            vp = compute_volume_profile(candles[-min(95, len(candles)) :], n_bins=24)
            zones = detect_supply_demand_zones(candles)
            agent_packet = build_ai_agent_signal_packet(sym, candles, risk, mc)
            pine = compile_astra_pinescript_v6(sym, risk, mc, struct, volume_profile=vp, zones=zones)
            pine_val = validate_pinescript_v6_syntax(pine)

            tail_n = min(140, len(candles))
            sources["market"] = quote["source_mode"]
            return {
                "symbol": sym,
                "quote": quote,
                "sources": sources,
                "source_mode": quote["source_mode"] if len(set(sources.values())) == 1 else "mixed",
                "candles": candles[-tail_n:],
                "overlays": {
                    "ema8": [round(float(v), 4) for v in rib["ema8"][-tail_n:]],
                    "ema20": [None if np.isnan(v) else round(float(v), 4) for v in ema20[-tail_n:]],
                    "ema21": [round(float(v), 4) for v in rib["ema21"][-tail_n:]],
                    "ema55": [round(float(v), 4) for v in rib["ema55"][-tail_n:]],
                    "vwap20": [None if np.isnan(v) else round(float(v), 4) for v in vwap20[-tail_n:]],
                    "bb_upper": [None if np.isnan(v) else round(float(v), 4) for v in bb["upper"][-tail_n:]],
                    "bb_lower": [None if np.isnan(v) else round(float(v), 4) for v in bb["lower"][-tail_n:]],
                    "rsi14": [round(float(v), 2) for v in r14[-tail_n:]],
                    "macd": [round(float(v), 4) for v in mc_ind["macd"][-tail_n:]],
                    "macd_signal": [round(float(v), 4) for v in mc_ind["signal"][-tail_n:]],
                    "macd_hist": [round(float(v), 4) for v in mc_ind["histogram"][-tail_n:]],
                },
                "volume_profile": vp,
                "zones": zones,
                "agent_packet": agent_packet,
                "monte_carlo": mc,
                "structure": struct,
                "risk": risk,
                "dcf": dcf,
                "sec": sec_summary,
                "forensic": forensic,
                "orderbook": orderbook,
                "pinescript_v6": pine,
                "pinescript_validation": pine_val,
            }
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/screener")
    def screener(offline: bool | None = Query(default=None)) -> dict[str, Any]:
        off = resolve_offline(offline)
        rows = get_multi_asset_screener(offline=off)
        return {"count": len(rows), "rows": rows}

    @app.get("/api/yield-curve")
    def yield_curve(offline: bool | None = Query(default=None)) -> dict[str, Any]:
        return get_yield_curve(offline=resolve_offline(offline))

    @app.get("/api/polymarket")
    def polymarket(limit: int = Query(default=10, ge=2, le=25), offline: bool | None = Query(default=None)) -> dict[str, Any]:
        return get_macro_prediction_markets(limit=limit, offline=resolve_offline(offline))

    @app.get("/api/wallstreet-2027")
    def wallstreet_2027() -> dict[str, Any]:
        return compute_2027_consensus_matrix()

    @app.get("/api/sentiment")
    def sentiment(offline: bool | None = Query(default=None)) -> dict[str, Any]:
        return get_fear_and_greed_index(offline=resolve_offline(offline))

    @app.get("/api/news/{symbol}")
    def news_wire(
        symbol: str,
        limit: int = Query(default=10, ge=2, le=25),
        offline: bool | None = Query(default=None),
    ) -> dict[str, Any]:
        return get_market_news_wire(symbol=symbol, limit=limit, offline=resolve_offline(offline))

    @app.get("/api/backtest/{symbol}")
    def backtest(
        symbol: str,
        strategy: str = Query(default="trend_ribbon"),
        fee_bps: float = Query(default=10.0, ge=0.0, le=200.0),
        slippage_bps: float = Query(default=5.0, ge=0.0, le=200.0),
        offline: bool | None = Query(default=None),
    ) -> dict[str, Any]:
        off = resolve_offline(offline)
        sym = symbol.upper().strip()
        is_crypto = sym.endswith("USDT")
        try:
            feed = get_crypto_candles(sym, offline=off) if is_crypto else get_equity_candles(sym, offline=off)
            res = run_strategy_backtest(
                feed["candles"],
                strategy=strategy,
                fee_bps=fee_bps,
                slippage_bps=slippage_bps,
                periods_per_year=365 if is_crypto else 252,
            )
            return {"symbol": sym, "source_mode": feed["source_mode"], **res}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/alerts")
    def list_alerts(offline: bool | None = Query(default=None)) -> dict[str, Any]:
        off = resolve_offline(offline)
        evaluated = evaluate_alerts(alert_store.list_rules(), offline=off)
        return {
            "count": len(evaluated),
            "triggered_count": sum(1 for a in evaluated if a["triggered"]),
            "alerts": evaluated,
        }

    @app.post("/api/alerts")
    def create_alert(payload: AlertCreateRequest, offline: bool | None = Query(default=None)) -> dict[str, Any]:
        try:
            rule = alert_store.add_rule(
                symbol=payload.symbol,
                condition=payload.condition,
                threshold=payload.threshold,
                note=payload.note,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        off = resolve_offline(offline)
        evaluated = evaluate_alerts(alert_store.list_rules(), offline=off)
        return {"created_id": rule.id, "count": len(evaluated), "alerts": evaluated}

    @app.delete("/api/alerts/{alert_id}")
    def delete_alert(alert_id: str) -> dict[str, Any]:
        if not alert_store.delete_rule(alert_id):
            raise HTTPException(status_code=404, detail=f"Alert '{alert_id}' not found")
        return {"deleted": True, "id": alert_id}

    @app.get("/api/orderbook/{symbol}")
    def orderbook(symbol: str, offline: bool | None = Query(default=None)) -> dict[str, Any]:
        try:
            return get_crypto_orderbook_analytics(symbol, offline=resolve_offline(offline))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/pinescript/{symbol}")
    def pinescript(symbol: str, offline: bool | None = Query(default=None)) -> dict[str, Any]:
        bundle = terminal_bundle(
            symbol,
            offline=offline,
            wacc=None,
            growth=None,
            terminal_growth=0.03,
            mc_days=30,
        )
        return {
            "symbol": bundle["symbol"],
            "validation": bundle["pinescript_validation"],
            "pinescript_v6": bundle["pinescript_v6"],
        }

    @app.get("/api/memo/{symbol}")
    def memo(symbol: str, offline: bool | None = Query(default=None)) -> dict[str, Any]:
        try:
            return generate_ic_memo(symbol, offline=resolve_offline(offline))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/dcf/{symbol}/xlsx")
    def download_dcf_xlsx(
        symbol: str,
        offline: bool | None = Query(default=None),
        wacc: float | None = Query(default=None, ge=0.04, le=0.25),
        growth: float | None = Query(default=None, ge=-0.20, le=0.50),
        terminal_growth: float = Query(default=0.03, ge=0.005, le=0.05),
    ) -> Response:
        off = resolve_offline(offline)
        sym = symbol.upper().strip()
        try:
            edata = get_equity_candles(sym, offline=off)
            quote = get_equity_quote(sym, offline=off)
            fin = get_company_financials(sym, offline=off)
            ust = get_yield_curve(offline=off)
            closes = np.array([c["close"] for c in edata["candles"]], dtype=float)
            risk = compute_full_risk_report(closes, periods_per_year=252)
            dcf = run_two_stage_dcf(
                fin,
                current_price=float(quote["price"]),
                risk_free_rate=ust["yield_10y"] / 100.0,
                beta=float(quote["beta"]),
                wacc_override=wacc,
                base_growth_override=growth,
                terminal_growth=terminal_growth,
            )
            output = BytesIO()
            export_dcf_workbook(sym, fin, dcf, risk, output)
            return Response(
                content=output.getvalue(),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename*=UTF-8''{urlquote(sym, safe='')}_Astra_DCF_Model.xlsx"},
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return app


app = create_app()
