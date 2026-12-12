# TradingView Pine Script v6 Cookbook

[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Customize_My_Pine_v6_Indicator-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20docs%2Fpinescript-v6-cookbook.md.%20Help%20me%20customize%20the%20generated%20Pine%20Script%20v6%20indicator%20with%20custom%20alerts.)

The generated Pine v6 overlay combines live chart calculations and fixed levels from the terminal.

1. Three exponential moving averages (8, 21 and 55 bars by default) form a ribbon shaded by trend and session VWAP.
2. The fast and middle EMA crossings are filtered by RSI.
3. Monte Carlo levels show the 5th, 50th and 95th percentiles of the simulated terminal price.
4. The overlay marks supply and demand zones and, when volume is available, the volume profile point of control.
5. The table shows the regime, Sharpe ratio, Hurst exponent, VaR and calibrated levels.

Use the same ticker in TradingView. Regenerate the script to refresh the terminal’s fixed levels and risk metrics. The local validator runs static checks. Use the Pine Editor to confirm compilation.

## Generate and run the overlay
```bash
astraterm pine NVDA --out nvda_astra.pine
# Or open F8 PINE v6 inside the Web Terminal and click "COPY PINE v6"
```
Then open TradingView → **Pine Editor** → paste → **Add to chart**.
