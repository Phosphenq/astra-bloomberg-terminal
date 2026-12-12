---
name: dcf-valuation
description: Run institutional SEC EDGAR XBRL 2-stage DCF, Reverse-DCF, 5x5 sensitivity, and live formula Excel (.xlsx) export for any US public stock.
---
# Skill: Institutional DCF & SEC XBRL Valuation

1. Run `astraterm dcf <TICKER> --xlsx <TICKER>_dcf.xlsx` (or MCP tool `run_dcf_valuation` + `export_dcf_excel`).
2. Highlight three numbers first: **Base DCF Fair Value vs Spot**, **Reverse-DCF Implied 5Y FCF CAGR**, and **Forensic Quality Score (/100)**.
3. Verify the exported `.xlsx` contains live formulas across `Executive_Summary`, `DCF_Model`, `Sensitivity_5x5`, and `SEC_XBRL_History`.
