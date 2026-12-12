# US Treasury Yield Curve & Macro Regime Playbook

[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Analyze_Current_Yield_Curve-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20docs%2Fyield-curve-and-macro-regimes.md.%20Explain%20how%202s10s%20and%203m10y%20yield%20spreads%20impact%20equity%20DCF%20multiples.)

Every asset class on earth is priced off the US Treasury curve. `astraterm.data.treasury` pulls the official US Department of the Treasury daily yield curve (`1M, 2M, 3M, 6M, 1Y, 2Y, 3Y, 5Y, 7Y, 10Y, 20Y, 30Y`) with zero API keys.

## Key Spreads & Regimes
- **`2s10s` (`10Y - 2Y` in bps):** Primary Wall Street cycle barometer.
  - `< -10 bps`: **INVERTED** (tight monetary policy; historically precedes growth slowdowns by 6–18 months).
  - `-10 to +25 bps`: **FLAT** (late-cycle transition or re-steepening inflection).
  - `+25 to +100 bps`: **NORMAL** (healthy term premium).
  - `> +100 bps`: **STEEP** (early-cycle reflation or fiscal term-premium expansion).
- **`3m10y` (`10Y - 3M`) & Estrella-Mishkin Probit:**
  $$P(\text{Recession}_{12m}) = \Phi(-0.6045 - 0.7374 \cdot (y_{10\text{Y}} - y_{3\text{M}}))$$
  Implemented directly in `astraterm.data.treasury._estrella_mishkin_recession_prob`.

```bash
astraterm yield-curve
astraterm polymarket --limit 10
```
