# Fat-Tail Risk, Student-t Monte Carlo & Deflated Sharpe Auditing

[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Audit_My_Risk_&_Backtest-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20docs%2Ffat-tail-risk-and-monte-carlo.md.%20Explain%20why%20Gaussian%20VaR%20understates%20crashes%20and%20how%20Deflated%20Sharpe%20catches%20overfit%20backtests.)

Standard retail tools assume normal (Gaussian) returns. Real equities and crypto exhibit **negative skewness** and **fat tails (excess kurtosis)** — which is why 5-sigma crashes happen every few years instead of once per universe lifetime.

## What `astraterm.quant` Computes Instead
1. **Calibrated Student-t Monte Carlo (`simulate_price_cone`):** Estimates excess kurtosis from historical log returns, solves for Student-t degrees of freedom $\nu = 4 + 6/\kappa_{\text{excess}}$ (clamped to `[3.5, 30]`), normalizes variance, and runs `1,000` vectorized paths to build realistic `P05 / P25 / P50 / P75 / P95` cones.
2. **Cornish-Fisher VaR & Expected Shortfall (CVaR):** Adjusts standard VaR for sample skewness and kurtosis, and reports CVaR (average loss *beyond* the 95% threshold).
3. **Deflated Sharpe Ratio (`deflated_sharpe_ratio`):** Implements Bailey & López de Prado (2014). Testing 50 strategy variants and picking the best inflates Sharpe purely by luck — DSR computes the true probability that an observed Sharpe survives multiple-testing selection bias.
4. **Hurst Exponent & Quarter-Kelly Sizing:** Classifies whether an instrument is trending (`H > 0.56`), random walk (`~0.50`), or mean-reverting (`H < 0.44`), and caps position sizing at Quarter-Kelly (`max 10%`).
