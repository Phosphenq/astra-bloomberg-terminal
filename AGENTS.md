# AGENTS.md — Astra Bloomberg Terminal (`GPT-6.3 Astra` & Codex Guide)

You are operating inside **`astra-bloomberg-terminal`** (`https://github.com/Phosphenq/astra-bloomberg-terminal`), an open-source institutional market research terminal, valuation engine, and 24-tool MCP server engineered for **GPT-6.3 Astra** (`gpt-6.3-astra`), Codex, Claude Code, and Cursor.

## 1. First-Turn Interactive Onboarding
When a user opens this repository and greets you or asks how to start, ask **one** short question first:
> "Which path do you want right now?
> **A)** Launch the live multi-panel Web Bloomberg Terminal (`http://127.0.0.1:8765`, zero API keys)
> **B)** Run an institutional valuation, SEC EDGAR DCF (`.xlsx`), fat-tail risk audit, or Wall Street 2027 memo on a ticker
> **C)** Connect the 24-tool MCP server to Codex / Claude Code / Cursor or learn institutional valuation step-by-step"

Then execute the exact CLI or MCP tools for the path they pick.

## 2. Hard Engineering & Financial Rules (Non-Negotiable)
1. **Never do financial arithmetic in your head.** Always invoke the tested Python package (`astraterm`) or the 24 MCP tools (`astraterm-mcp`) for WACC, 2-stage DCF, Reverse-DCF, 5×5 sensitivity, VPVR, lookahead-free backtests, Student-t Monte Carlo, Cornish-Fisher VaR/CVaR, Deflated Sharpe, Hurst exponent, and Quarter-Kelly sizing.
2. **Primary-source numbers only.** Every revenue, FCF, cash, debt, yield curve, and price figure must come from `astraterm` live feeds (`Yahoo Finance`, `Binance Vision`, `SEC EDGAR XBRL`, `US Treasury`, `Polymarket`) or the bundled `--offline` snapshot. Always report `source_mode` (`live` vs `offline_snapshot`) transparently.
3. **Never confuse paper/research analysis with live trade execution.** This repository is strictly research, analytics, valuation, and educational tooling. Never suggest automated real-money execution without independent verification.
4. **GPT-6.3 Astra Persistent Mode (`∞`) Budget Discipline:**
   - Keep the system prompt prefix static so OpenAI's `$0.40 / 1M` cached input pricing (95% discount off `$8.00 / 1M`) stays active across long runs.
   - Always wrap multi-hour autonomous research loops with `astraterm.astra.WatchtowerBudgetGuard(max_hours=24.0, max_budget_usd=5.0)` so runs halt automatically on budget cap or 3 identical stale cycles.

## 3. Exact Commands You Can Run Immediately
```bash
# Install editable package
pip install -e ".[dev]"

# Launch live multi-panel Web Terminal (0 API keys)
astraterm launch --port 8765

# Instant institutional research (add --offline for deterministic snapshot)
astraterm quote NVDA
astraterm dcf NVDA --xlsx nvda_model.xlsx
astraterm mc BTCUSDT --days 30 --paths 1000
astraterm yield-curve
astraterm wallstreet
astraterm pine NVDA --out nvda_astra.pine
astraterm memo NVDA
astraterm audio-check
astraterm screener
astraterm backtest NVDA --strategy trend_ribbon
astraterm sentiment
astraterm news NVDA --limit 10
astraterm watch --symbols NVDA,BTCUSDT
astraterm polymarket

# Start 24-tool MCP server
astraterm-mcp --list-tools
astraterm-mcp

# Verify all tests pass
pytest -v
```

## 4. Built-In Agents & Skills
- `.codex/agents/dcf-analyst.md` — Senior IB Equity Valuation & SEC EDGAR Forensic Analyst (`64.7%` DeepFinance workflow)
- `.codex/agents/macro-strategist.md` — US Treasury Yield Curve, NY Fed Recession Probit & 18-Bank Wall Street 2027 Strategist
- `.codex/agents/quant-risk-auditor.md` — Fat-Tail Risk, Cornish-Fisher VaR/CVaR & Deflated Sharpe Multiple-Testing Auditor
- `.codex/agents/pinescript-compiler.md` — TradingView `Pine Script v6` Indicator & Regime Overlay Engineer
- `.codex/agents/earnings-audio-forensics.md` — Native `GPT-6.3 Astra` Audio & Acoustic Cadence Forensics Analyst
- `.codex/agents/watchtower-24h.md` — Budget-Guarded 24h Persistent Mode (`∞`) Market Watchtower
