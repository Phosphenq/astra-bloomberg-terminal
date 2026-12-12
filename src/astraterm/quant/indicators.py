"""Vectorized technical indicators, Auction-Market Volume Profile (VPVR), zones & AI signal packets."""
from __future__ import annotations

from typing import Any

import numpy as np


def sma(values: list[float] | np.ndarray, period: int = 20) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    out = np.full(arr.shape, np.nan)
    if arr.size < period:
        return out
    csum = np.cumsum(np.insert(arr, 0, 0.0))
    out[period - 1 :] = (csum[period:] - csum[:-period]) / period
    return out


def ema(values: list[float] | np.ndarray, period: int = 20) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return np.array([], dtype=float)
    alpha = 2.0 / (period + 1.0)
    out = np.empty_like(arr, dtype=float)
    out[0] = arr[0]
    for i in range(1, arr.size):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
    return out


def trend_ribbon(closes: list[float] | np.ndarray) -> dict[str, Any]:
    """Compute a 5-EMA institutional trend ribbon (8 / 13 / 21 / 34 / 55) and expansion state."""
    arr = np.asarray(closes, dtype=float)
    e8 = ema(arr, 8)
    e13 = ema(arr, 13)
    e21 = ema(arr, 21)
    e34 = ema(arr, 34)
    e55 = ema(arr, 55)
    if arr.size == 0:
        state = "COMPRESSION"
    elif e8[-1] > e13[-1] > e21[-1] > e34[-1] > e55[-1]:
        state = "BULL_EXPANSION"
    elif e8[-1] < e13[-1] < e21[-1] < e34[-1] < e55[-1]:
        state = "BEAR_EXPANSION"
    else:
        state = "COMPRESSION"
    return {
        "ema8": e8,
        "ema13": e13,
        "ema21": e21,
        "ema34": e34,
        "ema55": e55,
        "ribbon_state": state,
    }


def rsi(closes: list[float] | np.ndarray, period: int = 14) -> np.ndarray:
    arr = np.asarray(closes, dtype=float)
    if arr.size < 2:
        return np.full(arr.shape, 50.0)
    deltas = np.diff(arr)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    out = np.full(arr.shape, 50.0)
    if arr.size <= period:
        return out
    avg_gain = float(np.mean(gains[:period]))
    avg_loss = float(np.mean(losses[:period]))
    for i in range(period, arr.size):
        if i > period:
            avg_gain = (avg_gain * (period - 1) + gains[i - 1]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i - 1]) / period
        if avg_gain + avg_loss > 1e-12:
            out[i] = 100.0 * avg_gain / (avg_gain + avg_loss)
    return out


def macd(closes: list[float] | np.ndarray, fast: int = 12, slow: int = 26, signal: int = 9) -> dict[str, np.ndarray]:
    line = ema(closes, fast) - ema(closes, slow)
    sig = ema(line, signal)
    hist = line - sig
    return {"macd": line, "signal": sig, "histogram": hist}


def bollinger_bands(closes: list[float] | np.ndarray, period: int = 20, num_std: float = 2.0) -> dict[str, np.ndarray]:
    arr = np.asarray(closes, dtype=float)
    mid = sma(arr, period)
    upper = np.full(arr.shape, np.nan)
    lower = np.full(arr.shape, np.nan)
    for i in range(period - 1, arr.size):
        sd = float(np.std(arr[i - period + 1 : i + 1], ddof=0))
        upper[i] = mid[i] + num_std * sd
        lower[i] = mid[i] - num_std * sd
    return {"upper": upper, "middle": mid, "lower": lower}


def atr(
    highs: list[float] | np.ndarray,
    lows: list[float] | np.ndarray,
    closes: list[float] | np.ndarray,
    period: int = 14,
) -> np.ndarray:
    h = np.asarray(highs, dtype=float)
    l = np.asarray(lows, dtype=float)
    c = np.asarray(closes, dtype=float)
    tr = np.empty(c.shape, dtype=float)
    tr[0] = h[0] - l[0]
    for i in range(1, c.size):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return ema(tr, period)


def rolling_vwap(
    highs: list[float] | np.ndarray,
    lows: list[float] | np.ndarray,
    closes: list[float] | np.ndarray,
    volumes: list[float] | np.ndarray,
    window: int = 20,
) -> np.ndarray:
    h = np.asarray(highs, dtype=float)
    l = np.asarray(lows, dtype=float)
    c = np.asarray(closes, dtype=float)
    v = np.maximum(np.asarray(volumes, dtype=float), 0.0)
    typical = (h + l + c) / 3.0
    out = np.empty(c.shape, dtype=float)
    for i in range(c.size):
        start = max(0, i - window + 1)
        vol_sum = float(np.sum(v[start : i + 1]))
        if vol_sum <= 0:
            out[i] = typical[i]
        else:
            out[i] = float(np.sum(typical[start : i + 1] * v[start : i + 1]) / vol_sum)
    return out


def compute_volume_profile(
    candles: list[dict[str, Any]],
    n_bins: int = 24,
    value_area_pct: float = 0.70,
) -> dict[str, Any]:
    """Compute Visible Range Volume Profile (VPVR): POC, 70% Value Area (VAH/VAL) & histogram bins."""
    if not candles:
        raise ValueError("candles cannot be empty")
    n_bins = max(4, int(n_bins))
    lows = np.array([float(c["low"]) for c in candles], dtype=float)
    highs = np.array([float(c["high"]) for c in candles], dtype=float)
    closes = np.array([float(c["close"]) for c in candles], dtype=float)
    vols = np.maximum(np.array([float(c.get("volume", 0.0)) for c in candles], dtype=float), 0.0)

    p_min = float(np.min(lows))
    p_max = float(np.max(highs))
    if not 0 < value_area_pct <= 1:
        raise ValueError("value_area_pct must be in (0, 1].")
    if not np.isfinite([lows, highs, closes, vols]).all() or np.any(lows > highs):
        raise ValueError("Expected finite prices and volumes and low <= high.")
    if not np.any(vols):
        return {
            "n_bins": 0, "total_volume": 0.0, "bins": [],
            "poc_price": None, "vah_price": None, "val_price": None,
            "value_area_pct": round(value_area_pct * 100.0, 1),
            "price_location": "NO_VOLUME",
        }

    edges = np.linspace(p_min, p_max, n_bins + 1)
    bin_vols = np.zeros(n_bins, dtype=float)

    # Distribute each bar's volume proportionally across overlapped price bins (exact conservation)
    for lo, hi, v in zip(lows, highs, vols):
        if v <= 0.0:
            continue
        span = hi - lo
        if span <= 1e-12:
            idx = int(np.clip(np.searchsorted(edges, lo, side="right") - 1, 0, n_bins - 1))
            bin_vols[idx] += v
            continue
        overlap_lo = np.maximum(edges[:-1], lo)
        overlap_hi = np.minimum(edges[1:], hi)
        overlaps = np.maximum(0.0, overlap_hi - overlap_lo)
        ov_sum = float(np.sum(overlaps))
        if ov_sum > 0.0:
            bin_vols += v * (overlaps / ov_sum)
        else:
            idx = int(np.clip(np.searchsorted(edges, 0.5 * (lo + hi), side="right") - 1, 0, n_bins - 1))
            bin_vols[idx] += v

    total_vol = float(np.sum(bin_vols))
    poc_idx = int(np.argmax(bin_vols))
    poc_price = float(0.5 * (edges[poc_idx] + edges[poc_idx + 1]))

    # Auction Market 70% Value Area expansion outward from POC
    in_va = {poc_idx}
    cum_vol = float(bin_vols[poc_idx])
    target_vol = total_vol * value_area_pct
    lo_idx = poc_idx
    hi_idx = poc_idx
    while cum_vol < target_vol and (lo_idx > 0 or hi_idx < n_bins - 1):
        up_v = float(bin_vols[hi_idx + 1]) if hi_idx < n_bins - 1 else -1.0
        dn_v = float(bin_vols[lo_idx - 1]) if lo_idx > 0 else -1.0
        if up_v >= dn_v and hi_idx < n_bins - 1:
            hi_idx += 1
            in_va.add(hi_idx)
            cum_vol += float(bin_vols[hi_idx])
        elif lo_idx > 0:
            lo_idx -= 1
            in_va.add(lo_idx)
            cum_vol += float(bin_vols[lo_idx])
        else:
            break

    val_price = float(edges[lo_idx])
    vah_price = float(edges[hi_idx + 1])
    last_close = float(closes[-1])
    if last_close > vah_price:
        loc = "PREMIUM_ABOVE_VAH"
    elif last_close < val_price:
        loc = "DISCOUNT_BELOW_VAL"
    else:
        loc = "INSIDE_VALUE_AREA"

    max_bin = float(np.max(bin_vols)) if n_bins > 0 else 1.0
    bins = [
        {
            "price_low": round(float(edges[i]), 4),
            "price_high": round(float(edges[i + 1]), 4),
            "price_mid": round(float(0.5 * (edges[i] + edges[i + 1])), 4),
            "volume": float(bin_vols[i]),
            "norm_weight": round(float(bin_vols[i] / max_bin), 4) if max_bin > 0 else 0.0,
            "in_value_area": i in in_va,
            "is_poc": i == poc_idx,
        }
        for i in range(n_bins)
    ]

    return {
        "n_bins": n_bins,
        "total_volume": total_vol,
        "poc_price": round(poc_price, 4),
        "vah_price": round(vah_price, 4),
        "val_price": round(val_price, 4),
        "value_area_pct": round(value_area_pct * 100.0, 1),
        "price_location": loc,
        "bins": bins,
    }


def detect_supply_demand_zones(candles: list[dict[str, Any]], lookback: int = 90) -> dict[str, Any]:
    """Detect institutional Supply (overhead resistance) and Demand (support base) zones via swing + ATR."""
    win = candles[-min(lookback, len(candles)) :]
    highs = np.array([float(c["high"]) for c in win], dtype=float)
    lows = np.array([float(c["low"]) for c in win], dtype=float)
    closes = np.array([float(c["close"]) for c in win], dtype=float)
    atr_series = atr(highs, lows, closes, period=min(14, max(2, len(win) - 1)))
    band = max(float(atr_series[-1]) * 0.65, float(closes[-1]) * 0.008)

    # Supply zone around upper 92-100th percentile liquidity ceiling
    sup_high = float(np.percentile(highs, 98))
    sup_low = max(float(np.min(lows)), sup_high - band)
    sup_retests = int(np.sum((highs >= sup_low) & (lows <= sup_high)))

    # Demand zone around lower 0-8th percentile institutional base
    dem_low = float(np.percentile(lows, 2))
    dem_high = min(float(np.max(highs)), dem_low + band)
    dem_retests = int(np.sum((highs >= dem_low) & (lows <= dem_high)))

    return {
        "supply_zone": {
            "low": round(sup_low, 4),
            "high": round(sup_high, 4),
            "retests": sup_retests,
            "strength": "STRONG" if sup_retests >= 4 else "MODERATE",
        },
        "demand_zone": {
            "low": round(dem_low, 4),
            "high": round(dem_high, 4),
            "retests": dem_retests,
            "strength": "STRONG" if dem_retests >= 4 else "MODERATE",
        },
    }


def detect_chart_structure(candles: list[dict[str, Any]]) -> dict[str, Any]:
    """Detect support/resistance zones, volatility squeeze, trend bias, and RSI state."""
    closes = np.array([c["close"] for c in candles], dtype=float)
    highs = np.array([c["high"] for c in candles], dtype=float)
    lows = np.array([c["low"] for c in candles], dtype=float)
    vols = np.array([c["volume"] for c in candles], dtype=float)

    ema20 = ema(closes, 20)
    ema50 = ema(closes, 50)
    r14 = rsi(closes, 14)
    bb = bollinger_bands(closes, 20, 2.0)
    atr14 = atr(highs, lows, closes, 14)
    vwap20 = rolling_vwap(highs, lows, closes, vols, 20)

    last_close = float(closes[-1])
    recent_window = min(60, closes.size)
    resistance = round(float(np.percentile(highs[-recent_window:], 95)), 4)
    support = round(float(np.percentile(lows[-recent_window:], 5)), 4)

    bb_width = float((bb["upper"][-1] - bb["lower"][-1]) / bb["middle"][-1]) if not np.isnan(bb["middle"][-1]) else 0.0
    squeeze = bb_width < 0.08
    trend = "BULLISH" if (last_close > ema20[-1] and ema20[-1] > ema50[-1]) else "BEARISH" if (last_close < ema20[-1] and ema20[-1] < ema50[-1]) else "CONSOLIDATION"

    return {
        "last_close": round(last_close, 4),
        "ema_20": round(float(ema20[-1]), 4),
        "ema_50": round(float(ema50[-1]), 4),
        "vwap_20": round(float(vwap20[-1]), 4),
        "rsi_14": round(float(r14[-1]), 2),
        "atr_14": round(float(atr14[-1]), 4),
        "bb_width_pct": round(bb_width * 100.0, 2),
        "volatility_squeeze": squeeze,
        "support_zone": support,
        "resistance_zone": resistance,
        "trend_bias": trend,
    }


def build_ai_agent_signal_packet(
    symbol: str,
    candles: list[dict[str, Any]],
    risk: dict[str, Any],
    mc: dict[str, Any],
) -> dict[str, Any]:
    """Emit a structured AI-agent decision packet with 5 institutional conviction checks & ATR risk map."""
    closes = np.array([float(c["close"]) for c in candles], dtype=float)
    vols = np.array([float(c.get("volume", 0.0)) for c in candles], dtype=float)

    struct = detect_chart_structure(candles)
    rib = trend_ribbon(closes)
    mc_ind = macd(closes)
    vp = compute_volume_profile(candles[-min(95, len(candles)) :], n_bins=24)
    zones = detect_supply_demand_zones(candles)

    last_close = float(closes[-1])
    atr_val = max(float(struct["atr_14"]), last_close * 0.005)
    avg_vol_20 = float(np.mean(vols[-20:])) if vols.size >= 20 else float(np.mean(vols))
    rvol = float(vols[-1] / avg_vol_20) if avg_vol_20 > 0 else None
    macd_hist = round(float(mc_ind["histogram"][-1]), 4)
    rsi_val = float(struct["rsi_14"])
    hurst = float(risk.get("hurst_exponent", 0.5))

    check_ribbon = rib["ribbon_state"] == "BULL_EXPANSION"
    check_rvol = rvol is not None and rvol >= 1.0
    check_va = vp["price_location"] in ("INSIDE_VALUE_AREA", "DISCOUNT_BELOW_VAL")
    check_mom = (42.0 <= rsi_val <= 70.0) and (macd_hist >= 0.0)
    prob = mc.get("prob_above_spot_pct")
    check_mc = prob is not None and float(prob) >= 50.0

    checks = [
        {
            "name": "5-EMA Trend Ribbon",
            "passed": check_ribbon,
            "detail": f"State: {rib['ribbon_state']} (EMA8 vs EMA55)",
        },
        {
            "name": "Relative Volume (RVOL)",
            "passed": check_rvol,
            "detail": f"{rvol:.2f}x 20-bar average volume" if rvol is not None else "NO_VOLUME",
        },
        {
            "name": "Auction Value Area",
            "passed": check_va,
            "detail": f"{vp['price_location']} (POC ${vp['poc_price']:.2f})" if vp["poc_price"] is not None else "NO_VOLUME",
        },
        {
            "name": "Momentum (RSI + MACD)",
            "passed": check_mom,
            "detail": f"RSI {rsi_val:.1f} / MACD hist {macd_hist:+.3f}",
        },
        {
            "name": "Monte Carlo Skew",
            "passed": check_mc,
            "detail": f"P(>Spot) {float(prob):.1f}% (H={hurst:.2f})" if prob is not None else "N/A",
        },
    ]

    conviction = sum(1 for c in checks if c["passed"])
    long_score = int(round(conviction * 20))
    missing = sum((rvol is None, vp["poc_price"] is None, prob is None))
    short_score = (5 - missing - conviction) * 20
    if missing:
        bias = "WAIT_NEUTRAL"
    elif conviction >= 4:
        bias = "LONG_BIAS"
    elif conviction <= 1:
        bias = "SHORT_BIAS"
    else:
        bias = "WAIT_NEUTRAL"

    stop_dist = 1.5 * atr_val
    return {
        "symbol": symbol.upper().strip(),
        "regime": struct["trend_bias"],
        "ribbon_state": rib["ribbon_state"],
        "price_location": vp["price_location"],
        "poc_price": vp["poc_price"],
        "vah_price": vp["vah_price"],
        "val_price": vp["val_price"],
        "supply_zone": zones["supply_zone"],
        "demand_zone": zones["demand_zone"],
        "rvol_20d": round(rvol, 4) if rvol is not None else None,
        "macd_histogram": macd_hist,
        "conviction_checks": checks,
        "conviction_score": conviction,
        "long_score_100": long_score,
        "short_score_100": short_score,
        "action_bias": bias,
        "risk_map": {
            "entry_ref": round(last_close, 2),
            "atr_14": round(atr_val, 2),
            "atr_stop_long": round(max(0.01, last_close - stop_dist), 2),
            "target_1_5r_long": round(last_close + 1.5 * stop_dist, 2),
            "target_3r_long": round(last_close + 3.0 * stop_dist, 2),
            "atr_stop_short": round(last_close + stop_dist, 2),
            "target_1_5r_short": round(max(0.01, last_close - 1.5 * stop_dist), 2),
        },
    }
