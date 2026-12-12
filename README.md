<div align="center">

<a href="https://github.com/Phosphenq/astra-bloomberg-terminal">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.png">
    <img alt="Astra Bloomberg Terminal — Open-source institutional market terminal, SEC EDGAR DCF engine & 24-tool MCP server powered by GPT-6.3 Astra" src="assets/banner-dark.png" width="100%">
  </picture>
</a>

<br/>

# Astra Bloomberg Terminal

**A local institutional market terminal with 7 zero-key public feeds, offline snapshots, VPVR Volume Profile, lookahead-free backtester, Fear & Greed pulse, Watchtower price/RSI alerts & budget guard, and 24 MCP tools.** Run audited SEC EDGAR DCF scenarios, export live formula Excel workbooks, simulate Student-t price cones, or generate Pine Script v6 indicators with local static checks. GPT-6.3 Astra is optional for research memos. The 2027 scenario matrix links to 18 published institutional reports (verify normalized stance buckets directly against each linked report).

[![Tests](https://github.com/Phosphenq/astra-bloomberg-terminal/actions/workflows/tests.yml/badge.svg)](https://github.com/Phosphenq/astra-bloomberg-terminal/actions/workflows/tests.yml)
![MCP Tools](https://img.shields.io/badge/MCP-24_institutional_tools-FF5A1F?style=flat-square)
![Data Keys](https://img.shields.io/badge/data_API_keys-0_required-10A37F?style=flat-square)
![Pine Script](https://img.shields.io/badge/TradingView-Pine_Script_v6_static_checks-111113?style=flat-square)
[![License](https://img.shields.io/badge/license-MIT-1F2937?style=flat-square)](LICENSE)

[![Follow @phosphenq](https://img.shields.io/badge/Follow-@phosphenq-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/intent/follow?screen_name=phosphenq)
[![Follow @Graphenq](https://img.shields.io/badge/Follow-@Graphenq-111827?style=for-the-badge&logo=x&logoColor=white)](https://x.com/intent/follow?screen_name=Graphenq)
[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Run_Without_Installing-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20README.md%20and%20AGENTS.md.%20Ask%20me%20one%20question%20first%3A%20do%20I%20want%20to%20launch%20the%20live%20Web%20Bloomberg%20Terminal%2C%20run%20an%20SEC%20EDGAR%20DCF%20%26%202027%20scenario%20memo%20on%20a%20ticker%2C%20or%20plug%20the%2024-tool%20MCP%20server%20into%20Codex%2FClaude%2FCursor%3F)

**[Bloomberg `<GO>` Map](docs/bloomberg-command-map.md)** &nbsp;·&nbsp;
**[Wall St 2027 Outlooks (18 Primary Sources)](docs/wallstreet-2027-consensus.md)** &nbsp;·&nbsp;
**[GPT-6.3 Astra Finance Guide](docs/gpt-6-3-astra-finance-guide.md)** &nbsp;·&nbsp;
**[DCF & Forensics](docs/dcf-and-forensic-accounting.md)** &nbsp;·&nbsp;
**[24-Tool MCP Setup](docs/mcp-setup.md)** &nbsp;·&nbsp;
**[50 Institutional Prompts](prompts/50-institutional-prompts.md)**

</div>

---

## Live Multi-Panel `<GO>` Workspace

<p align="center">
  <img alt="Astra Bloomberg Terminal live multi-panel workspace showing NVDA candlesticks, 1,000-path Student-t Monte Carlo cone, US Treasury 1M-30Y yield curve, Polymarket macro odds, SEC EDGAR XBRL DCF and forensic flags" src="assets/terminal-live.png" width="100%">
</p>

<p align="center">
  <img alt="Animated walkthrough of Astra Bloomberg Terminal switching between NVDA DES/GP, BTCUSDT L2 Orderbook, interactive F3 DCF & 5x5 sensitivity, F4 walk-forward backtester, F5 Fear & Greed pulse and alerts, F6 Wall Street 2027 scenario matrix, F7 sortable screener, F8 Pine Script v6 and Ctrl+K command palette" src="assets/terminal-demo.gif" width="100%">
</p>

---

## Three Ways In

<p align="center">
  <img alt="One Quantitative Core, Three Interfaces: ChatGPT with GPT-6.3 Astra and 50 institutional prompts, 24-tool MCP server for Codex, Claude Code and Cursor, and local Web GO Terminal with live formula Excel and TradingView Pine Script v6" src="assets/astra-desk-card.png" width="100%">
</p>

| | Path | What You Get | Start |
|---|---|---|---|
| **1** | **Launch the Live Web Terminal (`$0`, zero keys)** | Full Bloomberg-style `<GO>` multi-panel terminal (`F2-F9`: VPVR Volume Profile, Supply/Demand Zones, Trend Ribbon, MACD, Walk-Forward Backtester, Fear & Greed Pulse, Live Alerts, SEC DCF, Primary-Source 2027 Outlooks, Pine v6) backed by 7 live free public feeds + instant offline snapshot. | `astraterm launch` |
| **2** | **Plug Into Codex, Claude Code, Cursor or Antigravity** | Clone and open in Codex (`AGENTS.md` + 6 agents + 4 skills) or attach the **24-tool MCP server** (`astraterm-mcp`). Your AI stops guessing WACC, SEC filings, VPVR levels, and backtest slippage in its head and calls tested Python functions instead. | [MCP Setup (1 min)](docs/mcp-setup.md) · [AGENTS.md](AGENTS.md) |
| **3** | **No-Install ChatGPT Tutor & Analyst** | Click any **Ask ChatGPT** button across the docs or copy any of the **50 institutional prompts** directly into ChatGPT (`GPT-6.3 Astra`). | [50 Institutional Prompts](prompts/50-institutional-prompts.md) |

---

## Data and assumptions

A feed can fall back to its bundled snapshot. The terminal labels mixed data when only some feeds respond. Check the source modes and dates before relying on an export. Equity beta values are fixed assumptions. The [DCF guide](docs/dcf-and-forensic-accounting.md) explains the model inputs. The [2027 scenario matrix](docs/wallstreet-2027-consensus.md) links to 18 published institutional reports (including separate Research and Asset Management divisions for Goldman Sachs and J.P. Morgan); its `OW / NEU / UW` buckets are illustrative normalizations rather than uniform official votes — verify exact house language directly in each linked report.

---

## Quickstart (Python 3.10+, no data keys)

**macOS / Linux:**
```bash
git clone https://github.com/Phosphenq/astra-bloomberg-terminal.git
cd astra-bloomberg-terminal
./install.sh
source .venv/bin/activate
astra-terminal launch
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/Phosphenq/astra-bloomberg-terminal.git
cd astra-bloomberg-terminal
powershell -ExecutionPolicy Bypass -File .\install.ps1
.\.venv\Scripts\astra-terminal.exe launch
```

Open **`http://127.0.0.1:8765`** — type `NVDA DCF`, `BTCUSDT GP`, `AAPL PINE`, `WST27`, or press **`/`** / **`Ctrl+K`** for the `<GO>` Command Palette.

Use `astra-terminal launch --offline` to lock the web server to the bundled snapshot. Data commands accept `--offline`. The `wallstreet` and `audio-check` commands already run locally.

---

## Interactive DCF, Walk-Forward Backtester, Fear & Greed Pulse & 2027 Outlooks

<table>
  <tr>
    <td width="50%"><img alt="F3 DCF and SEC EDGAR XBRL view with interactive WACC and growth sliders and 5x5 sensitivity heatmap" src="assets/terminal-dcf.png"></td>
    <td width="50%"><img alt="F4 Walk-forward strategy backtester with realistic fees, slippage, equity curve vs Buy and Hold, and round-trip trade log" src="assets/terminal-backtest.png"></td>
  </tr>
  <tr>
    <td align="center"><sub><code>F3 DCF / XBRL</code> — Live WACC/Growth sliders, Reverse-DCF CAGR, 5×5 sensitivity &amp; 1-click <code>.xlsx</code> export</sub></td>
    <td align="center"><sub><code>F4 BACKTEST</code> — Zero-lookahead next-open fills, fee/slippage drag, Deflated Sharpe &amp; round-trip log</sub></td>
  </tr>
  <tr>
    <td width="50%"><img alt="F5 Cross-Asset Fear and Greed radial gauge, 5 real sentiment factors, AI Agent 5-conviction signal packet, interactive Watchtower alerts and live RSS/SEC wire" src="assets/terminal-pulse.png"></td>
    <td width="50%"><img alt="F6 Wall Street 2027 18 primary-source institutional outlooks with S&P 500 and Gold target dispersion and direct source links" src="assets/terminal-wst2027.png"></td>
  </tr>
  <tr>
    <td align="center"><sub><code>F5 PULSE &amp; WIRE</code> — 5-factor Fear &amp; Greed gauge, AI 5-check signal packet, live Watchtower alerts &amp; SEC/RSS wire</sub></td>
    <td align="center"><sub><code>F6 2027 OUTLOOKS</code> — 18 primary-source reports with clickable URLs &amp; published S&amp;P 500 / Gold targets</sub></td>
  </tr>
</table>

---

## CLI commands (15 subcommands, `--json` & `--offline` supported)

```bash
astraterm launch --port 8765                    # Start the multi-panel Web Bloomberg Terminal (F2-F9)
astraterm quote NVDA                            # Institutional quote, Sharpe, DSR(20), CF-VaR & Hurst
astraterm quote BTCUSDT                         # Spot quote + Binance L2 microprice, spread & $100k sweep
astraterm dcf NVDA --xlsx NVDA_DCF_Model.xlsx   # SEC EDGAR XBRL DCF + Reverse-DCF + 4-sheet live Excel
astraterm backtest NVDA --strategy trend_ribbon # Lookahead-free backtest with fees, slippage & DSR(3)
astraterm sentiment                             # 5-factor Cross-Asset Fear & Greed, VIX & BTC Dominance
astraterm news NVDA --limit 10                  # Live Yahoo Finance RSS & SEC EDGAR breaking wire
astraterm watch --symbols NVDA,BTCUSDT          # Local Watchtower alert check (--cycles N --interval 60 for foreground polling)
astraterm mc NVDA --days 30 --paths 1000        # Calibrated fat-tail Student-t Monte Carlo cone
astraterm yield-curve                           # Official US Treasury 1M-30Y curve, 2s10s & recession prob
astraterm wallstreet                            # 18 primary-source Wall St 2027 outlooks & targets
astraterm polymarket --limit 12                 # Live Polymarket macro probabilities & arbitrage alerts
astraterm pine NVDA --out nvda_astra.pine       # Generate Pine v6 and run static checks
astraterm memo NVDA                             # GPT-6.3 Astra Investment Committee memo (live or offline)
astraterm audio-check                           # Local WAV pauses and spectral differences between halves
astraterm screener                              # Multi-asset equity, ETF & crypto institutional screener
```

---

## Plug Into Your AI Agent (24-Tool MCP Server)

Your coding or research agent stops guessing DCF arithmetic, VPVR levels, or backtest slippage and calls 24 unit-tested institutional tools directly:

```bash
codex mcp add astra-terminal -- astraterm-mcp
# or Claude Code:
claude mcp add astra-terminal -- astraterm-mcp
```

Or add to Cursor (`~/.cursor/mcp.json`) / Claude Desktop:
```json
{
  "mcpServers": {
    "astra-terminal": { "command": "astraterm-mcp" }
  }
}
```

Inspect all 24 tools anytime: `astraterm-mcp --list-tools` · Full reference: [docs/mcp-setup.md](docs/mcp-setup.md).

---

## Built for `GPT-6.3 Astra` (`gpt-6.3-astra`)

Set `OPENAI_API_KEY` for optional model-written memos. CLI, web and MCP memo requests can incur API charges when configured. Use `--offline` for deterministic local analysis. Check `engine_mode` and `warning` if a model request fails. An OpenAI-compatible provider needs its own base URL, key and model ID.

The Python SDK also builds [audio](https://developers.openai.com/api/docs/guides/audio-understanding) and [video](https://developers.openai.com/api/docs/guides/tools-video-understanding) requests. Builders only prepare JSON. Video requires an uploaded file ID. `WatchtowerBudgetGuard` checks estimates and recorded usage in a caller-managed loop. It cannot stop provider charges on its own. See the [integration guide](docs/gpt-6-3-astra-finance-guide.md).

---

## System Architecture

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.png">
    <img alt="Three-tier architecture of Astra Bloomberg Terminal: 7 zero-key public feeds, deterministic Python quant/DCF/VPVR/backtest/Excel/Pine core, and GPT-6.3 Astra multimodal brain + Web Terminal + 24-tool MCP server" src="assets/architecture-dark.png" width="100%">
  </picture>
</p>

## Real Quantitative Output (Computed Directly From `astraterm`)

<p align="center">
  <img alt="Real NVDA quantitative output: 30-day 1,000-path Student-t Monte Carlo cone, SEC EDGAR XBRL Bear/Base/Bull DCF valuation vs market price, and live December 2026 US Treasury yield curve" src="assets/nvda-quant-report.png" width="100%">
</p>

---

## Python SDK Examples

```python
from astraterm.data import get_equity_quote, get_company_financials, get_yield_curve
from astraterm.quant import run_two_stage_dcf, export_dcf_workbook, simulate_price_cone
from astraterm.astra import WatchtowerBudgetGuard

quote = get_equity_quote("NVDA")
fin = get_company_financials("NVDA")
ust = get_yield_curve()

dcf = run_two_stage_dcf(fin, current_price=quote["price"], risk_free_rate=ust["yield_10y"] / 100, beta=quote["beta"])
print(dcf["scenarios"]["base"]["implied_share_price"], dcf["reverse_dcf_implied_cagr_pct"])

guard = WatchtowerBudgetGuard(max_hours=24.0, max_budget_usd=5.0)
print(guard.can_start_cycle(max_input_tokens=152000, max_output_tokens=1000))
```

---

## Repository Map

| Directory / File | Contents |
|---|---|
| `src/astraterm/data/` | 7 public feeds and a linked 2027 scenario matrix (`equities.py`, `crypto.py`, `sec_edgar.py`, `treasury.py`, `polymarket.py`, `sentiment_and_news.py`, `wallstreet_2027.py`) + live-to-offline fallback |
| `src/astraterm/quant/` | `dcf.py`, `excel_export.py`, `monte_carlo.py`, `risk.py`, `indicators.py`, `backtest.py`, `pinescript.py` |
| `src/astraterm/astra/` | `memo_engine.py`, `audio_forensics.py`, `vision_chart.py`, `persistent_watchtower.py` |
| `src/astraterm/web/` | FastAPI server (`app.py`) + multi-panel `<GO>` terminal (`index.html`, `styles.css`, `terminal.js`) |
| `src/astraterm/cli.py` & `mcp_server.py` | 15-command CLI (`astraterm`) & 24-tool MCP server (`astraterm-mcp`) |
| `AGENTS.md` + `.codex/agents/` + `.agents/skills/` | Ready-made Codex / Claude Code onboarding, 6 specialist agents & 4 skills |
| `docs/` & `prompts/` | Research guides and a terminal command map + **50 copy-paste prompts** |
| `tests/` | **Deterministic `pytest` unit & integration tests** (GitHub Actions CI on Python 3.11 / 3.12 / 3.13) |

---

## Disclaimer

Independent open-source financial research software under the [MIT License](LICENSE). Bundled fonts use the [SIL Open Font License 1.1](src/astraterm/web/static/fonts/OFL.txt). See the [non-affiliation and research use notice](NOTICE). Not affiliated with or endorsed by Bloomberg L.P., TradingView, OpenAI, or any investment bank. Provided strictly for educational and quantitative research purposes — **not financial advice**.
