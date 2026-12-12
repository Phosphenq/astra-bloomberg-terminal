"""Zero-key equities, ETFs, and macro indices connector (Yahoo Finance v8 + offline snapshot)."""
from __future__ import annotations

import math
import time
from typing import Any

import numpy as np

from astraterm.data._http import WEB_HEADERS, cached_get_json, load_snapshot

DEFAULT_SCREENER_SYMBOLS = [
    "NVDA",
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "META",
    "TSLA",
    "SPY",
    "QQQ",
    "GLD",
    "TLT",
]

SECTOR_MAP = {
    "NVDA": "Semiconductors / AI",
    "AAPL": "Consumer Technology",
    "MSFT": "Enterprise Cloud & AI",
    "GOOGL": "Search & Cloud AI",
    "AMZN": "Cloud & E-Commerce",
    "META": "Digital Ads & AI",
    "TSLA": "EV, Energy & Autonomy",
    "SPY": "US Large-Cap Index",
    "QQQ": "Nasdaq-100 Index",
    "GLD": "Gold Bullion ETF",
    "TLT": "20Y+ US Treasury ETF",
    "^VIX": "CBOE Volatility Index",
}

BETA_DEFAULTS = {
    "NVDA": 1.65,
    "AAPL": 1.18,
    "MSFT": 1.05,
    "GOOGL": 1.12,
    "AMZN": 1.22,
    "META": 1.28,
    "TSLA": 1.85,
    "SPY": 1.00,
    "QQQ": 1.18,
    "GLD": 0.12,
    "TLT": -0.15,
    "^VIX": -2.50,
}


def _fetch_live_yahoo(symbol: str, range_: str = "1y", interval: str = "1d", timeout: float = 8.0) -> dict[str, Any]:
    enc = symbol.upper().replace("^", "%5E")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{enc}?interval={interval}&range={range_}"
    data = cached_get_json(url, headers=WEB_HEADERS, timeout=timeout)
    res = data["chart"]["result"][0]
    meta = res["meta"]
    ts = res.get("timestamp") or []
    quote = res["indicators"]["quote"][0]
    candles: list[dict[str, Any]] = []
    for i, t in enumerate(ts):
        o, h, l, c = quote["open"][i], quote["high"][i], quote["low"][i], quote["close"][i]
        v = quote["volume"][i] or 0
        if None in (o, h, l, c):
            continue
        candles.append(
            {
                "timestamp": int(t),
                "date": time.strftime("%Y-%m-%d", time.gmtime(t)),
                "open": round(float(o), 4),
                "high": round(float(h), 4),
                "low": round(float(l), 4),
                "close": round(float(c), 4),
                "volume": int(v),
            }
        )
    if not candles:
        raise ValueError(f"No candle data returned for {symbol}")
    price = float(meta.get("regularMarketPrice") or candles[-1]["close"])
    prev_close = float(candles[-2]["close"]) if len(candles) >= 2 else float(meta.get("chartPreviousClose") or price)
    return {
        "symbol": symbol.upper(),
        "name": meta.get("longName") or meta.get("shortName") or symbol.upper(),
        "exchange": meta.get("fullExchangeName") or meta.get("exchangeName") or "US",
        "currency": meta.get("currency") or "USD",
        "sector": SECTOR_MAP.get(symbol.upper(), "Global Equities"),
        "regular_market_price": round(price, 4),
        "previous_close": round(prev_close, 4),
        "fifty_two_week_high": round(float(meta.get("fiftyTwoWeekHigh") or max(x["high"] for x in candles)), 4),
        "fifty_two_week_low": round(float(meta.get("fiftyTwoWeekLow") or min(x["low"] for x in candles)), 4),
        "candles": candles,
        "source_mode": "live",
    }


def _load_offline_equity(symbol: str) -> dict[str, Any]:
    snap = load_snapshot("equities_snapshot.json")
    sym = symbol.upper()
    if sym not in snap:
        raise KeyError(f"Symbol '{sym}' not in offline snapshot. Available: {', '.join(sorted(snap.keys()))}")
    item = dict(snap[sym])
    item["sector"] = SECTOR_MAP.get(sym, "Global Equities")
    item["source_mode"] = "offline_snapshot"
    return item


def get_equity_candles(
    symbol: str,
    range_: str = "1y",
    interval: str = "1d",
    offline: bool = False,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """Fetch OHLCV candles and metadata for an equity/ETF/index symbol."""
    sym = symbol.upper().strip()
    if not offline:
        try:
            return _fetch_live_yahoo(sym, range_=range_, interval=interval, timeout=timeout)
        except Exception:
            pass
    return _load_offline_equity(sym)


def get_equity_quote(symbol: str, offline: bool = False, timeout: float = 8.0) -> dict[str, Any]:
    """Return institutional snapshot quote with return stats, realized vol, and beta."""
    data = get_equity_candles(symbol, range_="1y", interval="1d", offline=offline, timeout=timeout)
    candles = data["candles"]
    closes = np.array([c["close"] for c in candles], dtype=float)
    last_close = float(data["regular_market_price"])
    prev_close = float(closes[-2]) if len(closes) >= 2 else float(data["previous_close"])
    change = last_close - prev_close
    change_pct = (change / prev_close * 100.0) if prev_close else 0.0

    rets = np.diff(np.log(closes)) if len(closes) >= 2 else np.array([0.0])
    ann_vol = float(np.std(rets, ddof=1) * math.sqrt(252)) if len(rets) > 1 else 0.0
    ret_1m = float((closes[-1] / closes[-22] - 1.0) * 100.0) if len(closes) >= 22 else 0.0
    ret_6m = float((closes[-1] / closes[-126] - 1.0) * 100.0) if len(closes) >= 126 else float((closes[-1] / closes[0] - 1.0) * 100.0)
    avg_vol_20d = int(np.mean([c["volume"] for c in candles[-20:]])) if candles else 0

    return {
        "symbol": data["symbol"],
        "name": data["name"],
        "exchange": data["exchange"],
        "sector": data.get("sector", "Equities"),
        "currency": data["currency"],
        "price": round(last_close, 4),
        "previous_close": round(prev_close, 4),
        "change": round(change, 4),
        "change_pct": round(change_pct, 2),
        "fifty_two_week_high": data["fifty_two_week_high"],
        "fifty_two_week_low": data["fifty_two_week_low"],
        "return_1m_pct": round(ret_1m, 2),
        "return_6m_pct": round(ret_6m, 2),
        "annualized_vol_pct": round(ann_vol * 100.0, 2),
        "avg_volume_20d": avg_vol_20d,
        "beta": BETA_DEFAULTS.get(data["symbol"], 1.15),
        "last_date": candles[-1]["date"],
        "source_mode": data["source_mode"],
    }


def get_multi_asset_screener(
    symbols: list[str] | None = None,
    offline: bool = False,
    timeout: float = 6.0,
) -> list[dict[str, Any]]:
    """Build a multi-asset institutional screener table across equities, ETFs, and crypto."""
    from astraterm.data.crypto import get_crypto_candles
    from astraterm.quant.indicators import rsi
    from astraterm.quant.risk import compute_return_series, sharpe_ratio

    syms = symbols or (DEFAULT_SCREENER_SYMBOLS + ["BTCUSDT", "ETHUSDT", "SOLUSDT"])
    rows: list[dict[str, Any]] = []
    for sym in syms:
        s = sym.upper()
        try:
            if s.endswith("USDT"):
                cdata = get_crypto_candles(s, offline=offline, timeout=timeout)
                candles = cdata["candles"]
                closes = np.array([c["close"] for c in candles], dtype=float)
                rets = compute_return_series(closes)
                r14 = float(rsi(closes, 14)[-1])
                sr = sharpe_ratio(rets, periods_per_year=365)
                vol = float(np.std(rets, ddof=1) * math.sqrt(365) * 100.0)
                ret_1m = float((closes[-1] / closes[-31] - 1.0) * 100.0) if len(closes) >= 31 else 0.0
                rows.append(
                    {
                        "symbol": s,
                        "name": s.replace("USDT", " / USD Spot"),
                        "asset_class": "Crypto",
                        "price": round(float(cdata["price"]), 2),
                        "change_pct": round(float(cdata["price_change_pct_24h"]), 2),
                        "return_1m_pct": round(ret_1m, 2),
                        "ann_vol_pct": round(vol, 2),
                        "rsi_14": round(r14, 1),
                        "sharpe": round(sr, 2),
                        "source_mode": cdata["source_mode"],
                    }
                )
            else:
                edata = get_equity_candles(s, offline=offline, timeout=timeout)
                q = get_equity_quote(s, offline=offline, timeout=timeout)
                closes = np.array([c["close"] for c in edata["candles"]], dtype=float)
                rets = compute_return_series(closes)
                r14 = float(rsi(closes, 14)[-1])
                sr = sharpe_ratio(rets, periods_per_year=252)
                rows.append(
                    {
                        "symbol": s,
                        "name": q["name"],
                        "asset_class": "ETF / Macro" if s in ("SPY", "QQQ", "GLD", "TLT") else "US Equity",
                        "price": round(float(q["price"]), 2),
                        "change_pct": round(float(q["change_pct"]), 2),
                        "return_1m_pct": round(float(q["return_1m_pct"]), 2),
                        "ann_vol_pct": round(float(q["annualized_vol_pct"]), 2),
                        "rsi_14": round(r14, 1),
                        "sharpe": round(sr, 2),
                        "source_mode": q["source_mode"],
                    }
                )
        except Exception:
            continue
    return rows
