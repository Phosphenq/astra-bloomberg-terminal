"""Unit & integration tests for 2-stage DCF, Reverse-DCF, sensitivity monotonicity, and formula Excel export."""
from __future__ import annotations

import pathlib

import openpyxl
import pytest

from astraterm.data.equities import get_equity_candles, get_equity_quote
from astraterm.data.sec_edgar import get_company_financials
from astraterm.quant.dcf import (
    build_sensitivity_matrix,
    calculate_wacc,
    run_two_stage_dcf,
    solve_reverse_dcf,
)
from astraterm.quant.excel_export import export_dcf_workbook
from astraterm.quant.risk import compute_full_risk_report

SEC_TICKERS = ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"]


@pytest.mark.parametrize("rf,beta,debt_w", [
    (0.040, 1.0, 0.0),
    (0.045, 1.2, 0.10),
    (0.048, 1.65, 0.05),
    (0.050, 0.8, 0.30),
    (0.035, 1.5, 0.20),
])
def test_calculate_wacc_bounds_and_capm(rf: float, beta: float, debt_w: float) -> None:
    w = calculate_wacc(risk_free_rate=rf, beta=beta, debt_to_capital=debt_w)
    assert 0.045 <= w <= 0.22


def test_calculate_wacc_increases_with_beta_and_rf() -> None:
    w_low_beta = calculate_wacc(0.045, beta=0.8)
    w_high_beta = calculate_wacc(0.045, beta=1.7)
    assert w_high_beta > w_low_beta
    assert calculate_wacc(0.055, beta=1.2) > calculate_wacc(0.035, beta=1.2)


def test_calculate_wacc_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        calculate_wacc(0.045, debt_to_capital=0.99)
    with pytest.raises(ValueError):
        calculate_wacc(0.045, tax_rate=0.75)


@pytest.mark.parametrize("symbol", SEC_TICKERS)
def test_two_stage_dcf_all_sec_tickers(symbol: str) -> None:
    fin = get_company_financials(symbol, offline=True)
    q = get_equity_quote(symbol, offline=True)
    res = run_two_stage_dcf(fin, current_price=q["price"], risk_free_rate=0.0488, beta=q["beta"])
    assert res["symbol"] == symbol
    assert res["scenarios"]["bear"]["implied_share_price"] < res["scenarios"]["base"]["implied_share_price"]
    assert res["scenarios"]["base"]["implied_share_price"] < res["scenarios"]["bull"]["implied_share_price"]
    assert res["probability_weighted_price"] > 0
    assert len(res["sensitivity"]["matrix_prices"]) == 5
    assert all(len(row) == 5 for row in res["sensitivity"]["matrix_prices"])


@pytest.mark.parametrize("symbol", ["NVDA", "AAPL", "MSFT", "META"])
def test_reverse_dcf_round_trip_recovers_spot_price(symbol: str) -> None:
    fin = get_company_financials(symbol, offline=True)
    q = get_equity_quote(symbol, offline=True)
    wacc = 0.105
    tg = 0.03
    implied_g = solve_reverse_dcf(
        current_price=q["price"],
        latest_fcf=fin["latest_fcf"],
        cash=fin["latest_cash"],
        debt=fin["latest_debt"],
        shares=fin["diluted_shares"],
        wacc=wacc,
        terminal_growth=tg,
    )
    recheck = run_two_stage_dcf(
        fin,
        current_price=q["price"],
        wacc_override=wacc,
        base_growth_override=implied_g,
        terminal_growth=tg,
    )
    assert abs(recheck["scenarios"]["base"]["implied_share_price"] - q["price"]) < 0.08


def test_sensitivity_matrix_monotonicity() -> None:
    sens = build_sensitivity_matrix(
        latest_fcf=50e9,
        base_growth=0.14,
        cash=30e9,
        debt=10e9,
        shares=10e9,
        wacc_center=0.10,
        tg_center=0.03,
    )
    m = sens["matrix_prices"]
    # Higher terminal growth across columns -> strictly higher price
    for row in m:
        for j in range(len(row) - 1):
            assert row[j + 1] > row[j]
    # Higher WACC down rows -> strictly lower price
    for j in range(5):
        for i in range(4):
            assert m[i + 1][j] < m[i][j]


def test_dcf_rejects_wacc_below_terminal_growth() -> None:
    fin = get_company_financials("NVDA", offline=True)
    with pytest.raises(ValueError):
        run_two_stage_dcf(fin, current_price=125.0, wacc_override=0.03, terminal_growth=0.03)


@pytest.mark.parametrize("symbol", ["NVDA", "AAPL", "MSFT"])
def test_excel_dcf_workbook_live_formulas(symbol: str, tmp_path: pathlib.Path) -> None:
    edata = get_equity_candles(symbol, offline=True)
    q = get_equity_quote(symbol, offline=True)
    fin = get_company_financials(symbol, offline=True)
    risk = compute_full_risk_report([c["close"] for c in edata["candles"]])
    dcf = run_two_stage_dcf(fin, current_price=q["price"], risk_free_rate=0.0488, beta=q["beta"])

    out_file = tmp_path / f"{symbol}_model.xlsx"
    saved = export_dcf_workbook(symbol, fin, dcf, risk, out_file)
    assert saved.exists() and saved.stat().st_size > 5000

    wb = openpyxl.load_workbook(saved, data_only=False)
    assert wb.sheetnames == ["Executive_Summary", "DCF_Model", "Sensitivity_5x5", "SEC_XBRL_History"]
    ws_sum = wb["Executive_Summary"]
    assert str(ws_sum["B5"].value).startswith("=DCF_Model!")
    assert str(ws_sum["B6"].value).startswith("=")

    ws_dcf = wb["DCF_Model"]
    assert str(ws_dcf["B13"].value).startswith("=")
    assert str(ws_dcf["B17"].value).startswith("=SUM(")
    assert str(ws_dcf["B18"].value).startswith("=")
    assert str(ws_dcf["B21"].value) == "=B20/$B$10"


@pytest.mark.parametrize("symbol", SEC_TICKERS)
def test_dcf_center_and_excel_projection_match_python(symbol, tmp_path):
    fin = get_company_financials(symbol, offline=True)
    q = get_equity_quote(symbol, offline=True)
    d = run_two_stage_dcf(fin, q["price"], risk_free_rate=0.0488, beta=q["beta"])
    base = d["scenarios"]["base"]
    assert d["sensitivity"]["matrix_prices"][2][2] == base["implied_share_price"]
    path = export_dcf_workbook(symbol, fin, d, {}, tmp_path / "model.xlsx")
    ws = openpyxl.load_workbook(path)["DCF_Model"]
    assert ws["B10"].value == pytest.approx(fin["diluted_shares"] / 1e9)
    assert ws["B6"].value == pytest.approx(calculate_wacc(
        0.0488, q["beta"], debt_to_capital=fin["latest_debt"] /
        (fin["latest_debt"] + q["price"] * fin["diluted_shares"])
    ))
    assert "0.92" in ws["E13"].value and "0.84" in ws["F13"].value
    assert "$B$7" in ws["F13"].value


@pytest.mark.parametrize("key,value", [("latest_fcf", -1), ("diluted_shares", 0), ("latest_fcf", float("nan"))])
def test_invalid_fundamentals_do_not_generate_valuations(key, value):
    fin = get_company_financials("NVDA", offline=True)
    with pytest.raises(ValueError):
        run_two_stage_dcf({**fin, key: value}, 100)


def test_reverse_dcf_solves_beyond_old_ceiling_and_reports_tapered_cagr():
    fin = get_company_financials("AMZN", offline=True)
    price = get_equity_quote("AMZN", offline=True)["price"]
    growth = solve_reverse_dcf(price, fin["latest_fcf"], fin["latest_cash"], fin["latest_debt"],
                               fin["diluted_shares"], 0.11)
    assert growth > 0.85
    d = run_two_stage_dcf(fin, price, wacc_override=0.11, base_growth_override=growth)
    assert d["scenarios"]["base"]["implied_share_price"] == pytest.approx(price, abs=0.01)
    assert d["reverse_dcf_implied_cagr_pct"] == d["scenarios"]["base"]["fcf_cagr_pct"]
    assert d["reverse_dcf_implied_cagr_pct"] < growth * 100


def test_optimistic_case_stays_above_base_near_spread_limit():
    d = run_two_stage_dcf(get_company_financials("NVDA", offline=True), 150,
                          wacc_override=0.04, terminal_growth=0.035)
    assert d["scenarios"]["bull"]["implied_share_price"] > d["scenarios"]["base"]["implied_share_price"]
