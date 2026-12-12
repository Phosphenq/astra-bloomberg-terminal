# Bloomberg Terminal `<GO>` Command Map (40 Institutional Codes → Free Astra Equivalents)

[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Explain_Any_Bloomberg_Code-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20docs%2Fbloomberg-command-map.md.%20Act%20as%20my%20institutional%20desk%20mentor%20and%20walk%20me%20through%20the%2010%20most%20important%20Bloomberg%20functions%20and%20their%20free%20astraterm%20equivalents.)

Every institutional analyst learns the keyboard grammar of a `$24,000/yr` Bloomberg Terminal: `<TICKER> <FUNCTION> <GO>`. Below is the 1-to-1 translation into free, open-source **Astra Bloomberg Terminal** Web `<GO>`, CLI, and MCP commands.

| Bloomberg Code | Institutional Function | Astra Web `<GO>` | Astra CLI Command | Astra MCP Tool |
|---|---|---|---|---|
| `DES` | Security Description & Overview | `NVDA DES` (`F2`) | `astraterm quote NVDA` | `get_market_snapshot` |
| `GP` | Historical Price & Candlestick Chart | `NVDA GP` (`F2`) | `astraterm mc NVDA` | `get_historical_candles` |
| `GPO` | OHLC Bar & Technical Overlay Chart | `NVDA GP` (`F2`) | `astraterm pine NVDA` | `compile_tradingview_pinescript_v6` |
| `FA` | Financial Analysis (Income / Cash Flow) | `NVDA FA` (`F3`) | `astraterm dcf NVDA` | `get_sec_edgar_financials` |
| `DCF` | 2-Stage Discounted Cash Flow Valuation | `NVDA DCF` (`F3`) | `astraterm dcf NVDA --xlsx nvda.xlsx` | `run_dcf_valuation` |
| `WACC` | Weighted Average Cost of Capital | `NVDA DCF` (`F3`) | `astraterm dcf NVDA --wacc 0.095` | `run_dcf_valuation` |
| `REVDCF` | Reverse-DCF Market-Implied Growth | `NVDA DCF` (`F3`) | `astraterm dcf NVDA` | `run_reverse_dcf` |
| `XLTP` | Excel Formula Valuation Template Export | `EXPORT .XLSX` button | `astraterm dcf NVDA --xlsx model.xlsx` | `export_dcf_excel` |
| `FIL` / `CF` | SEC Corporate Filings (`10-K`/`10-Q`/`8-K`) | `F2` / `F3` Filings Strip | `astraterm dcf NVDA --json` | `get_sec_recent_filings` |
| `YCRV` | Sovereign Yield Curve (`1M–30Y`) | `YCRV` (`F2`) | `astraterm yield-curve` | `get_us_treasury_yield_curve` |
| `GC` | Yield Curve Historical Comparison | `YCRV` (`F2` dashed line) | `astraterm yield-curve --json` | `get_us_treasury_yield_curve` |
| `FED` / `WIRP` | Fed Policy & Recession Implied Odds | `F2` Macro + Polymarket | `astraterm polymarket` | `get_polymarket_macro_odds` |
| `ECST` | Global Macro Scenario Matrix (18 Linked Reports) | `WST27` (`F6`) | `astraterm wallstreet` | `query_wallstreet_2027_consensus` |
| `ANR` | Normalized 2027 Institutional Stances | `WST27` (`F6`) | `astraterm wallstreet` | `query_wallstreet_2027_consensus` |
| `EQS` | Multi-Asset Equity & Crypto Screener | `EQS` (`F7`) | `astraterm screener` | `get_market_snapshot` |
| `PORT` / `MARS` | Portfolio Fat-Tail Risk, VaR & CVaR | `F2` Risk Quadrant | `astraterm quote NVDA` | `compute_risk_metrics` |
| `HVG` | Historical Realized Volatility & Hurst | `F2` Risk Quadrant | `astraterm quote NVDA` | `compute_risk_metrics` |
| `OVME` / `MC` | Fat-Tail Monte Carlo Price Distribution | `F2` Chart + 30D Cone | `astraterm mc NVDA --days 30` | `run_monte_carlo_cone` |
| `BTST` / `BT` | Walk-Forward Strategy Backtest & DSR Audit | `NVDA BT` (`F4`) | `astraterm backtest NVDA` | `run_walkforward_backtest` |
| `SENT` / `FNG` | Cross-Asset Fear & Greed & AI Signal Packet | `SENT` (`F5`) | `astraterm sentiment` | `get_market_fear_and_greed` |
| `TOP` / `NEWS` | Live RSS & SEC EDGAR Breaking Wire | `NEWS` (`F5`) | `astraterm news NVDA` | `get_breaking_market_news` |
| `ALRT` | Local Watchtower Price & RSI Alerts | `ALRT` (`F5`) | `astraterm watch --symbols NVDA` | `evaluate_watchtower_alerts` |
| `QM` / `BOOK` | L2 Orderbook Depth & Microprice | `BTCUSDT GP` (`F2`) | `astraterm quote BTCUSDT` | `get_crypto_orderbook` |
| `EVT` / `CALL` | Earnings & FOMC Call Audio Forensics | CLI / Astra Audio | `astraterm audio-check` | `analyze_call_audio_cadence` |
| `PINE` | TradingView Pine Script v6 Overlay (static checks) | `NVDA PINE` (`F8`) | `astraterm pine NVDA` | `compile_tradingview_pinescript_v6` |
| `BI` / `RES` | Senior Analyst Investment Memo | `NVDA MEMO` (`F9`) | `astraterm memo NVDA` | `generate_ic_research_memo` |
| `COMP` | Multi-Ticker Cross-Asset Comparison | `EQS` (`F7` sortable) | `astraterm screener` | `get_market_snapshot` |
| `SPLC` / `RV` | Peer Multiples & Cash-Flow Forensics | `F3` Forensic Score | `astraterm dcf NVDA` | `get_sec_edgar_financials` |
| `HELP` | Command Palette & Function Directory | `F1` / `/` / `Ctrl+K` | `astraterm --help` | `list_bloomberg_command_codes` |
