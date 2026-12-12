"""Wall Street 2027 18-Bank Primary-Source Institutional Global Investment Outlook Engine."""
from __future__ import annotations

from statistics import median
from typing import Any

from astraterm.data._http import load_snapshot

ASSET_CLASSES = [
    ("equities_us", "US Equities"),
    ("equities_ex_us", "Global Ex-US Equities"),
    ("duration_ust", "US Treasury Duration"),
    ("credit", "Investment-Grade & Credit"),
    ("gold_commodities", "Gold & Real Assets"),
    ("ai_infrastructure", "AI & Power Infrastructure"),
]


def list_bank_outlooks(asset_filter: str | None = None, stance_filter: str | None = None) -> list[dict[str, Any]]:
    """Return structured 2027 outlook entries across 18 primary-source-cited institutions."""
    banks: list[dict[str, Any]] = load_snapshot("wallstreet_2027_outlooks.json")
    out = banks
    if asset_filter:
        key = asset_filter.lower().strip()
        alias = {
            "us": "equities_us",
            "equities": "equities_us",
            "ex_us": "equities_ex_us",
            "international": "equities_ex_us",
            "rates": "duration_ust",
            "bonds": "duration_ust",
            "duration": "duration_ust",
            "credit": "credit",
            "gold": "gold_commodities",
            "commodities": "gold_commodities",
            "ai": "ai_infrastructure",
        }.get(key, key)
        if stance_filter:
            sf = stance_filter.lower().strip()
            out = [b for b in out if b.get("stances", {}).get(alias, "").lower() == sf]
        else:
            out = [b for b in out if alias in b.get("stances", {})]
    return out


def compute_2027_consensus_matrix() -> dict[str, Any]:
    """Aggregate Overweight / Neutral / Underweight percentages & published targets across 18 institutions."""
    banks = list_bank_outlooks()
    total = len(banks)
    matrix: list[dict[str, Any]] = []

    for key, label in ASSET_CLASSES:
        ow = sum(1 for b in banks if b["stances"].get(key) == "Overweight")
        neu = sum(1 for b in banks if b["stances"].get(key) == "Neutral")
        uw = sum(1 for b in banks if b["stances"].get(key) == "Underweight")
        ow_pct = round(ow / total * 100.0, 1) if total else 0.0
        neu_pct = round(neu / total * 100.0, 1) if total else 0.0
        uw_pct = round(uw / total * 100.0, 1) if total else 0.0
        net_score = round((ow - uw) / total * 100.0, 1) if total else 0.0

        if ow_pct >= 65.0:
            consensus = "HIGH-CONVICTION OVERWEIGHT"
        elif ow_pct >= 45.0:
            consensus = "MODERATE OVERWEIGHT"
        elif uw_pct >= 40.0:
            consensus = "UNDERWEIGHT / CAUTIOUS"
        else:
            consensus = "DIVIDED / DISPERSED"

        contrarians = [
            b["bank"]
            for b in banks
            if (ow_pct >= 50.0 and b["stances"].get(key) == "Underweight")
            or (uw_pct >= 35.0 and b["stances"].get(key) == "Overweight")
        ]

        matrix.append(
            {
                "asset_key": key,
                "asset_label": label,
                "overweight_count": ow,
                "neutral_count": neu,
                "underweight_count": uw,
                "overweight_pct": ow_pct,
                "neutral_pct": neu_pct,
                "underweight_pct": uw_pct,
                "net_bullish_score": net_score,
                "consensus_label": consensus,
                "contrarian_banks": contrarians,
            }
        )

    sp500_targets = [
        {"bank": b["bank"], "target": int(b["published_targets"]["sp500_2027"])}
        for b in banks
        if isinstance(b.get("published_targets"), dict) and "sp500_2027" in b["published_targets"]
    ]
    gold_targets = [
        {"bank": b["bank"], "target": int(b["published_targets"]["gold_oz_usd"])}
        for b in banks
        if isinstance(b.get("published_targets"), dict) and "gold_oz_usd" in b["published_targets"]
    ]
    sp_vals = [x["target"] for x in sp500_targets]
    gd_vals = [x["target"] for x in gold_targets]

    most_crowded = max(matrix, key=lambda x: x["overweight_pct"])
    most_divided = min(matrix, key=lambda x: abs(x["net_bullish_score"]))
    return {
        "source_mode": "primary_source_cited",
        "source_note": (
            "18 linked institutional publications. Target statistics use only the subset with cited point forecasts. "
            "Categorical OW/NEU/UW scenario buckets and summaries are illustrative normalizations and unverified "
            "against a single house standard - verify exact wording in each linked report."
        ),
        "bank_count": total,
        "matrix": matrix,
        "most_crowded_trade": f"{most_crowded['asset_label']} ({most_crowded['overweight_pct']}% Overweight)",
        "highest_dispersion_asset": f"{most_divided['asset_label']} (net score {most_divided['net_bullish_score']:+.1f}%)",
        "target_dispersion": {
            "sp500_2027": {
                "count": len(sp_vals),
                "min": min(sp_vals) if sp_vals else None,
                "median": int(median(sp_vals)) if sp_vals else None,
                "max": max(sp_vals) if sp_vals else None,
                "by_bank": sp500_targets,
            },
            "gold_oz_usd_2027": {
                "count": len(gd_vals),
                "min": min(gd_vals) if gd_vals else None,
                "median": int(median(gd_vals)) if gd_vals else None,
                "max": max(gd_vals) if gd_vals else None,
                "by_bank": gold_targets,
            },
        },
        "banks": banks,
    }
