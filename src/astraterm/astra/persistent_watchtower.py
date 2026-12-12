"""Local Watchtower foreground alert evaluator, persistent AlertStore, and preflight BudgetGuard."""
from __future__ import annotations

import hashlib
import json
import pathlib
import tempfile
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from math import isfinite
from typing import Any

import numpy as np

from astraterm.data._http import fresh_json_cache
from astraterm.data.crypto import get_crypto_candles
from astraterm.data.equities import get_equity_candles, get_equity_quote
from astraterm.data.treasury import get_yield_curve
from astraterm.quant.indicators import rsi

VALID_ALERT_CONDITIONS = (
    "price_above",
    "price_below",
    "rsi_below",
    "rsi_above",
    "change_pct_above",
    "change_pct_below",
)


@dataclass
class WatchtowerBudgetGuard:
    """Check before each call and record actual usage afterward. No API calls are made here.

    Pricing defaults match OpenAI GPT-6.3 Astra API rates (Dec 2026):
      - Input:        $8.00 / 1M tokens
      - Cached input: $0.40 / 1M tokens (95% discount when system prefix stays stable)
      - Output:      $40.00 / 1M tokens
    """

    max_hours: float = 24.0
    max_budget_usd: float = 5.0
    input_price_per_1m: float = 8.0
    cached_input_price_per_1m: float = 0.40
    output_price_per_1m: float = 40.0
    max_identical_cycles: int = 3

    started_at: float = field(default_factory=time.monotonic)
    uncached_input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    cycles_completed: int = 0
    _recent_hashes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        limits = (
            self.max_hours,
            self.max_budget_usd,
            self.input_price_per_1m,
            self.cached_input_price_per_1m,
            self.output_price_per_1m,
        )
        if any(not isfinite(x) or x < 0 for x in limits) or self.max_identical_cycles < 1:
            raise ValueError("Invalid budget, duration, token price or stale-cycle limit.")

    def can_start_cycle(self, max_input_tokens: int, max_output_tokens: int) -> bool:
        """Check token ceilings before a sequential request, assuming no cache hits."""
        if min(max_input_tokens, max_output_tokens) < 0:
            raise ValueError("Token ceilings must be nonnegative.")
        maximum = (
            max_input_tokens * max(self.input_price_per_1m, self.cached_input_price_per_1m)
            + max_output_tokens * self.output_price_per_1m
        ) / 1_000_000
        return self.check_can_continue()["allow_continue"] and self.total_cost_usd + maximum <= self.max_budget_usd

    @property
    def total_cost_usd(self) -> float:
        cost = (
            (self.uncached_input_tokens / 1_000_000.0) * self.input_price_per_1m
            + (self.cached_input_tokens / 1_000_000.0) * self.cached_input_price_per_1m
            + (self.output_tokens / 1_000_000.0) * self.output_price_per_1m
        )
        return round(cost, 12)

    @property
    def cache_savings_usd(self) -> float:
        saved = (self.cached_input_tokens / 1_000_000.0) * (self.input_price_per_1m - self.cached_input_price_per_1m)
        return round(saved, 6)

    @property
    def elapsed_hours(self) -> float:
        return (time.monotonic() - self.started_at) / 3600.0

    def record_cycle(
        self,
        uncached_input: int,
        cached_input: int,
        output: int,
        state_payload: str,
    ) -> dict[str, Any]:
        """Record one watchtower cycle and return whether execution is permitted to continue."""
        self.uncached_input_tokens += max(0, int(uncached_input))
        self.cached_input_tokens += max(0, int(cached_input))
        self.output_tokens += max(0, int(output))
        self.cycles_completed += 1

        digest = hashlib.sha256(state_payload.encode("utf-8")).hexdigest()[:16]
        self._recent_hashes.append(digest)
        if len(self._recent_hashes) > self.max_identical_cycles:
            self._recent_hashes.pop(0)

        return self.check_can_continue()

    def check_can_continue(self) -> dict[str, Any]:
        """Evaluate all hard stop conditions: budget cap, wall-clock cap, and stale-loop detection."""
        reasons: list[str] = []
        if self.total_cost_usd >= self.max_budget_usd:
            reasons.append(f"BUDGET_CAP_REACHED (${self.total_cost_usd:.4f} >= ${self.max_budget_usd:.2f})")
        if self.elapsed_hours >= self.max_hours:
            reasons.append(f"MAX_HOURS_REACHED ({self.elapsed_hours:.2f}h >= {self.max_hours:.2f}h)")
        if len(self._recent_hashes) >= self.max_identical_cycles and len(set(self._recent_hashes)) == 1:
            reasons.append(f"STALE_LOOP_HALT ({self.max_identical_cycles} identical state hashes)")

        return {
            "allow_continue": len(reasons) == 0,
            "halt_reasons": reasons,
            "cycles_completed": self.cycles_completed,
            "total_cost_usd": self.total_cost_usd,
            "remaining_budget_usd": round(max(0.0, self.max_budget_usd - self.total_cost_usd), 4),
            "cache_savings_usd": self.cache_savings_usd,
            "elapsed_hours": round(self.elapsed_hours, 4),
        }


@dataclass
class AlertRule:
    id: str
    symbol: str
    condition: str
    threshold: float
    note: str = ""
    enabled: bool = True

    def __post_init__(self) -> None:
        self.symbol = self.symbol.upper().strip()
        if self.condition not in VALID_ALERT_CONDITIONS:
            raise ValueError(f"Unsupported alert condition '{self.condition}'. Valid: {VALID_ALERT_CONDITIONS}")
        if not isfinite(float(self.threshold)):
            raise ValueError("Alert threshold must be finite.")
        self.threshold = float(self.threshold)


DEFAULT_ALERT_RULES = [
    AlertRule("alrt-nvda-140", "NVDA", "price_above", 140.0, "NVDA breakout above $140"),
    AlertRule("alrt-nvda-rsi", "NVDA", "rsi_below", 40.0, "NVDA oversold watch (RSI < 40)"),
    AlertRule("alrt-btc-105k", "BTCUSDT", "price_above", 105000.0, "BTC macro resistance test"),
    AlertRule("alrt-btc-85k", "BTCUSDT", "price_below", 85000.0, "BTC key liquidity support breach"),
]


class AlertStore:
    """JSON-backed persistent alert store for CLI, Web Terminal, MCP, and autonomous Watchtower."""

    _lock = threading.RLock()

    def __init__(self, path: pathlib.Path | str | None = None) -> None:
        self.path = pathlib.Path(path) if path is not None else (pathlib.Path.home() / ".astraterm" / "alerts.json")

    def list_rules(self) -> list[AlertRule]:
        with self._lock:
            if not self.path.exists():
                return list(DEFAULT_ALERT_RULES)
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return [AlertRule(**item) for item in raw]

    def save_rules(self, rules: list[AlertRule]) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = json.dumps([asdict(r) for r in rules], indent=2)
            tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False)
            try:
                with tmp:
                    tmp.write(data)
                pathlib.Path(tmp.name).replace(self.path)
            finally:
                pathlib.Path(tmp.name).unlink(missing_ok=True)

    def add_rule(self, symbol: str, condition: str, threshold: float, note: str = "") -> AlertRule:
        with self._lock:
            rules = self.list_rules()
            rule = AlertRule(
                id=f"alrt-{uuid.uuid4().hex[:8]}",
                symbol=symbol,
                condition=condition,
                threshold=threshold,
                note=note or f"{symbol.upper()} {condition.replace('_', ' ')} {threshold}",
            )
            if not rule.symbol:
                raise ValueError("An alert requires a symbol.")
            if condition.startswith("rsi_") and not 0 <= rule.threshold <= 100:
                raise ValueError("RSI threshold must be between 0 and 100.")
            if condition.startswith("price_") and rule.threshold < 0:
                raise ValueError("Price threshold must be nonnegative.")
            rules.append(rule)
            self.save_rules(rules)
            return rule

    def delete_rule(self, alert_id: str) -> bool:
        with self._lock:
            rules = self.list_rules()
            kept = [r for r in rules if r.id != alert_id]
            if len(kept) == len(rules):
                return False
            self.save_rules(kept)
            return True


def _fetch_symbol_telemetry(symbol: str, offline: bool = False) -> dict[str, Any]:
    sym = symbol.upper().strip()
    if sym.endswith("USDT"):
        cdata = get_crypto_candles(sym, offline=offline)
        closes = np.array([float(c["close"]) for c in cdata["candles"]], dtype=float)
        return {
            "symbol": sym,
            "price": float(cdata["price"]),
            "change_pct": float(cdata["price_change_pct_24h"]),
            "rsi_14": round(float(rsi(closes, 14)[-1]), 2),
            "source_mode": cdata["source_mode"],
        }
    edata = get_equity_candles(sym, offline=offline)
    q = get_equity_quote(sym, offline=offline)
    closes = np.array([float(c["close"]) for c in edata["candles"]], dtype=float)
    return {
        "symbol": sym,
        "price": float(q["price"]),
        "change_pct": float(q["change_pct"]),
        "rsi_14": round(float(rsi(closes, 14)[-1]), 2),
        "source_mode": q["source_mode"],
    }


def evaluate_alerts(rules: list[AlertRule], offline: bool = False) -> list[dict[str, Any]]:
    """Evaluate all alert rules deterministically against live or offline market telemetry."""
    cache: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    for rule in rules:
        if not rule.enabled:
            continue
        if rule.symbol not in cache:
            try:
                cache[rule.symbol] = _fetch_symbol_telemetry(rule.symbol, offline=offline)
            except KeyError:
                results.append(
                    {
                        **asdict(rule),
                        "status": "UNAVAILABLE",
                        "triggered": False,
                        "current_value": None,
                        "source_mode": "error",
                    }
                )
                continue
        snap = cache[rule.symbol]
        if rule.condition == "price_above":
            cur, hit = snap["price"], snap["price"] >= rule.threshold
        elif rule.condition == "price_below":
            cur, hit = snap["price"], snap["price"] <= rule.threshold
        elif rule.condition == "rsi_below":
            cur, hit = snap["rsi_14"], snap["rsi_14"] <= rule.threshold
        elif rule.condition == "rsi_above":
            cur, hit = snap["rsi_14"], snap["rsi_14"] >= rule.threshold
        elif rule.condition == "change_pct_above":
            cur, hit = snap["change_pct"], snap["change_pct"] >= rule.threshold
        else:
            cur, hit = snap["change_pct"], snap["change_pct"] <= rule.threshold

        results.append(
            {
                **asdict(rule),
                "status": "TRIGGERED" if hit else "ACTIVE",
                "triggered": bool(hit),
                "current_value": round(float(cur), 2),
                "source_mode": snap["source_mode"],
            }
        )
    return results


@fresh_json_cache()
def run_watchtower_cycle(
    symbols: list[str],
    alert_store: AlertStore | None = None,
    budget_guard: WatchtowerBudgetGuard | None = None,
    log_path: pathlib.Path | str | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Execute one deterministic Watchtower surveillance cycle, audit alerts & log JSONL telemetry."""
    guard = budget_guard or WatchtowerBudgetGuard()
    store = alert_store or AlertStore()
    syms = [s.upper().strip() for s in symbols if s.strip()]

    quotes = {s: _fetch_symbol_telemetry(s, offline=offline) for s in syms}
    ust = get_yield_curve(offline=offline)
    rules = [r for r in store.list_rules() if not syms or r.symbol in syms]
    evaluated = evaluate_alerts(rules, offline=offline)
    triggered = [e for e in evaluated if e["triggered"]]

    state_fingerprint = json.dumps(
        {"quotes": {k: v["price"] for k, v in quotes.items()}, "triggered": [t["id"] for t in triggered]},
        sort_keys=True,
    )
    budget_status = guard.record_cycle(0, 0, 0, state_fingerprint)

    cycle_record = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "symbols": syms,
        "quotes": quotes,
        "ust_2s10s_bps": ust["spread_2s10s_bps"],
        "ust_regime": ust["curve_regime"],
        "alerts_checked": len(evaluated),
        "alerts_triggered": triggered,
        "budget_status": budget_status,
    }

    if log_path is not None:
        lp = pathlib.Path(log_path)
        lp.parent.mkdir(parents=True, exist_ok=True)
        with lp.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(cycle_record) + "\n")

    return cycle_record


def run_autonomous_watchtower(
    symbols: list[str],
    interval_sec: float = 60.0,
    max_cycles: int = 1,
    max_hours: float = 24.0,
    max_budget_usd: float = 5.0,
    alert_store: AlertStore | None = None,
    log_path: pathlib.Path | str | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Run max_cycles (default 1) deterministic local alert checks in the caller's foreground process.

    Gated by WatchtowerBudgetGuard before each cycle; does not spawn a background 24h daemon or make LLM calls.
    """
    guard = WatchtowerBudgetGuard(max_hours=max_hours, max_budget_usd=max_budget_usd)
    history: list[dict[str, Any]] = []
    for idx in range(max_cycles):
        if not guard.check_can_continue()["allow_continue"]:
            break
        rec = run_watchtower_cycle(
            symbols=symbols,
            alert_store=alert_store,
            budget_guard=guard,
            log_path=log_path,
            offline=offline,
        )
        history.append(rec)
        if idx + 1 < max_cycles and guard.check_can_continue()["allow_continue"] and interval_sec > 0:
            remaining = max(0.0, (guard.max_hours - guard.elapsed_hours) * 3600.0)
            time.sleep(min(interval_sec, remaining))

    return {
        "cycles_run": len(history),
        "symbols": [s.upper().strip() for s in symbols if s.strip()],
        "total_triggered": sum(len(c["alerts_triggered"]) for c in history),
        "final_guard_status": guard.check_can_continue(),
        "cycles": history,
    }
