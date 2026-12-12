"""Zero-key Polymarket Gamma API macro & prediction-market odds connector + arbitrage scanner."""
from __future__ import annotations

import json
from typing import Any

from astraterm.data._http import WEB_HEADERS, cached_get_json, load_snapshot


MACRO_KEYWORDS = (
    "fed", "rate", "recession", "inflation", "cpi", "gdp", "tariff", "treasury",
    "bitcoin", "btc", "eth", "gold", "oil", "s&p", "nasdaq", "nvda", "openai",
    "china", "taiwan", "iran", "russia", "ukraine", "election", "senate", "ipo", "bank", "yield",
)
NOVELTY_BLOCKLIST = ("jesus", "lebron", "oprah", "taylor swift", "kardashian", "minecraft")


def get_macro_prediction_markets(
    limit: int = 12,
    offline: bool = False,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """Fetch highest-volume active institutional macro & geopolitics Polymarket contracts."""
    markets: list[dict[str, Any]] = []
    source_mode = "offline_snapshot"

    if not offline:
        try:
            url = (
                "https://gamma-api.polymarket.com/markets?"
                "limit=120&active=true&closed=false&order=volumeNum&ascending=false"
            )
            raw = cached_get_json(url, headers=WEB_HEADERS, timeout=timeout, ttl=120.0)
            scored: list[tuple[bool, int, float, dict[str, Any]]] = []
            for m in raw:
                q_text = m.get("question") or ""
                ql = q_text.lower()
                if any(b in ql for b in NOVELTY_BLOCKLIST):
                    continue
                prices_raw = m.get("outcomePrices")
                outcomes_raw = m.get("outcomes")
                prices = json.loads(prices_raw) if isinstance(prices_raw, str) else (prices_raw or [])
                outcomes = json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else (outcomes_raw or [])
                if len(prices) != 2 or sorted(outcomes) != ["No", "Yes"]:
                    continue
                p_float = [round(float(x), 4) for x in prices]
                vol = round(float(m.get("volumeNum") or m.get("volume") or 0), 2)
                kw_hits = sum(1 for k in MACRO_KEYWORDS if k in ql)
                scored.append(
                    (
                        kw_hits > 0,
                        kw_hits,
                        vol,
                        {
                            "id": str(m.get("id")),
                            "question": q_text,
                            "slug": m.get("slug") or "",
                            "outcomes": outcomes,
                            "prices": p_float,
                            "yes_prob_pct": round(p_float[outcomes.index("Yes")] * 100.0, 1),
                            "volume_usd": vol,
                            "liquidity_usd": round(float(m.get("liquidityNum") or m.get("liquidity") or 0), 2),
                            "end_date": (m.get("endDate") or "")[:10],
                        },
                    )
                )
            scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
            markets = [x[3] for x in scored[:limit]]
            if markets:
                source_mode = "live"
        except Exception:
            markets = []

    if not markets:
        snap = load_snapshot("polymarket_macro.json")
        for m in snap[:limit]:
            row = dict(m)
            row["yes_prob_pct"] = round(float(row["prices"][row["outcomes"].index("Yes")]) * 100.0, 1)
            markets.append(row)
        source_mode = "offline_snapshot"

    arb = scan_outcome_arbitrage(markets)
    return {
        "count": len(markets),
        "markets": markets,
        "arbitrage_alerts": arb,
        "source_mode": source_mode,
    }


def scan_outcome_arbitrage(
    markets: list[dict[str, Any]],
    fee_bps: float = 50.0,
) -> list[dict[str, Any]]:
    """Detect mispriced binary/multi-outcome contracts where sum(p_i) deviates from 1.00 beyond fee threshold."""
    threshold = fee_bps / 10_000.0
    alerts: list[dict[str, Any]] = []
    for m in markets:
        prices = [float(p) for p in m.get("prices", [])]
        if len(prices) < 2:
            continue
        prob_sum = sum(prices)
        deviation = prob_sum - 1.0
        if abs(deviation) > threshold:
            alerts.append(
                {
                    "id": m.get("id"),
                    "question": m.get("question"),
                    "prob_sum": round(prob_sum, 4),
                    "edge_bps": round(abs(deviation) * 10_000.0, 1),
                    "direction": "SHORT_ALL_OVERROUND" if deviation > 0 else "LONG_ALL_UNDERROUND",
                }
            )
    return sorted(alerts, key=lambda x: x["edge_bps"], reverse=True)
