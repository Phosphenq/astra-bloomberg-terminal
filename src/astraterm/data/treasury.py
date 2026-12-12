"""Zero-key official US Treasury Yield Curve connector & Estrella-Mishkin recession probability model."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime
from math import isfinite
from typing import Any

from scipy.stats import norm

from astraterm.data._http import WEB_HEADERS, cached_get_text, load_snapshot

TENOR_ORDER = [
    ("1 Mo", 1 / 12),
    ("2 Mo", 2 / 12),
    ("3 Mo", 3 / 12),
    ("6 Mo", 0.5),
    ("1 Yr", 1.0),
    ("2 Yr", 2.0),
    ("3 Yr", 3.0),
    ("5 Yr", 5.0),
    ("7 Yr", 7.0),
    ("10 Yr", 10.0),
    ("20 Yr", 20.0),
    ("30 Yr", 30.0),
]


def _estrella_mishkin_recession_prob(spread_3m10y_pct: float) -> float:
    """NY Fed / Estrella-Mishkin (1998) probit recession probability from 10Y - 3M Treasury spread (%)."""
    z = -0.6045 - 0.7374 * spread_3m10y_pct
    return float(norm.cdf(z) * 100.0)


def _classify_regime(spread_2s10s_bps: float, spread_3m10y_bps: float) -> str:
    if spread_2s10s_bps < -10 or spread_3m10y_bps < -15:
        return "INVERTED"
    if spread_2s10s_bps < 25:
        return "FLAT"
    if spread_2s10s_bps < 100:
        return "NORMAL"
    return "STEEP"


def get_yield_curve(offline: bool = False, timeout: float = 10.0) -> dict[str, Any]:
    """Fetch live US Treasury daily yield curve (1M to 30Y) with 2s10s, 3m10y, and recession prob."""
    raw_data: dict[str, Any] | None = None
    source_mode = "offline_snapshot"

    if not offline:
        try:
            year = date.today().year
            url = (
                "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&"
                f"field_tdr_date_value={year}&page&_format=csv"
            )
            text = cached_get_text(url, headers=WEB_HEADERS, timeout=timeout, ttl=900.0)
            rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))
            rows.sort(key=lambda row: datetime.strptime(row["Date"], "%m/%d/%Y"), reverse=True)
            if rows:
                tenors = [t[0] for t in TENOR_ORDER]

                def parse_row(r: dict[str, str]) -> dict[str, Any]:
                    return {
                        "date": r["Date"],
                        "yields": {t: float(r[t]) for t in tenors if r.get(t, "").strip()},
                    }

                raw_data = {
                    "latest": parse_row(rows[0]),
                    "one_month_ago": parse_row(rows[min(21, len(rows) - 1)]),
                    "six_months_ago": parse_row(rows[min(125, len(rows) - 1)]),
                    "year_start": parse_row(rows[-1]),
                }
                yields = raw_data["latest"]["yields"]
                if not all(isfinite(yields[k]) for k in ("3 Mo", "2 Yr", "10 Yr", "30 Yr")):
                    raise ValueError("Missing or non-finite benchmark yield.")
                source_mode = "live"
        except Exception:
            raw_data = None

    if raw_data is None:
        raw_data = load_snapshot("treasury_yield_curve.json")
        source_mode = "offline_snapshot"

    latest = raw_data["latest"]
    y = latest["yields"]
    y3m = float(y["3 Mo"])
    y2 = float(y["2 Yr"])
    y10 = float(y["10 Yr"])
    y30 = float(y["30 Yr"])

    spread_2s10s_bps = round((y10 - y2) * 100.0, 1)
    spread_3m10y_bps = round((y10 - y3m) * 100.0, 1)
    spread_2s30s_bps = round((y30 - y2) * 100.0, 1)
    recession_prob = round(_estrella_mishkin_recession_prob(y10 - y3m), 1)
    regime = _classify_regime(spread_2s10s_bps, spread_3m10y_bps)

    curve_points = [
        {"tenor": label, "years": yrs, "yield_pct": float(y[label])}
        for label, yrs in TENOR_ORDER
        if label in y
    ]
    prev_y = raw_data.get("year_start", {}).get("yields", {})
    prev_points = [
        {"tenor": label, "years": yrs, "yield_pct": float(prev_y[label])}
        for label, yrs in TENOR_ORDER
        if label in prev_y
    ]

    return {
        "as_of_date": latest["date"],
        "comparison_date": raw_data.get("year_start", {}).get("date", ""),
        "yield_3m": round(y3m, 3),
        "yield_2y": round(y2, 3),
        "yield_10y": round(y10, 3),
        "yield_30y": round(y30, 3),
        "spread_2s10s_bps": spread_2s10s_bps,
        "spread_3m10y_bps": spread_3m10y_bps,
        "spread_2s30s_bps": spread_2s30s_bps,
        "curve_regime": regime,
        "recession_prob_12m_pct": recession_prob,
        "curve": curve_points,
        "comparison_curve": prev_points,
        "source_mode": source_mode,
    }
