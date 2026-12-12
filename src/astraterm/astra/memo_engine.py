"""GPT-6.3 Astra Investment Committee (IC) Research Memo engine with deterministic offline synthesis."""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

import numpy as np

from astraterm.data.crypto import get_crypto_candles, get_crypto_orderbook_analytics
from astraterm.data.equities import get_equity_candles, get_equity_quote
from astraterm.data.sec_edgar import compute_forensic_quality_flags, get_company_financials
from astraterm.data.treasury import get_yield_curve
from astraterm.data.wallstreet_2027 import compute_2027_consensus_matrix
from astraterm.quant.dcf import run_two_stage_dcf
from astraterm.quant.indicators import detect_chart_structure
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.risk import compute_full_risk_report

STABLE_SYSTEM_PREFIX = (
    "You are an Investment Committee (IC) analyst. "
    "Write crisp, numbers-first research memos grounded strictly in the provided SEC EDGAR XBRL, "
    "DCF valuation, fat-tail Monte Carlo, US Treasury yield curve, and market data. Mark snapshots clearly and treat illustrative outlooks as unverified. "
    "Never invent prices, multiples, or filings. Distinguish valuation vs momentum clearly. Not financial advice."
)


def _call_openai_compatible(
    dossier: dict[str, Any],
    model: str,
    api_key: str,
    base_url: str,
) -> str | None:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": STABLE_SYSTEM_PREFIX},
            {
                "role": "user",
                "content": (
                    "Synthesize an executive 6-section Investment Committee Memo (Verdict, Valuation & Reverse-DCF, "
                    "Forensic Accounting, Fat-Tail Risk, 2027 Macro Alignment, Bull vs Bear Debate) from this JSON dossier:\n"
                    + json.dumps(dossier, separators=(",", ":"))
                ),
            },
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            return content if isinstance(content, str) and content.strip() else None
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return None


def generate_ic_memo(
    symbol: str,
    offline: bool = False,
    model: str = "gpt-6.3-astra",
    api_key: str | None = None,
    base_url: str | None = None,
) -> dict[str, Any]:
    """Generate a full institutional IC Memo using live gpt-6.3-astra (if configured) or deterministic quant synthesis."""
    sym = symbol.upper().strip()
    is_crypto = sym.endswith("USDT")

    ust = get_yield_curve(offline=offline)
    rf = ust["yield_10y"] / 100.0
    ws27 = compute_2027_consensus_matrix()

    dcf: dict[str, Any] | None = None
    forensic: dict[str, Any] | None = None
    orderbook: dict[str, Any] | None = None

    sources = {"treasury": ust["source_mode"]}
    if is_crypto:
        cdata = get_crypto_candles(sym, offline=offline)
        candles = cdata["candles"]
        closes = np.array([c["close"] for c in candles], dtype=float)
        spot = float(cdata["price"])
        sources["market"] = cdata["source_mode"]
        name = f"{sym.replace('USDT', '')} / USD Spot"
        risk = compute_full_risk_report(closes, periods_per_year=365)
        orderbook = get_crypto_orderbook_analytics(sym, offline=offline)
        sources["orderbook"] = orderbook["source_mode"]
    else:
        edata = get_equity_candles(sym, offline=offline)
        q = get_equity_quote(sym, offline=offline)
        candles = edata["candles"]
        closes = np.array([c["close"] for c in candles], dtype=float)
        spot = float(q["price"])
        sources.update(market=q["source_mode"], candles=edata["source_mode"])
        name = q["name"]
        risk = compute_full_risk_report(closes, periods_per_year=252)
        try:
            fin = get_company_financials(sym, offline=offline)
            sources["sec"] = fin["source_mode"]
            forensic = compute_forensic_quality_flags(fin)
            dcf = run_two_stage_dcf(fin, current_price=spot, risk_free_rate=rf, beta=q["beta"])
        except (KeyError, ValueError):
            dcf = None
            forensic = None

    mc = simulate_price_cone(closes, horizon_days=30, n_paths=1000, model="student_t", seed=42)
    struct = detect_chart_structure(candles)

    # Determine deterministic institutional stance
    bull_points: list[str] = []
    bear_points: list[str] = []

    if dcf:
        upside = dcf["upside_base_pct"]
        if upside > 10:
            bull_points.append(f"Base DCF fair value ${dcf['scenarios']['base']['implied_share_price']:.2f} offers {upside:+.1f}% upside vs spot ${spot:.2f}.")
        else:
            bear_points.append(f"Market price ${spot:.2f} implies {dcf['reverse_dcf_implied_cagr_pct']:.1f}% 5Y FCF CAGR (vs base model {dcf['scenarios']['base']['fcf_cagr_pct']:.1f}%).")
    if forensic:
        if forensic["quality_score_100"] >= 80:
            bull_points.append(f"Audited SEC XBRL quality score {forensic['quality_score_100']}/100 (FCF/NI={forensic['fcf_to_net_income']:.2f}x, net cash ${forensic['net_cash_b']:+.1f}B).")
        else:
            bear_points.append(f"Forensic accounting quality score {forensic['quality_score_100']}/100 requires close capex & margin monitoring.")

    if struct["trend_bias"] == "BULLISH":
        bull_points.append(f"Price structure bullish above EMA20 (${struct['ema_20']:.2f}) and 20D VWAP (${struct['vwap_20']:.2f}); RSI={struct['rsi_14']:.1f}.")
    else:
        bear_points.append(f"Price structure in {struct['trend_bias']} mode (RSI={struct['rsi_14']:.1f}, support=${struct['support_zone']:.2f}).")

    if risk["deflated_sharpe_prob"] >= 0.70:
        bull_points.append(f"Risk-adjusted alpha holds up after multiple-testing penalty: Sharpe={risk['sharpe_ratio']:.2f}, DSR prob={risk['deflated_sharpe_prob']*100:.1f}%.")
    else:
        bear_points.append(f"Deflated Sharpe probability ({risk['deflated_sharpe_prob']*100:.1f}% across 20 trials) warns against over-sizing on raw momentum.")

    bear_points.append(f"Fat-tail 95% 1-day Cornish-Fisher VaR is {risk['cornish_fisher_var_95_pct']:.2f}% (30D Student-t P5 tail = ${mc['p5_terminal_price']:.2f}).")
    bull_points.append(f"Macro backdrop: US 10Y at {ust['yield_10y']:.2f}% ({ust['curve_regime']} curve, 2s10s={ust['spread_2s10s_bps']:+.1f} bps).")

    if dcf and dcf["upside_base_pct"] >= 12.0 and risk["sharpe_ratio"] >= 0.5:
        stance = "CONSTRUCTIVE / ACCUMULATE ON PULLBACKS"
    elif dcf and dcf["upside_base_pct"] <= -15.0:
        stance = "HOLD / VALUATION-DISCIPLINED TRIM"
    elif struct["trend_bias"] == "BULLISH" and risk["sharpe_ratio"] > 0.6:
        stance = "TACTICAL OVERWEIGHT (TREND-FOLLOWING)"
    else:
        stance = "NEUTRAL / WAIT FOR ASYMMETRIC ENTRY"

    dossier = {
        "symbol": sym,
        "name": name,
        "spot_price": spot,
        "stance": stance,
        "dcf_summary": dcf,
        "forensic_summary": forensic,
        "risk_summary": risk,
        "monte_carlo_30d": {k: v for k, v in mc.items() if k != "cone"},
        "chart_structure": struct,
        "orderbook_summary": {k: v for k, v in orderbook.items() if not k.startswith("levels_")} if orderbook else None,
        "macro_treasury": {k: v for k, v in ust.items() if k not in ("curve", "comparison_curve")},
        "sources": sources,
    }

    key = api_key or os.environ.get("OPENAI_API_KEY")
    endpoint_base = base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    llm_narrative: str | None = None
    engine_mode = "deterministic_quant_synthesis"

    if key and not offline:
        llm_narrative = _call_openai_compatible(dossier, model=model, api_key=key, base_url=endpoint_base)
        if llm_narrative:
            engine_mode = f"live_llm:{model}"

    if not llm_narrative:
        val_line = (
            f"Base DCF Fair Value: ${dcf['scenarios']['base']['implied_share_price']:.2f} "
            f"({dcf['upside_base_pct']:+.1f}% vs spot ${spot:.2f}) | "
            f"Prob-Weighted: ${dcf['probability_weighted_price']:.2f} | "
            f"Reverse-DCF Implied 5Y FCF CAGR: {dcf['reverse_dcf_implied_cagr_pct']:.1f}%."
            if dcf
            else f"Spot Price: ${spot:.2f} | Orderbook Microprice: ${orderbook['microprice']:.2f} (spread {orderbook['spread_bps']:.2f} bps, imbalance {orderbook['depth_imbalance']:+.2f})."
            if orderbook
            else f"Spot Price: ${spot:.2f} | No usable SEC DCF for this instrument."
        )
        llm_narrative = (
            f"# INVESTMENT COMMITTEE MEMO — {sym} ({name})\n\n"
            f"**Stance:** {stance}\n\n"
            f"## 1. Valuation & Market Pricing\n{val_line}\n\n"
            f"## 2. Quantitative Risk & 30-Day Student-t Cone (1,000 Paths)\n"
            f"- Annualized Vol: {risk['annualized_vol_pct']:.1f}% | Sharpe: {risk['sharpe_ratio']:.2f} | Sortino: {risk['sortino_ratio']:.2f} | Max DD: {risk['max_drawdown_pct']:.1f}%\n"
            f"- 95% 1D Cornish-Fisher VaR: {risk['cornish_fisher_var_95_pct']:.2f}% | CVaR: {risk['cvar_95_pct']:.2f}% | Quarter-Kelly Cap: {risk['quarter_kelly_size_pct']:.2f}%\n"
            f"- 30D Cone (df={mc['calibrated_student_t_df']:.1f}): P05=${mc['p5_terminal_price']:.2f} | Median=${mc['median_terminal_price']:.2f} | P95=${mc['p95_terminal_price']:.2f} (P>Spot: {mc['prob_above_spot_pct']:.1f}%)\n\n"
            f"## 3. Macro & Wall Street 2027 Regime\n"
            f"- US Treasury 2Y={ust['yield_2y']:.2f}%, 10Y={ust['yield_10y']:.2f}%, 2s10s={ust['spread_2s10s_bps']:+.1f} bps ({ust['curve_regime']}), Indicative 12M recession model={ust['recession_prob_12m_pct']:.1f}%\n"
            f"- Unverified 2027 scenario sample: {ws27['most_crowded_trade']} | Most Divided: {ws27['highest_dispersion_asset']}\n\n"
            f"## 4. Bull Case\n" + "\n".join(f"- {b}" for b in bull_points) + "\n\n"
            f"## 5. Bear Case & Key Risks\n" + "\n".join(f"- {b}" for b in bear_points) + "\n\n"
            f"## 6. Actionable Technical Levels\n"
            f"- Support Zone: ${struct['support_zone']:.2f} | 20D VWAP: ${struct['vwap_20']:.2f} | Resistance Zone: ${struct['resistance_zone']:.2f}\n"
        )

    warning = None
    if key and not offline and engine_mode == "deterministic_quant_synthesis":
        warning = "Model request failed or returned no text. Showing the local calculation."
    source_mode = next(iter(sources.values())) if len(set(sources.values())) == 1 else "mixed"
    source_line = "Data sources: " + ", ".join(f"{k}={v}" for k, v in sources.items())
    return {
        "symbol": sym,
        "name": name,
        "source_mode": source_mode,
        "sources": sources,
        "warning": warning,
        "model": model,
        "engine_mode": engine_mode,
        "stance": stance,
        "spot_price": spot,
        "bull_points": bull_points,
        "bear_points": bear_points,
        "markdown": (f"{warning}\n\n" if warning else "") + llm_narrative + "\n\n" + source_line,
        "dossier": dossier,
    }
