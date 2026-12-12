"""Zero-key crypto OHLCV & L2 orderbook microstructure connector (Binance Vision + offline)."""
from __future__ import annotations

import time
from typing import Any

from astraterm.data._http import WEB_HEADERS, cached_get_json, load_snapshot


def get_crypto_candles(
    symbol: str = "BTCUSDT",
    interval: str = "1d",
    limit: int = 180,
    offline: bool = False,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """Fetch crypto spot OHLCV candles and 24h ticker statistics."""
    sym = symbol.upper().strip()
    if not offline:
        try:
            k_url = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={interval}&limit={limit}"
            t_url = f"https://data-api.binance.vision/api/v3/ticker/24hr?symbol={sym}"
            klines = cached_get_json(k_url, headers=WEB_HEADERS, timeout=timeout)
            ticker = cached_get_json(t_url, headers=WEB_HEADERS, timeout=timeout)
            candles = [
                {
                    "timestamp": int(k[0] // 1000),
                    "date": time.strftime("%Y-%m-%d", time.gmtime(k[0] // 1000)),
                    "open": round(float(k[1]), 4),
                    "high": round(float(k[2]), 4),
                    "low": round(float(k[3]), 4),
                    "close": round(float(k[4]), 4),
                    "volume": round(float(k[5]), 4),
                }
                for k in klines
            ]
            return {
                "symbol": sym,
                "price": round(float(ticker["lastPrice"]), 4),
                "price_change_pct_24h": round(float(ticker["priceChangePercent"]), 4),
                "volume_24h_usd": round(float(ticker["quoteVolume"]), 2),
                "candles": candles,
                "source_mode": "live",
            }
        except Exception:
            pass

    snap = load_snapshot("crypto_snapshot.json")
    if sym not in snap:
        raise KeyError(f"Crypto symbol '{sym}' not in offline snapshot. Available: {', '.join(sorted(snap.keys()))}")
    item = dict(snap[sym])
    item["candles"] = item["candles"][-limit:]
    item["source_mode"] = "offline_snapshot"
    return item


def _sweep_vwap(levels: list[list[float]], notional_usd: float) -> float:
    remaining = notional_usd
    total_qty = 0.0
    total_cost = 0.0
    for price, qty in levels:
        lvl_notional = price * qty
        take = min(remaining, lvl_notional)
        take_qty = take / price if price > 0 else 0.0
        total_cost += take
        total_qty += take_qty
        remaining -= take
        if remaining <= 1e-6:
            break
    if total_qty <= 0:
        return levels[0][0] if levels else 0.0
    return total_cost / total_qty


def get_crypto_orderbook_analytics(
    symbol: str = "BTCUSDT",
    limit: int = 40,
    offline: bool = False,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """Compute institutional L2 orderbook microstructure analytics (spread, microprice, walls, sweep)."""
    sym = symbol.upper().strip()
    source_mode = "offline_snapshot"
    bids: list[list[float]] = []
    asks: list[list[float]] = []

    if not offline:
        try:
            d_url = f"https://data-api.binance.vision/api/v3/depth?symbol={sym}&limit={limit}"
            depth = cached_get_json(d_url, headers=WEB_HEADERS, timeout=timeout, ttl=30.0)
            bids = [[float(p), float(q)] for p, q in depth["bids"][:limit]]
            asks = [[float(p), float(q)] for p, q in depth["asks"][:limit]]
            source_mode = "live"
        except Exception:
            pass

    if not bids or not asks:
        snap = load_snapshot("crypto_snapshot.json")
        if sym not in snap:
            raise KeyError(f"Crypto symbol '{sym}' not in offline snapshot.")
        ob = snap[sym]["orderbook"]
        bids = ob["bids"][:limit]
        asks = ob["asks"][:limit]
        source_mode = "offline_snapshot"

    best_bid, bid_qty = bids[0]
    best_ask, ask_qty = asks[0]
    midprice = (best_bid + best_ask) / 2.0
    spread_bps = ((best_ask - best_bid) / midprice) * 10_000.0 if midprice else 0.0
    microprice = (best_bid * ask_qty + best_ask * bid_qty) / (bid_qty + ask_qty) if (bid_qty + ask_qty) > 0 else midprice

    top_n = min(15, len(bids), len(asks))
    bid_depth_usd = sum(p * q for p, q in bids[:top_n])
    ask_depth_usd = sum(p * q for p, q in asks[:top_n])
    imbalance = (bid_depth_usd - ask_depth_usd) / (bid_depth_usd + ask_depth_usd) if (bid_depth_usd + ask_depth_usd) > 0 else 0.0

    buy_100k = _sweep_vwap(asks, 100_000.0)
    sell_100k = _sweep_vwap(bids, 100_000.0)
    slippage_buy_100k_bps = ((buy_100k - best_ask) / best_ask) * 10_000.0 if best_ask else 0.0
    slippage_sell_100k_bps = ((best_bid - sell_100k) / best_bid) * 10_000.0 if best_bid else 0.0

    largest_bid_wall = max(bids, key=lambda x: x[0] * x[1])
    largest_ask_wall = max(asks, key=lambda x: x[0] * x[1])

    return {
        "symbol": sym,
        "best_bid": round(best_bid, 4),
        "best_ask": round(best_ask, 4),
        "midprice": round(midprice, 4),
        "microprice": round(microprice, 4),
        "spread_bps": round(spread_bps, 3),
        "bid_depth_15_usd": round(bid_depth_usd, 2),
        "ask_depth_15_usd": round(ask_depth_usd, 2),
        "depth_imbalance": round(imbalance, 4),
        "sweep_100k_buy_vwap": round(buy_100k, 4),
        "sweep_100k_sell_vwap": round(sell_100k, 4),
        "slippage_buy_100k_bps": round(slippage_buy_100k_bps, 3),
        "slippage_sell_100k_bps": round(slippage_sell_100k_bps, 3),
        "largest_bid_wall": {"price": largest_bid_wall[0], "notional_usd": round(largest_bid_wall[0] * largest_bid_wall[1], 2)},
        "largest_ask_wall": {"price": largest_ask_wall[0], "notional_usd": round(largest_ask_wall[0] * largest_ask_wall[1], 2)},
        "levels_bids": bids[:10],
        "levels_asks": asks[:10],
        "source_mode": source_mode,
    }
