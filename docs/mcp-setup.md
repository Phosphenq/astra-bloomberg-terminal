# MCP Server Setup (24 Institutional Tools for Codex, Claude Code, Cursor & Antigravity)

LLMs should **never** guess DCF math, SEC filings, VPVR levels, backtest slippage, or Treasury yields from memory. Connect `astraterm-mcp` in 60 seconds so your coding or research agent calls 24 deterministic, tested Python tools directly.

## 1. Install
```bash
pip install -e .
astraterm-mcp --list-tools
```

## 2. Connect Your Client

| Client | 1-Command / Config Setup |
|---|---|
| **Codex CLI** | `codex mcp add astra-terminal -- astraterm-mcp` |
| **Claude Code** | `claude mcp add astra-terminal -- astraterm-mcp` |
| **Cursor** | Add JSON block below to `~/.cursor/mcp.json` |
| **Claude Desktop** | Settings → Developer → Edit Config → add JSON below |

```json
{
  "mcpServers": {
    "astra-terminal": {
      "command": "astraterm-mcp"
    }
  }
}
```

> If `astraterm-mcp` is not on your PATH, point directly to Python:
> `"command": "python", "args": ["-m", "astraterm.mcp_server"]`

## 3. All 24 Exposed Tools
1. `get_market_snapshot`
2. `get_historical_candles`
3. `get_crypto_orderbook`
4. `get_sec_edgar_financials`
5. `get_sec_recent_filings`
6. `run_dcf_valuation`
7. `run_reverse_dcf`
8. `export_dcf_excel`
9. `run_monte_carlo_cone`
10. `compute_risk_metrics`
11. `check_strategy_deflated_sharpe`
12. `get_us_treasury_yield_curve`
13. `get_polymarket_macro_odds`
14. `query_wallstreet_2027_consensus`
15. `compile_tradingview_pinescript_v6`
16. `analyze_call_audio_cadence`
17. `generate_ic_research_memo`
18. `list_bloomberg_command_codes`
19. `get_market_fear_and_greed`
20. `get_breaking_market_news`
21. `compute_volume_profile_and_zones`
22. `get_ai_agent_signal_packet`
23. `run_walkforward_backtest`
24. `evaluate_watchtower_alerts`
