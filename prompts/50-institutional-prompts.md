# 50 Institutional Copy-Paste Prompts for GPT-6.3 Astra, Codex & ChatGPT

[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Run_Prompt_Library-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20prompts%2F50-institutional-prompts.md.%20Ask%20me%20which%20desk%20%28Valuation%2C%20Macro%202027%2C%20Quant%20Risk%2C%20Chart%20%26%20Pine%20v6%2C%20or%20Audio%20%26%20Polymarket%29%20I%20want%20to%20run%20first.)

Copy any prompt below directly into **Codex** (with `astraterm-mcp` attached) or **ChatGPT (GPT-6.3 Astra)**.

---

## Desk 1: Equity Valuation & SEC EDGAR Forensics (Prompts 1–10)
1. **Full IC Valuation Tear-Sheet:** `Run astraterm dcf NVDA and get_sec_edgar_financials. Compare Base DCF fair value vs Reverse-DCF implied 5Y FCF CAGR, list all 3 forensic flags, and write a 1-page Investment Committee verdict.`
2. **Reverse-DCF Reality Check:** `Call run_reverse_dcf on AAPL, MSFT, GOOGL, AMZN, and META using today's live 10Y Treasury yield. Rank them from cheapest implied growth to most expensive implied growth.`
3. **Live Formula Excel Deliverable:** `Run export_dcf_excel for NVDA and verify the sensitivity grid at ±150 bps WACC. Summarize the Bear, Base, and Bull share prices in a compact table.`
4. **Forensic Earnings Quality Audit:** `Compare FCF / Net Income conversion and YoY operating margin delta (bps) across NVDA, AAPL, MSFT, AMZN, and TSLA. Flag any company below 0.70x cash conversion.`
5. **10-K Footnote Red-Flag Sweep (`1.05M` Context):** `Pull get_sec_recent_filings for NVDA. Outline the 7 footnote disclosures a short-seller checks first in the latest 10-K (customer concentration, inventory days, SBC dilution, off-balance-sheet commitments, revenue recognition).`
6. **CapEx Supercycle Stress Test:** `Re-run NVDA DCF assuming hyperscaler capex slows and 5Y FCF CAGR drops by 700 bps while WACC rises +100 bps. What is the downside floor?`
7. **Net Cash Fortress Screen:** `Rank all 7 SEC-covered mega-caps by Net Cash ($B) and Debt/FCF ratio. Identify which balance sheets benefit from 4.8%+ short-term Treasury yields.`
8. **Bear Case Steelman:** `Using real SEC XBRL history from astraterm, write the strongest possible institutional short thesis on TSLA with exact valuation multiples and margin math.`
9. **Capital Allocation Scorecard:** `Compare share dilution vs buyback trajectory alongside operating cash flow growth for AAPL vs META.`
10. **Boardroom Sensitivity Memo:** `Explain to a non-technical CFO why +75 bps in the US 10Y Treasury yield moves long-duration tech DCF fair value more than near-term cash cows.`

---

## Desk 2: Macro, US Treasury Curve & Wall Street 2027 (Prompts 11–20)
11. **Live Yield Curve Briefing:** `Call get_us_treasury_yield_curve. Report 3M, 2Y, 10Y, 30Y yields, 2s10s and 3m10y spreads in bps, curve regime, and the NY Fed 12M recession probability.`
12. **18-Bank 2027 Consensus Breakdown:** `Call query_wallstreet_2027_consensus. Summarize the #1 most crowded consensus trade across Goldman Sachs, J.P. Morgan, Morgan Stanley, UBS, BlackRock, and 13 other banks — and identify the exact contrarian dissenters.`
13. **Duration Showdown (Goldman vs Morgan Stanley):** `Contrast why Goldman Sachs and BlackRock are Underweight US Treasury Duration for 2027 while Morgan Stanley, UBS, and PGIM are Overweight. Cross-check against today's live 10Y yield.`
14. **2027 Portfolio Stress Test:** `Given a 60% US Tech / 20% Long Treasury / 20% Cash portfolio, stress-test it against the top 3 downside risks cited across the 18 bank 2027 outlooks.`
15. **Yield Curve Steepener Design:** `Explain how a 2s10s Treasury steepener (favored by Barclays and ING for 2027) behaves in bull-steepening vs bear-steepening scenarios.`
16. **Gold & Real Assets Macro Check:** `Pull get_market_snapshot for GLD and TLT alongside query_wallstreet_2027_consensus. Evaluate why gold remains a high-conviction institutional hedge at 4.8%+ nominal yields.`
17. **AI Power Grid Bottleneck Map:** `Extract every 2027 bank outlook mentioning power infrastructure, electrification, or data-center energy bottlenecks and map the investable sub-sectors.`
18. **US vs Ex-US Rotation Check:** `Compare SPY vs QQQ volatility and Sharpe against the 18 banks' stance on US Equities vs Global Ex-US Equities for 2027.`
19. **Fiscal Deficit Term-Premium Shock:** `Simulate how a +75 bps spike in 10Y Treasury yields shifts CAPM WACC and Base DCF valuations across NVDA, AAPL, and MSFT.`
20. **Monday 7:00 AM Macro Morning Note:** `Combine live get_us_treasury_yield_curve, get_polymarket_macro_odds, and SPY/QQQ/^VIX quotes into a crisp 15-line institutional morning note.`

---

## Desk 3: Fat-Tail Risk, Monte Carlo & Overfit Auditing (Prompts 21–30)
21. **30-Day Fat-Tail Probability Cone:** `Call run_monte_carlo_cone on NVDA and BTCUSDT (1,000 Student-t paths, 30 days). Compare P05 downside tail, median target, and calibrated degrees of freedom.`
22. **Cornish-Fisher vs Gaussian VaR Check:** `Run compute_risk_metrics on TSLA and BTCUSDT. Explain the gap between standard historical VaR, 95% Cornish-Fisher VaR, and Expected Shortfall (CVaR).`
23. **Multiple-Testing Backtest Lie Detector:** `Run check_strategy_deflated_sharpe on my daily return series assuming I tested 50 parameter combinations. Give a blunt verdict on whether the edge is real or overfit.`
24. **Hurst Regime Classifier:** `Compute Hurst exponents across NVDA, SPY, GLD, TLT, and BTCUSDT. Separate momentum-friendly regimes (H > 0.56) from mean-reverting regimes (H < 0.44).`
25. **Quarter-Kelly Risk Budget:** `Using compute_risk_metrics, construct a volatility-adjusted position sizing table capped at Quarter-Kelly (<=10% per name) for a $100,000 paper portfolio.`
26. **Drawdown & Time-Underwater Audit:** `Compare Max Drawdown % and Max Days Underwater across NVDA, AAPL, SPY, and ETHUSDT. Design an explicit stop-and-de-risk rule.`
27. **Tail-Risk Hedging Ratio:** `Using TLT, GLD, and ^VIX volatility from astraterm, outline three institutional approaches to hedging a high-beta semiconductor book.`
28. **Correlation Stress Test:** `Explain why historical equity-bond correlations break down during inflation shocks and how to monitor it with live 10Y Treasury yields.`
29. **Sharpe vs Sortino Divergence:** `Compare Sharpe and Sortino across all instruments in astraterm screener. Highlight assets with positively skewed upside bursts vs downside gap risk.`
30. **Pre-Trade Risk Gate Checklist:** `Generate a deterministic 8-rule Python risk gate that blocks any trade exceeding 95% CF-VaR limits or failing Deflated Sharpe thresholds.`

---

## Desk 4: Chart Vision, Microstructure & TradingView Pine Script v6 (Prompts 31–40)
31. **Compile Custom Pine Script v6:** `Call compile_tradingview_pinescript_v6 for NVDA and explain every line of the generated Monte Carlo cone levels and HUD table.`
32. **Crypto L2 Microstructure Scan:** `Call get_crypto_orderbook for BTCUSDT, ETHUSDT, and SOLUSDT. Compare top-of-book spreads (bps), microprice skew, $100k buy/sell sweep slippage, and largest liquidity walls.`
33. **Native Chart Vision Audit (`GPT-6.3 Astra`):** `Inspect my attached TradingView chart screenshot/clip alongside get_historical_candles. Identify key liquidity sweeps, structural support/resistance, and invalidation levels.`
34. **Volatility Squeeze Scanner:** `Scan all screener symbols for tight Bollinger Band widths (<8%) and report potential expansion breakout candidates.`
35. **Multi-Timeframe VWAP Strategy Spec:** `Extend the generated Pine Script v6 indicator with a volume-confirmed VWAP reclaim alert and strict ATR trailing stop.`
36. **Orderbook Imbalance Signal Check:** `Analyze BTCUSDT bid/ask 15-level depth imbalance and explain when large resting walls signal genuine institutional absorption vs spoofing.`
37. **Support & Resistance Calibration:** `Overlay astraterm's 60D structural support/resistance zones with 30D Monte Carlo P05/P95 tails to map asymmetric risk/reward entries.`
38. **Free TradingView 2-Indicator Pack:** `Combine EMA/VWAP regime, RSI divergence, and Monte Carlo cones into a single clean //@version=6 script that fits TradingView's free-tier limit.`
39. **Crypto vs Equity Microstructure Contrast:** `Compare 24/7 continuous Binance Vision orderbook liquidity against US equity opening/closing auction gaps.`
40. **Visual Chart Quality Gate:** `Before placing any paper trade, require alignment across 3 checks: trend bias, Hurst regime, and DCF or microprice edge.`

---

## Desk 5: Native Audio Forensics, Polymarket & 24h Persistent Mode `∞` (Prompts 41–50)
41. **FOMC / Earnings Call Audio Cadence Check:** `Call analyze_call_audio_cadence on my earnings call .wav file. Report every hesitation pause >=450ms and the Prepared Remarks vs Q&A spectral shift.`
42. **Native Astra 6.3 Audio + Candle Correlation:** `Use build_astra_native_audio_payload on this CEO Q&A audio clip and correlate vocal hesitation timestamps against 1-minute intraday volume spikes.`
43. **Polymarket Live Macro Odds Dashboard:** `Call get_polymarket_macro_odds(limit=15). Summarize top institutional event probabilities and flag any multi-outcome sum(p) arbitrage alerts.`
44. **Polymarket vs Wall Street 2027 Divergence:** `Compare live Polymarket macro odds against the 18-bank Wall Street 2027 consensus to find where prediction markets disagree with sell-side research.`
45. **24h Persistent Mode (`∞`) Watchtower Blueprint:** `Configure WatchtowerBudgetGuard(max_hours=24, max_budget_usd=5.0) to monitor NVDA, SPY, US 10Y yields, and BTCUSDT every 15 minutes with cached prompt alignment ($0.40/1M).`
46. **Token Cache Optimization Audit:** `Audit my agent system prompt so the static prefix stays invariant across 96 daily watchtower cycles and stays under $2.50/day on GPT-6.3 Astra.`
47. **Event-Driven Earnings Prep Dossier:** `48 hours before NVDA earnings, pull SEC XBRL history, Reverse-DCF implied growth, 30D Student-t cone, and 5 key Q&A questions to watch on the call.`
48. **Polymarket Kelly Sizing Calculator:** `Given a model fair probability of 64% vs a Polymarket Yes price of $0.52, compute exact Quarter-Kelly stake and break-even edge after 50 bps fees.`
49. **End-of-Week Institutional Desk Review:** `Summarize weekly moves across astraterm screener, 2s10s curve shifts, and top SEC 8-K filings into a Friday afternoon briefing.`
50. **Full Autonomous Research Desk Launch (`Codex`):** `Read AGENTS.md and all 6 agents in .codex/agents/. Act as Chief Investment Officer coordinating the DCF Analyst, Macro Strategist, and Quant Risk Auditor on MSFT.`
