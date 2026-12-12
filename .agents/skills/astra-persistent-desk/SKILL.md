---
name: astra-persistent-desk
description: Configure and run budget-guarded 24h GPT-6.3 Astra Persistent Mode watchtower loops with cached prompt alignment ($0.40/1M) and kill-switches.
---
# Skill: GPT-6.3 Astra 24h Persistent Mode Desk

1. Keep the system prompt prefix fixed (`astraterm.astra.memo_engine.STABLE_SYSTEM_PREFIX`) to capture the 95% cached-input discount (`$0.40/1M` vs `$8.00/1M`).
2. Wrap every cycle in `WatchtowerBudgetGuard(max_hours=24.0, max_budget_usd=5.0)` and halt immediately when `allow_continue == False`.
