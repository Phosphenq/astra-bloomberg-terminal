"""Formula-driven institutional Excel (.xlsx) DCF & Risk workbook exporter using openpyxl."""
from __future__ import annotations

import pathlib
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from astraterm.quant.dcf import growth_taper

NAVY_FILL = PatternFill("solid", fgColor="0F172A")
SLATE_FILL = PatternFill("solid", fgColor="1E293B")
AMBER_FILL = PatternFill("solid", fgColor="FEF3C7")
GREEN_FILL = PatternFill("solid", fgColor="DCFCE7")
RED_FILL = PatternFill("solid", fgColor="FEE2E2")
LIGHT_ROW = PatternFill("solid", fgColor="F8FAFC")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
INPUT_FONT = Font(name="Calibri", size=10, bold=True, color="1D4ED8")
BODY_FONT = Font(name="Calibri", size=10, color="0F172A")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _autosize(ws: Any) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            if val.startswith("="):
                val = "123456.78"
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = min(42, max(12, max_len + 4))


def export_dcf_workbook(
    symbol: str,
    financials: dict[str, Any],
    dcf_result: dict[str, Any],
    risk_metrics: dict[str, Any],
    output_path: str | pathlib.Path | BytesIO,
) -> pathlib.Path | BytesIO:
    """Export a live formula-driven 4-sheet Excel (.xlsx) valuation & risk workbook."""
    if dcf_result["inputs"].get("years", 5) != 5:
        raise ValueError("Excel export requires a five-year projection.")
    out = output_path if isinstance(output_path, BytesIO) else pathlib.Path(output_path)
    if isinstance(out, pathlib.Path):
        out.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    # ── Sheet 1: Executive_Summary ──────────────────────────────────────────
    ws_sum = wb.active
    ws_sum.title = "Executive_Summary"
    ws_sum["A1"] = f"ASTRA BLOOMBERG TERMINAL — {symbol.upper()} INSTITUTIONAL VALUATION"
    ws_sum["A1"].font = TITLE_FONT
    ws_sum["A2"] = f"{financials.get('company_name', symbol)} | SEC EDGAR ({dcf_result['source_mode']}) | Base case recalculates. Other scenarios and sensitivity are snapshots."
    ws_sum["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")

    summary_rows = [
        ("Current Market Price ($)", dcf_result["current_price"], "$#,##0.00"),
        ("Base DCF Implied Price ($)", "=DCF_Model!B21", "$#,##0.00"),
        ("Implied Upside / (Downside)", "=(B5/B4)-1", "0.0%"),
        ("Bear Scenario Price ($)", dcf_result["scenarios"]["bear"]["implied_share_price"], "$#,##0.00"),
        ("Bull Scenario Price ($)", dcf_result["scenarios"]["bull"]["implied_share_price"], "$#,##0.00"),
        ("Probability-Weighted Fair Value ($)", "=ROUND(0.25*B7+0.50*ROUND(B5,2)+0.25*B8,2)", "$#,##0.00"),
        ("Reverse-DCF Implied 5Y FCF CAGR", dcf_result["reverse_dcf_implied_cagr_pct"] / 100.0, "0.0%"),
        ("Annualized Sharpe Ratio", risk_metrics.get("sharpe_ratio", 0.0), "0.00"),
        ("Deflated Sharpe Probability (n=20)", risk_metrics.get("deflated_sharpe_prob", 0.0), "0.0%"),
        ("95% 1-Day Cornish-Fisher VaR", risk_metrics.get("cornish_fisher_var_95_pct", 0.0) / 100.0, "0.00%"),
        ("Max Historical Drawdown", risk_metrics.get("max_drawdown_pct", 0.0) / 100.0, "0.0%"),
    ]
    ws_sum["A3"] = "Metric"
    ws_sum["B3"] = "Value"
    for cell in (ws_sum["A3"], ws_sum["B3"]):
        cell.fill = NAVY_FILL
        cell.font = HEADER_FONT

    for idx, (label, val, num_fmt) in enumerate(summary_rows, start=4):
        ws_sum.cell(row=idx, column=1, value=label).font = BOLD_FONT
        c = ws_sum.cell(row=idx, column=2, value=val)
        c.number_format = num_fmt
        c.font = BODY_FONT
        ws_sum.cell(row=idx, column=1).border = THIN_BORDER
        c.border = THIN_BORDER

    # ── Sheet 2: DCF_Model (100% live Excel formulas) ───────────────────────
    ws_dcf = wb.create_sheet("DCF_Model")
    inp = dcf_result["inputs"]
    ws_dcf["A1"] = f"{symbol.upper()} 2-STAGE DISCOUNTED CASH FLOW MODEL ($ Billions)"
    ws_dcf["A1"].font = TITLE_FONT

    assumptions = [
        ("Latest Annual Free Cash Flow ($B)", inp["latest_fcf_b"], "$#,##0.000"),
        ("Stage-1 Explicit FCF Growth Rate", inp["base_growth_pct"] / 100.0, "0.00%"),
        ("WACC (Discount Rate)", inp["wacc_pct"] / 100.0, "0.00%"),
        ("Perpetual Terminal Growth Rate", inp["terminal_growth_pct"] / 100.0, "0.00%"),
        ("Cash & Equivalents ($B)", inp["cash_b"], "$#,##0.000"),
        ("Total Debt ($B)", inp["debt_b"], "$#,##0.000"),
        ("Diluted Shares Outstanding (B)", inp["diluted_shares_b"], "0.000"),
    ]
    ws_dcf["A3"] = "Model Input (Blue = Editable)"
    ws_dcf["B3"] = "Assumption"
    ws_dcf["A3"].fill = NAVY_FILL
    ws_dcf["A3"].font = HEADER_FONT
    ws_dcf["B3"].fill = NAVY_FILL
    ws_dcf["B3"].font = HEADER_FONT

    for row_i, (label, val, fmt) in enumerate(assumptions, start=4):
        ws_dcf.cell(row=row_i, column=1, value=label).font = BODY_FONT
        c = ws_dcf.cell(row=row_i, column=2, value=val)
        c.font = INPUT_FONT
        c.number_format = fmt
        c.fill = AMBER_FILL

    # Explicit 5-year projection block (Rows 12-15)
    headers = ["Projection Line ($B)", "Year 1", "Year 2", "Year 3", "Year 4", "Year 5"]
    for ci, h in enumerate(headers, start=1):
        c = ws_dcf.cell(row=12, column=ci, value=h)
        c.fill = SLATE_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="right" if ci > 1 else "left")

    ws_dcf["A13"] = "Projected Free Cash Flow"
    ws_dcf["A14"] = "Discount Factor"
    ws_dcf["A15"] = "Present Value of FCF"
    for r in (13, 14, 15):
        ws_dcf.cell(row=r, column=1).font = BOLD_FONT

    for yr in range(1, 6):
        col = yr + 1
        col_l = get_column_letter(col)
        prev_l = get_column_letter(col - 1)
        if yr == 1:
            ws_dcf.cell(row=13, column=col, value="=$B$4*(1+$B$5)")
        else:
            ws_dcf.cell(row=13, column=col, value=f"={prev_l}13*(1+$B$7+($B$5-$B$7)*{growth_taper(yr)})")
        ws_dcf.cell(row=14, column=col, value=f"=1/((1+$B$6)^{yr})")
        ws_dcf.cell(row=15, column=col, value=f"={col_l}13*{col_l}14")
        ws_dcf.cell(row=13, column=col).number_format = "$#,##0.000"
        ws_dcf.cell(row=14, column=col).number_format = "0.0000"
        ws_dcf.cell(row=15, column=col).number_format = "$#,##0.000"

    # Valuation Bridge (Rows 17-21)
    bridge = [
        (17, "Sum of PV Explicit FCFs ($B)", "=SUM(B15:F15)", "$#,##0.000"),
        (18, "PV of Terminal Value ($B)", "=IF($B$6<=$B$7+0.0025,NA(),(F13*(1+$B$7)/($B$6-$B$7))*F14)", "$#,##0.000"),
        (19, "Implied Enterprise Value ($B)", "=B17+B18", "$#,##0.000"),
        (20, "Implied Equity Value ($B)", "=MAX(0.01*$B$10,B19+$B$8-$B$9)", "$#,##0.000"),
        (21, "Implied Fair Value Per Share ($)", "=B20/$B$10", "$#,##0.00"),
    ]
    for r, label, formula, fmt in bridge:
        ws_dcf.cell(row=r, column=1, value=label).font = BOLD_FONT
        c = ws_dcf.cell(row=r, column=2, value=formula)
        c.font = BOLD_FONT
        c.number_format = fmt
        if r == 21:
            c.fill = GREEN_FILL

    # ── Sheet 3: Sensitivity_5x5 ────────────────────────────────────────────
    ws_sens = wb.create_sheet("Sensitivity_5x5")
    sens = dcf_result["sensitivity"]
    ws_sens["A1"] = f"{symbol.upper()} 5x5 WACC vs TERMINAL GROWTH SENSITIVITY ($ / Share)"
    ws_sens["A1"].font = TITLE_FONT

    ws_sens["A3"] = "WACC \\ Term. Growth"
    ws_sens["A3"].fill = NAVY_FILL
    ws_sens["A3"].font = HEADER_FONT
    for j, tg in enumerate(sens["terminal_growth_axis_pct"], start=2):
        c = ws_sens.cell(row=3, column=j, value=tg / 100.0)
        c.fill = SLATE_FILL
        c.font = HEADER_FONT
        c.number_format = "0.00%"

    spot = dcf_result["current_price"]
    for i, wacc_val in enumerate(sens["wacc_axis_pct"], start=4):
        wc = ws_sens.cell(row=i, column=1, value=wacc_val / 100.0)
        wc.fill = SLATE_FILL
        wc.font = HEADER_FONT
        wc.number_format = "0.00%"
        for j, price_val in enumerate(sens["matrix_prices"][i - 4], start=2):
            pc = ws_sens.cell(row=i, column=j, value=price_val)
            pc.number_format = "$#,##0.00"
            pc.border = THIN_BORDER
            pc.fill = GREEN_FILL if price_val >= spot else RED_FILL

    # ── Sheet 4: SEC_XBRL_History ───────────────────────────────────────────
    ws_sec = wb.create_sheet("SEC_XBRL_History")
    ws_sec["A1"] = f"{symbol.upper()} AUDITED SEC EDGAR XBRL ANNUAL HISTORY ($ Billions)"
    ws_sec["A1"].font = TITLE_FONT
    sec_headers = ["Fiscal Year", "Period End", "Revenue ($B)", "Operating Income ($B)", "Net Income ($B)", "Operating Cash Flow ($B)"]
    for ci, h in enumerate(sec_headers, start=1):
        c = ws_sec.cell(row=3, column=ci, value=h)
        c.fill = NAVY_FILL
        c.font = HEADER_FONT

    rev_map = {r["fy"]: r for r in financials.get("annual_revenue", [])}
    op_map = {r["fy"]: r["val"] for r in financials.get("annual_operating_income", [])}
    ni_map = {r["fy"]: r["val"] for r in financials.get("annual_net_income", [])}
    ocf_map = {r["fy"]: r["val"] for r in financials.get("annual_operating_cash_flow", [])}

    for idx, fy in enumerate(sorted(rev_map.keys()), start=4):
        ws_sec.cell(row=idx, column=1, value=fy)
        ws_sec.cell(row=idx, column=2, value=rev_map[fy]["end"])
        for ci, val in enumerate(
            [rev_map[fy]["val"], op_map.get(fy, 0.0), ni_map.get(fy, 0.0), ocf_map.get(fy, 0.0)],
            start=3,
        ):
            c = ws_sec.cell(row=idx, column=ci, value=round(val / 1e9, 3))
            c.number_format = "$#,##0.000"
            if idx % 2 == 0:
                c.fill = LIGHT_ROW

    for ws in (ws_sum, ws_dcf, ws_sens, ws_sec):
        _autosize(ws)

    wb.save(out)
    return out
