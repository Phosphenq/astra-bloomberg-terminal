"""Institutional 2-stage Discounted Cash Flow (DCF), Reverse-DCF, and 5x5 sensitivity engine."""
from __future__ import annotations

from math import isfinite, prod
from typing import Any

from scipy.optimize import brentq


def calculate_wacc(
    risk_free_rate: float,
    beta: float = 1.2,
    equity_risk_premium: float = 0.045,
    cost_of_debt: float = 0.052,
    tax_rate: float = 0.21,
    debt_to_capital: float = 0.10,
) -> float:
    """Compute Weighted Average Cost of Capital (CAPM cost of equity + after-tax cost of debt)."""
    if not (0.0 <= debt_to_capital <= 0.95):
        raise ValueError("debt_to_capital must be in [0.0, 0.95]")
    if not (0.0 <= tax_rate <= 0.60):
        raise ValueError("tax_rate must be in [0.0, 0.60]")
    ke = risk_free_rate + beta * equity_risk_premium
    kd_after_tax = cost_of_debt * (1.0 - tax_rate)
    equity_weight = 1.0 - debt_to_capital
    wacc = equity_weight * ke + debt_to_capital * kd_after_tax
    return round(float(max(0.045, min(0.22, wacc))), 5)


def growth_taper(year: int) -> float:
    return max(0.0, 1.0 - 0.08 * max(0, year - 3))


def realized_cagr(growth: float, terminal_growth: float, years: int = 5) -> float:
    factor = prod(1 + terminal_growth + (growth - terminal_growth) * growth_taper(y)
                  for y in range(1, years + 1))
    return factor ** (1 / years) - 1


def _single_scenario_dcf(
    latest_fcf: float,
    growth_rate: float,
    wacc: float,
    terminal_growth: float,
    cash: float,
    debt: float,
    shares: float,
    years: int = 5,
    *,
    round_price: bool = True,
) -> dict[str, Any]:
    if not all(map(isfinite, (latest_fcf, growth_rate, wacc, terminal_growth, cash, debt, shares))):
        raise ValueError("DCF inputs must be finite.")
    if years < 1 or growth_rate <= -1 or terminal_growth <= -1:
        raise ValueError("Expected positive years and growth rates above -100%.")
    if wacc <= terminal_growth + 0.0025:
        raise ValueError(f"WACC ({wacc:.4f}) must exceed terminal_growth ({terminal_growth:.4f}) by more than 25 bps.")
    if shares <= 0:
        raise ValueError("diluted_shares must be positive.")

    projected_fcfs: list[float] = []
    pv_fcfs: list[float] = []
    fcf = float(latest_fcf)
    for yr in range(1, years + 1):
        # Smooth linear fade of explicit growth slightly toward terminal growth in years 4-5
        taper = growth_taper(yr)
        eff_g = terminal_growth + (growth_rate - terminal_growth) * taper
        fcf = fcf * (1.0 + eff_g)
        pv = fcf / ((1.0 + wacc) ** yr)
        projected_fcfs.append(round(fcf, 2))
        pv_fcfs.append(round(pv, 2))

    terminal_fcf = projected_fcfs[-1] * (1.0 + terminal_growth)
    terminal_value = terminal_fcf / (wacc - terminal_growth)
    pv_terminal_value = terminal_value / ((1.0 + wacc) ** years)

    enterprise_value = sum(pv_fcfs) + pv_terminal_value
    equity_value = enterprise_value + cash - debt
    implied_price = max(0.01, equity_value / shares)
    implied_exit_multiple = terminal_value / projected_fcfs[-1] if projected_fcfs[-1] > 0 else 0.0

    return {
        "fcf_cagr_pct": round(realized_cagr(growth_rate, terminal_growth, years) * 100, 2),
        "growth_rate_pct": round(growth_rate * 100.0, 2),
        "wacc_pct": round(wacc * 100.0, 10),
        "terminal_growth_pct": round(terminal_growth * 100.0, 10),
        "projected_fcfs_b": [round(x / 1e9, 3) for x in projected_fcfs],
        "pv_explicit_fcf_b": round(sum(pv_fcfs) / 1e9, 3),
        "pv_terminal_value_b": round(pv_terminal_value / 1e9, 3),
        "terminal_value_share_pct": round((pv_terminal_value / enterprise_value) * 100.0, 1) if enterprise_value > 0 else 0.0,
        "implied_exit_fcf_multiple": round(implied_exit_multiple, 2),
        "enterprise_value_b": round(enterprise_value / 1e9, 3),
        "equity_value_b": round(equity_value / 1e9, 3),
        "implied_share_price": round(implied_price, 2) if round_price else implied_price,
    }


def solve_reverse_dcf(
    current_price: float,
    latest_fcf: float,
    cash: float,
    debt: float,
    shares: float,
    wacc: float,
    terminal_growth: float = 0.03,
    years: int = 5,
) -> float:
    """Solve for the initial growth rate before taper priced into current_price using Brent's root finder."""
    if latest_fcf <= 0 or not isfinite(current_price) or current_price <= 0 or shares <= 0:
        raise ValueError("Reverse DCF requires positive FCF, market price and shares.")

    def residual(g: float) -> float:
        res = _single_scenario_dcf(
            latest_fcf=latest_fcf,
            growth_rate=g,
            wacc=wacc,
            terminal_growth=terminal_growth,
            cash=cash,
            debt=debt,
            shares=shares,
            years=years,
            round_price=False,
        )
        return res["implied_share_price"] - current_price

    low, high = -0.999999, 0.85
    while residual(high) < 0 and high < 100:
        high *= 2
    if residual(low) > 0 or residual(high) < 0:
        raise ValueError("No implied growth rate in the reverse DCF search interval.")
    return float(brentq(residual, low, high, xtol=1e-10, maxiter=100))


def build_sensitivity_matrix(
    latest_fcf: float,
    base_growth: float,
    cash: float,
    debt: float,
    shares: float,
    wacc_center: float,
    tg_center: float = 0.03,
    years: int = 5,
) -> dict[str, Any]:
    """Generate a 5x5 WACC vs Terminal Growth implied share price sensitivity table."""
    # Narrow the grid near the model boundary instead of repricing under a different WACC.
    room = (wacc_center - tg_center - 0.0025) / 5
    wacc_grid = [wacc_center + i * min(0.0075, room) for i in range(-2, 3)]
    tg_grid = [tg_center + i * min(0.005, room) for i in range(-2, 3)]
    rows: list[list[float]] = []
    for w in wacc_grid:
        row: list[float] = []
        for tg in tg_grid:
            val = _single_scenario_dcf(
                latest_fcf=latest_fcf,
                growth_rate=base_growth,
                wacc=w,
                terminal_growth=tg,
                cash=cash,
                debt=debt,
                shares=shares,
                years=years,
            )
            row.append(val["implied_share_price"])
        rows.append(row)
    return {
        "wacc_axis_pct": [round(w * 100.0, 8) for w in wacc_grid],
        "terminal_growth_axis_pct": [round(tg * 100.0, 8) for tg in tg_grid],
        "matrix_prices": rows,
    }


def _infer_base_growth(financials: dict[str, Any]) -> float:
    rev = financials.get("annual_revenue") or []
    if len(rev) >= 3 and rev[0]["val"] > 0:
        n = len(rev) - 1
        cagr = (rev[-1]["val"] / rev[0]["val"]) ** (1.0 / n) - 1.0
        # Institutional conservatism: cap sustainable 5y FCF CAGR between 4% and 28%
        return round(float(max(0.04, min(0.28, cagr * 0.65))), 4)
    return 0.12


def run_two_stage_dcf(
    financials: dict[str, Any],
    current_price: float,
    risk_free_rate: float = 0.045,
    beta: float = 1.2,
    wacc_override: float | None = None,
    base_growth_override: float | None = None,
    terminal_growth: float = 0.03,
    years: int = 5,
) -> dict[str, Any]:
    """Run institutional Bull / Base / Bear DCF valuation, Reverse-DCF, and 5x5 sensitivity."""
    latest_fcf = float(financials.get("latest_fcf") or 0.0)
    cash = float(financials.get("latest_cash") or 0.0)
    debt = float(financials.get("latest_debt") or 0.0)
    shares = float(financials.get("diluted_shares") or 0.0)

    if latest_fcf <= 0 or shares <= 0 or not isfinite(current_price) or current_price <= 0:
        raise ValueError("DCF requires positive reported FCF, shares and market price.")

    market_cap = current_price * shares
    total_cap = max(market_cap + debt, 1.0)
    debt_weight = min(0.60, max(0.0, debt / total_cap))
    wacc = wacc_override if wacc_override is not None else calculate_wacc(
        risk_free_rate=risk_free_rate,
        beta=beta,
        debt_to_capital=debt_weight,
    )
    base_g = base_growth_override if base_growth_override is not None else _infer_base_growth(financials)

    base = _single_scenario_dcf(latest_fcf, base_g, wacc, terminal_growth, cash, debt, shares, years)
    # Keep the bull spread positive and narrower than the base, even at low WACC.
    room = wacc - terminal_growth - 0.0025
    bull = _single_scenario_dcf(
        latest_fcf,
        base_g + 0.05,
        wacc - min(0.0075, room * 0.5),
        terminal_growth + min(0.005, room * 0.3),
        cash,
        debt,
        shares,
        years,
    )
    bear = _single_scenario_dcf(
        latest_fcf,
        max(-0.99, base_g - 0.06),
        wacc + 0.01,
        terminal_growth - 0.005,
        cash,
        debt,
        shares,
        years,
    )

    prob_weighted = round(0.25 * bear["implied_share_price"] + 0.50 * base["implied_share_price"] + 0.25 * bull["implied_share_price"], 2)
    upside_base_pct = round(((base["implied_share_price"] / current_price) - 1.0) * 100.0, 2) if current_price > 0 else 0.0
    upside_pw_pct = round(((prob_weighted / current_price) - 1.0) * 100.0, 2) if current_price > 0 else 0.0
    implied_growth = solve_reverse_dcf(current_price, latest_fcf, cash, debt, shares, wacc, terminal_growth, years)
    sensitivity = build_sensitivity_matrix(latest_fcf, base_g, cash, debt, shares, wacc, terminal_growth, years)

    if upside_base_pct >= 15.0:
        verdict = "UNDERVALUED (MARGIN OF SAFETY)"
    elif upside_base_pct >= -10.0:
        verdict = "FAIRLY VALUED"
    else:
        verdict = "RICHLY VALUED (HIGH GROWTH PRICED IN)"

    return {
        "symbol": financials.get("symbol"),
        "company_name": financials.get("company_name"),
        "current_price": round(current_price, 2),
        "market_cap_b": round(market_cap / 1e9, 2),
        "enterprise_value_market_b": round((market_cap + debt - cash) / 1e9, 2),
        "source_mode": financials.get("source_mode", "user_supplied"),
        "inputs": {
            "years": years,
            "latest_fcf_b": latest_fcf / 1e9,
            "cash_b": cash / 1e9,
            "debt_b": debt / 1e9,
            "diluted_shares_b": shares / 1e9,
            "risk_free_rate_pct": round(risk_free_rate * 100.0, 2),
            "beta": round(beta, 2),
            "wacc_pct": round(wacc * 100.0, 10),
            "base_growth_pct": round(base_g * 100.0, 10),
            "terminal_growth_pct": round(terminal_growth * 100.0, 10),
        },
        "scenarios": {
            "bear": bear,
            "base": base,
            "bull": bull,
        },
        "probability_weighted_price": prob_weighted,
        "upside_base_pct": upside_base_pct,
        "upside_prob_weighted_pct": upside_pw_pct,
        "reverse_dcf_implied_cagr_pct": round(realized_cagr(implied_growth, terminal_growth, years) * 100, 2),
        "valuation_verdict": verdict,
        "sensitivity": sensitivity,
    }
