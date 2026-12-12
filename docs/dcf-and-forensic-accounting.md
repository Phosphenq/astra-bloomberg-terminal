# Institutional DCF Valuation, Reverse-DCF & Forensic Accounting

[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Teach_Me_DCF_&_Reverse_DCF-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20docs%2Fdcf-and-forensic-accounting.md.%20Teach%20me%20how%20to%20read%20a%20Reverse-DCF%20and%20forensic%20cash-conversion%20score%20on%20NVDA.)

## 1. Two-Stage Discounted Cash Flow (DCF)
The web, CLI and MCP tools request SEC and Treasury data with a bundled fallback. The SDK also accepts user inputs. Beta, risk premium, taxes and borrowing costs are assumptions. The model uses reported operating cash flow less capex as a simplified proxy for firm cash flow, cash and equivalents excluding short-term investments, reported long-term debt, and annual weighted-average diluted shares. These choices do not capture every financing or non-operating adjustment.

1. **CAPM WACC:**
   $$\text{WACC} = w_E (R_f + \beta \cdot \text{ERP}) + w_D \cdot K_d (1 - T)$$
   where $R_f$ is the live 10-Year US Treasury yield (`astraterm.data.treasury`), $\text{ERP} = 4.5\%$, and $T = 21\%$.
2. **Explicit 5-Year FCF Stage:** Free Cash Flow (`Operating Cash Flow - CapEx`) compounds across Years 1–5 with gentle growth taper in Years 4–5 toward steady state.
3. **Gordon Growth Terminal Value:**
   $$\text{TV} = \frac{\text{FCF}_5 (1 + g_\infty)}{\text{WACC} - g_\infty}$$
   cross-checked against the implied Exit FCF Multiple so unrealistic terminal values are immediately exposed.
4. **Enterprise-to-Equity Bridge:**
   $$\text{Implied Share Price} = \frac{\text{EV} + \text{Cash} - \text{Total Debt}}{\text{Diluted Shares}}$$

## 2. Why Institutional Desks Prefer Reverse-DCF
Point-estimate DCFs are hypersensitive to growth guesses. **Reverse-DCF** uses Brent’s method. The SDK function `solve_reverse_dcf` returns the initial growth input. The report converts this input to a compound rate after the year-four and year-five taper.
> *"Given today's live share price, live 10Y Treasury WACC, and audited FCF, what exact 5-year FCF CAGR is the market already pricing in?"*

If the market prices in `28%` 5-year FCF CAGR for a mature business growing `9%`, you immediately spot valuation risk without arguing over subjective target prices.

## 3. Forensic Accounting Quality Score (`/100`)
`compute_forensic_quality_flags` automatically audits every SEC XBRL profile on three institutional pillars:
- **Cash Conversion (`FCF / Net Income`):** `>= 0.85x` = PASS; `< 0.55x` = ALERT (check aggressive accruals, receivables spikes, or heavy capex cycles).
- **Operating Leverage (`YoY Operating Margin Δ in bps`):** Detects pricing power expansion vs hidden margin erosion.
- **Balance Sheet Fortress (`Net Cash` & `Debt / FCF`):** Flags refinancing vulnerability in a `4.8%+` Treasury yield regime.

## 4. Formula-Driven Excel (`.xlsx`) Export
```bash
astraterm dcf NVDA --xlsx NVDA_DCF.xlsx
```
Exports 4 formatted tabs (`Executive_Summary`, `DCF_Model`, `Sensitivity_5x5`, `SEC_XBRL_History`) with base-case Excel formulas linked to blue input cells. Bear, bull, reverse DCF, risk and sensitivity values are snapshots. The weighted value combines the editable base case with the two original side cases. Re-export to update the full set.
