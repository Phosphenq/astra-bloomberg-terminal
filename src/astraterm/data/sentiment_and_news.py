"""Zero-key Market Sentiment, Composite Fear & Greed Index, Crypto Dominance & Breaking Financial Wire."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote as urlquote

import numpy as np

from astraterm.data._http import cached_get_json, cached_get_text, load_snapshot
from astraterm.data.equities import get_equity_candles
from astraterm.data.sec_edgar import get_recent_filings
from astraterm.data.treasury import get_yield_curve

FNG_URL = "https://api.alternative.me/fng/?limit=14"
COINGECKO_GLOBAL_URL = "https://api.coingecko.com/api/v3/global"
YAHOO_RSS_URL = "https://feeds.finance.yahoo.com/rss/2.0/headline?s={symbols}&region=US&lang=en-US"

BULLISH_TERMS = (
    "surge", "rally", "beat", "beats", "upgrade", "record", "growth", "bull",
    "soar", "jump", "breakout", "buyback", "expands", "higher", "gain", "outperform",
)
BEARISH_TERMS = (
    "drop", "plunge", "miss", "downgrade", "cut", "cuts", "warning", "selloff",
    "slump", "recession", "lawsuit", "probe", "fall", "falls", "fear", "crash", "risk",
)


def _classify_fng(score: float) -> str:
    if score < 25.0:
        return "EXTREME FEAR"
    if score < 45.0:
        return "FEAR"
    if score <= 55.0:
        return "NEUTRAL"
    if score < 75.0:
        return "GREED"
    return "EXTREME GREED"


def _clamp100(val: float) -> float:
    return round(float(max(0.0, min(100.0, val))), 1)


def _tag_headline(title: str) -> str:
    words = set(re.findall(r"[a-z]+", title.lower()))
    b_hits = sum(1 for w in BULLISH_TERMS if w in words)
    s_hits = sum(1 for w in BEARISH_TERMS if w in words)
    if b_hits > s_hits:
        return "BULLISH"
    if s_hits > b_hits:
        return "BEARISH"
    return "MACRO"


def get_fear_and_greed_index(offline: bool = False) -> dict[str, Any]:
    """Compute a transparent 5-factor Cross-Asset Fear & Greed Index (0-100) + Crypto F&G & BTC Dominance."""
    snap = load_snapshot("sentiment_and_news.json")
    sources: dict[str, str] = {}

    # 1. Crypto Fear & Greed (Alternative.me)
    crypto_fng = snap["crypto_fng"]
    sources["crypto_fng"] = "offline_snapshot"
    if not offline:
        try:
            raw_fng = cached_get_json(FNG_URL, ttl=600)
            items = raw_fng.get("data", [])
            if items:
                hist = [
                    {
                        "value": int(x["value"]),
                        "classification": str(x.get("value_classification", "")),
                        "timestamp": int(x.get("timestamp", 0)),
                    }
                    for x in items[:14]
                ]
                crypto_fng = {
                    "score": hist[0]["value"],
                    "label": hist[0]["classification"],
                    "history_14d": hist,
                }
                sources["crypto_fng"] = "live"
        except Exception:
            pass

    # 2. Crypto Global Dominance (CoinGecko)
    crypto_global = snap["crypto_global"]
    sources["crypto_global"] = "offline_snapshot"
    if not offline:
        try:
            raw_cg = cached_get_json(COINGECKO_GLOBAL_URL, ttl=600)
            d = raw_cg.get("data", {})
            dom = d.get("market_cap_percentage", {})
            if "btc" in dom:
                crypto_global = {
                    "btc_dominance_pct": round(float(dom["btc"]), 2),
                    "eth_dominance_pct": round(float(dom.get("eth", 0.0)), 2),
                    "total_market_cap_t": round(float(d.get("total_market_cap", {}).get("usd", 0.0)) / 1e12, 2),
                    "total_volume_24h_b": round(float(d.get("total_volume", {}).get("usd", 0.0)) / 1e9, 2),
                    "market_cap_change_24h_pct": round(float(d.get("market_cap_change_percentage_24h_usd", 0.0)), 2),
                }
                sources["crypto_global"] = "live"
        except Exception:
            pass

    # 3. Cross-asset market factors (VIX, SPY momentum, SPY vs TLT/GLD safe-haven spread, US Treasury)
    vix_data = get_equity_candles("^VIX", offline=offline)
    spy_data = get_equity_candles("SPY", offline=offline)
    tlt_data = get_equity_candles("TLT", offline=offline)
    gld_data = get_equity_candles("GLD", offline=offline)
    ust = get_yield_curve(offline=offline)

    sources["vix"] = vix_data["source_mode"]
    sources["equities"] = spy_data["source_mode"]
    sources["tlt"] = tlt_data["source_mode"]
    sources["gld"] = gld_data["source_mode"]
    sources["treasury"] = ust["source_mode"]

    vix_closes = np.array([c["close"] for c in vix_data["candles"]], dtype=float)
    vix_spot = float(vix_closes[-1])
    vix_pctile = float(np.mean(vix_closes <= vix_spot))  # high VIX => fear (low score)
    vix_score = _clamp100((1.0 - vix_pctile) * 100.0)

    spy_closes = np.array([c["close"] for c in spy_data["candles"]], dtype=float)
    spy_ma50 = float(np.mean(spy_closes[-50:])) if spy_closes.size >= 50 else float(np.mean(spy_closes))
    spy_dev_pct = ((float(spy_closes[-1]) / spy_ma50) - 1.0) * 100.0 if spy_ma50 > 0 else 0.0
    momentum_score = _clamp100(50.0 + spy_dev_pct * 7.5)

    tlt_closes = np.array([c["close"] for c in tlt_data["candles"]], dtype=float)
    gld_closes = np.array([c["close"] for c in gld_data["candles"]], dtype=float)
    lb = min(20, spy_closes.size - 1, tlt_closes.size - 1, gld_closes.size - 1)
    spy_20d = (spy_closes[-1] / spy_closes[-1 - lb] - 1.0) * 100.0 if lb > 0 else 0.0
    haven_20d = (
        0.5 * (tlt_closes[-1] / tlt_closes[-1 - lb] - 1.0)
        + 0.5 * (gld_closes[-1] / gld_closes[-1 - lb] - 1.0)
    ) * 100.0 if lb > 0 else 0.0
    safe_haven_spread = spy_20d - haven_20d
    safe_haven_score = _clamp100(50.0 + safe_haven_spread * 6.0)

    spread_2s10s = float(ust["spread_2s10s_bps"])
    curve_score = _clamp100(50.0 + spread_2s10s * 0.45 - max(0.0, float(ust["recession_prob_12m_pct"]) - 20.0) * 0.6)

    crypto_score = _clamp100(float(crypto_fng["score"]))

    composite = round(
        0.25 * vix_score
        + 0.25 * momentum_score
        + 0.20 * safe_haven_score
        + 0.15 * curve_score
        + 0.15 * crypto_score,
        1,
    )

    factors = [
        {
            "key": "vix_regime",
            "label": "CBOE VIX Stress",
            "score_100": vix_score,
            "reading": f"VIX {vix_spot:.2f}",
            "bias": _classify_fng(vix_score),
        },
        {
            "key": "equity_momentum",
            "label": "S&P 500 Momentum (vs 50D)",
            "score_100": momentum_score,
            "reading": f"{spy_dev_pct:+.2f}%",
            "bias": _classify_fng(momentum_score),
        },
        {
            "key": "safe_haven",
            "label": "Risk-On vs Safe Havens (20D)",
            "score_100": safe_haven_score,
            "reading": f"SPY-Haven {safe_haven_spread:+.1f}%",
            "bias": _classify_fng(safe_haven_score),
        },
        {
            "key": "yield_curve",
            "label": "US Treasury Curve (2s10s)",
            "score_100": curve_score,
            "reading": f"{spread_2s10s:+.1f} bps",
            "bias": _classify_fng(curve_score),
        },
        {
            "key": "crypto_appetite",
            "label": "Crypto Fear & Greed",
            "score_100": crypto_score,
            "reading": f"{int(crypto_fng['score'])} ({crypto_fng['label']})",
            "bias": _classify_fng(crypto_score),
        },
    ]

    unique_modes = set(sources.values())
    if unique_modes == {"live"}:
        mode = "live"
    elif unique_modes == {"offline_snapshot"}:
        mode = "offline_snapshot"
    else:
        mode = "mixed"

    return {
        "composite_score": composite,
        "classification": _classify_fng(composite),
        "vix_spot": round(vix_spot, 2),
        "btc_dominance_pct": crypto_global["btc_dominance_pct"],
        "eth_dominance_pct": crypto_global["eth_dominance_pct"],
        "crypto_market_cap_t": crypto_global["total_market_cap_t"],
        "crypto_volume_24h_b": crypto_global["total_volume_24h_b"],
        "crypto_fng": crypto_fng,
        "factors": factors,
        "sources": sources,
        "source_mode": mode,
    }


def get_market_news_wire(symbol: str = "NVDA", limit: int = 10, offline: bool = False) -> dict[str, Any]:
    """Fetch live zero-key Yahoo Finance RSS headlines merged with recent SEC EDGAR filings."""
    sym = symbol.upper().strip()
    rss_sym = sym.replace("USDT", "-USD") if sym.endswith("USDT") else sym
    snap = load_snapshot("sentiment_and_news.json")
    items: list[dict[str, Any]] = []

    if not offline:
        try:
            url = YAHOO_RSS_URL.format(symbols=urlquote(f"{rss_sym},SPY", safe=","))
            xml_text = cached_get_text(url, ttl=300)
            root = ET.fromstring(xml_text)
            for node in root.findall(".//item"):
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip()
                pub = (node.findtext("pubDate") or "").strip()
                if title:
                    items.append(
                        {
                            "title": title,
                            "url": link,
                            "published": pub[:25],
                            "source": "Yahoo Finance RSS",
                            "source_mode": "live",
                            "sentiment_tag": _tag_headline(title),
                        }
                    )
        except Exception:
            items = []

    if not items:
        for h in snap.get("headlines", []):
            items.append(
                {
                    "title": h["title"],
                    "url": h["url"],
                    "published": h.get("published", "")[:25],
                    "source": h.get("source", "Snapshot Wire"),
                    "source_mode": "offline_snapshot",
                    "sentiment_tag": _tag_headline(h["title"]),
                }
            )

    # Merge official SEC filings for covered US equities
    if not sym.endswith("USDT") and not sym.startswith("^"):
        try:
            filings = get_recent_filings(sym, limit=3, offline=offline)
            for fl in reversed(filings):
                items.insert(
                    0,
                    {
                        "title": f"SEC {fl['form']} Filing ({sym}): {fl.get('description') or 'Official EDGAR Archive'}",
                        "url": fl["url"],
                        "published": fl["filing_date"],
                        "source": "SEC EDGAR",
                        "source_mode": fl["source_mode"],
                        "sentiment_tag": "FILING",
                    },
                )
        except Exception:
            pass

    items = items[: max(1, int(limit))]
    modes = {item["source_mode"] for item in items}
    source_mode = "mixed" if len(modes) > 1 else next(iter(modes), "offline_snapshot")
    n = len(items)
    bull = sum(1 for x in items if x["sentiment_tag"] == "BULLISH")
    bear = sum(1 for x in items if x["sentiment_tag"] == "BEARISH")
    neu = n - bull - bear

    return {
        "symbol": sym,
        "count": n,
        "source_mode": source_mode,
        "sentiment_summary": {
            "bullish_pct": round(bull / n * 100.0, 1) if n else 0.0,
            "bearish_pct": round(bear / n * 100.0, 1) if n else 0.0,
            "neutral_pct": round(neu / n * 100.0, 1) if n else 0.0,
        },
        "items": items,
    }
