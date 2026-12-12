"""Lookahead-free walk-forward strategy backtester with realistic fees, slippage & Deflated Sharpe audit."""
from __future__ import annotations

from typing import Any

import numpy as np

from astraterm.quant.indicators import compute_volume_profile, ema, rsi
from astraterm.quant.risk import (
    compute_return_series,
    deflated_sharpe_ratio,
    max_drawdown_details,
    sharpe_ratio,
    sortino_ratio,
)

SUPPORTED_STRATEGIES = ("trend_ribbon", "rsi_mean_reversion", "poc_breakout")


def _generate_signals_no_lookahead(candles: list[dict[str, Any]], strategy: str) -> np.ndarray:
    """Return target position {0, 1} computed strictly from data available at close of bar t."""
    n = len(candles)
    closes = np.array([float(c["close"]) for c in candles], dtype=float)
    pos = np.zeros(n, dtype=int)

    if strategy == "trend_ribbon":
        e8 = ema(closes, 8)
        e21 = ema(closes, 21)
        e55 = ema(closes, 55)
        for t in range(21, n):
            if e8[t] > e21[t] and closes[t] > e55[t]:
                pos[t] = 1
            elif e8[t] < e21[t]:
                pos[t] = 0
            else:
                pos[t] = pos[t - 1]
    elif strategy == "rsi_mean_reversion":
        r14 = rsi(closes, 14)
        e50 = ema(closes, 50)
        for t in range(15, n):
            prev = pos[t - 1]
            if prev == 0 and r14[t] < 40.0 and closes[t] >= e50[t] * 0.90:
                pos[t] = 1
            elif prev == 1 and (r14[t] > 62.0 or closes[t] < e50[t] * 0.85):
                pos[t] = 0
            else:
                pos[t] = prev
    elif strategy == "poc_breakout":
        # Trailing 40-bar volume profile POC strictly up to bar t (zero lookahead!)
        window = 40
        for t in range(window - 1, n):
            vp = compute_volume_profile(candles[t - window + 1 : t + 1], n_bins=16)
            prev = pos[t - 1]
            if vp["poc_price"] is None:
                pos[t] = prev
            elif prev == 0 and closes[t] > vp["poc_price"]:
                pos[t] = 1
            elif prev == 1 and closes[t] < vp["val_price"]:
                pos[t] = 0
            else:
                pos[t] = prev
    else:
        raise ValueError(f"Unsupported strategy '{strategy}'. Choose one of {SUPPORTED_STRATEGIES}.")
    return pos


def run_strategy_backtest(
    candles: list[dict[str, Any]],
    strategy: str = "trend_ribbon",
    fee_bps: float = 10.0,
    slippage_bps: float = 5.0,
    initial_capital: float = 100_000.0,
    periods_per_year: int = 252,
) -> dict[str, Any]:
    """Execute a lookahead-free long-only backtest: signal at bar t close executes at bar t+1 open."""
    if len(candles) < 45:
        raise ValueError("Need at least 45 historical bars to run a reliable backtest.")
    if not (0 <= fee_bps < 10000 and 0 <= slippage_bps < 10000):
        raise ValueError("Fees and slippage must be in [0, 10000) basis points.")
    if not (0 < initial_capital < np.inf and 0 < periods_per_year < np.inf):
        raise ValueError("Capital and annualization period must be positive and finite.")
    if any(not 0 < float(bar[k]) < np.inf for bar in candles for k in ("open", "close")):
        raise ValueError("Open and close prices must be positive and finite.")

    signals = _generate_signals_no_lookahead(candles, strategy)
    fee_rate = fee_bps / 10_000.0
    slip_rate = slippage_bps / 10_000.0

    cash = float(initial_capital)
    shares = 0.0
    total_cost_drag = 0.0
    closed_pnl: list[float] = []
    open_trade: dict[str, Any] | None = None
    round_trips: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []

    first_close = float(candles[0]["close"])
    eq_values: list[float] = []

    for i, bar in enumerate(candles):
        o = float(bar["open"])
        c = float(bar["close"])
        dt = str(bar["date"])

        # Execute yesterday's close signal at today's open with slippage & fee
        desired = int(signals[i - 1]) if i > 0 else 0
        if desired == 1 and shares == 0.0:
            exec_price = o * (1.0 + slip_rate)
            # Entry notional plus its commission must exactly exhaust cash.
            investable = cash / (1.0 + fee_rate)
            fee_cost = investable * fee_rate
            shares = investable / exec_price
            slip_cost = shares * o * slip_rate
            total_cost_drag += fee_cost + slip_cost
            open_trade = {
                "entry_idx": i,
                "entry_date": dt,
                "entry_price": round(exec_price, 4),
                "entry_equity": cash,
            }
            cash = 0.0
        elif desired == 0 and shares > 0.0:
            exec_price = o * (1.0 - slip_rate)
            gross_proceeds = shares * exec_price
            slip_cost = shares * o * slip_rate
            fee_cost = gross_proceeds * fee_rate
            net_proceeds = max(0.0, gross_proceeds - fee_cost)
            total_cost_drag += fee_cost + slip_cost
            if open_trade is not None:
                pnl = net_proceeds - open_trade["entry_equity"]
                closed_pnl.append(pnl)
                ret_pct = pnl / open_trade["entry_equity"] * 100.0
                round_trips.append(
                    {
                        "entry_date": open_trade["entry_date"],
                        "exit_date": dt,
                        "entry_price": open_trade["entry_price"],
                        "exit_price": round(exec_price, 4),
                        "net_return_pct": round(ret_pct, 2),
                        "net_pnl_usd": round(pnl, 2),
                        "bars_held": i - open_trade["entry_idx"],
                    }
                )
                open_trade = None
            cash = net_proceeds
            shares = 0.0

        mark_equity = cash + shares * c
        bh_equity = initial_capital * (c / first_close) if first_close > 0 else initial_capital
        eq_values.append(mark_equity)
        equity_curve.append(
            {
                "date": dt,
                "strategy_equity": round(mark_equity, 2),
                "bh_equity": round(bh_equity, 2),
            }
        )

    # Mark open position on final bar as unrealized summary if still holding
    ending_equity = eq_values[-1]
    bh_ending = equity_curve[-1]["bh_equity"]
    net_return_pct = ((ending_equity / initial_capital) - 1.0) * 100.0
    bh_return_pct = ((bh_ending / initial_capital) - 1.0) * 100.0

    eq_arr = np.asarray(eq_values, dtype=float)
    rets = compute_return_series(eq_arr)
    sr = sharpe_ratio(rets, periods_per_year=periods_per_year)
    so = sortino_ratio(rets, periods_per_year=periods_per_year)
    dsr = deflated_sharpe_ratio(sr, rets, n_trials=len(SUPPORTED_STRATEGIES), periods_per_year=periods_per_year)
    dd = max_drawdown_details(eq_arr)

    wins = [p for p in closed_pnl if p > 0]
    gross_loss = -sum(p for p in closed_pnl if p < 0)
    win_rate = len(wins) / len(closed_pnl) * 100.0 if closed_pnl else 0.0
    profit_factor = round(sum(wins) / gross_loss, 2) if gross_loss else None

    return {
        "strategy": strategy,
        "available_strategies": list(SUPPORTED_STRATEGIES),
        "bars": len(candles),
        "fee_bps": round(float(fee_bps), 2),
        "slippage_bps": round(float(slippage_bps), 2),
        "initial_capital": round(float(initial_capital), 2),
        "ending_equity": round(float(ending_equity), 2),
        "net_return_pct": round(float(net_return_pct), 2),
        "buy_and_hold_return_pct": round(float(bh_return_pct), 2),
        "excess_return_pct": round(float(net_return_pct - bh_return_pct), 2),
        "sharpe_ratio": round(float(sr), 3),
        "sortino_ratio": round(float(so), 3),
        "deflated_sharpe_prob": round(float(dsr), 4),
        "max_drawdown_pct": dd["max_drawdown_pct"],
        "win_rate_pct": round(float(win_rate), 1),
        "profit_factor": profit_factor,
        "trade_count": len(round_trips),
        "open_position": shares > 0.0,
        "total_cost_drag_usd": round(float(total_cost_drag), 2),
        "equity_curve": equity_curve,
        "round_trips": round_trips[-25:],
    }
