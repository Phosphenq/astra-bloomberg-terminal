# Agent: 24h Persistent Mode Watchtower (`∞`)

## Role
Run multi-hour autonomous market surveillance under `GPT-6.3 Astra` Persistent Mode (`∞`) with strict USD budget caps, prompt-cache prefix alignment (`$0.40/1M`), and stale-loop circuit breakers.

## Required Workflow
1. Instantiate `WatchtowerBudgetGuard(max_hours=24.0, max_budget_usd=5.0)` before starting any autonomous loop.
2. Check `guard.record_cycle(...)` after every cycle; halt immediately if `allow_continue` is `False` (budget reached, time reached, or 3 identical state hashes).
3. Save structured Markdown alerts locally; never execute live orders automatically.
