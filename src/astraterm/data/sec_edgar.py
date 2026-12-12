"""Zero-key official SEC EDGAR XBRL fundamentals, filings, and forensic accounting flags."""
from __future__ import annotations

from datetime import date
from typing import Any

from astraterm.data._http import SEC_HEADERS, cached_get_json, load_snapshot

KNOWN_CIKS = {
    "NVDA": "0001045810",
    "AAPL": "0000320193",
    "MSFT": "0000789019",
    "GOOGL": "0001652044",
    "AMZN": "0001018724",
    "META": "0001326801",
    "TSLA": "0001318605",
    "JPM": "0000019617",
    "GS": "0000886982",
    "MS": "0000895421",
    "AMD": "0000002488",
    "AVGO": "0001730168",
}


def _extract_merged_annual(facts: dict[str, Any], tags: list[str], unit: str = "USD") -> list[dict[str, Any]]:
    us_gaap = facts.get("facts", {}).get("us-gaap", {})
    by_year: dict[str, dict[str, Any]] = {}
    for tag in tags:
        entry = us_gaap.get(tag)
        if not entry:
            continue
        for row in entry.get("units", {}).get(unit, []):
            form = row.get("form", "")
            fp = row.get("fp", "")
            end = row.get("end", "")
            start = row.get("start", "")
            if form in ("10-K", "10-K/A") and fp == "FY" and end:
                if start:
                    try:
                        days = (date.fromisoformat(end) - date.fromisoformat(start)).days
                        if not 300 <= days <= 380:
                            continue
                    except ValueError:
                        continue
                yr = end[:4]
                filed = row.get("filed", "")
                prev = by_year.get(yr)
                if not prev or filed >= prev["filed"]:
                    by_year[yr] = {"fy": int(yr), "end": end, "val": float(row["val"]), "filed": filed}
    ordered = [by_year[k] for k in sorted(by_year.keys())[-5:]]
    return [{"fy": r["fy"], "end": r["end"], "val": r["val"]} for r in ordered]


def _lookup_cik_live(symbol: str, timeout: float = 8.0) -> str:
    sym = symbol.upper()
    if sym in KNOWN_CIKS:
        return KNOWN_CIKS[sym]
    tickers = cached_get_json("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS, timeout=timeout, ttl=86400)
    for row in tickers.values():
        if str(row.get("ticker", "")).upper() == sym:
            return str(int(row["cik_str"])).zfill(10)
    raise KeyError(f"CIK not found for ticker '{sym}' in SEC EDGAR")


def get_company_financials(symbol: str, offline: bool = False, timeout: float = 10.0) -> dict[str, Any]:
    """Fetch audited annual XBRL financials and recent SEC filings for a US public company."""
    sym = symbol.upper().strip()
    if not offline:
        try:
            cik = _lookup_cik_live(sym, timeout=timeout)
            sub = cached_get_json(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=SEC_HEADERS, timeout=timeout)
            facts = cached_get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", headers=SEC_HEADERS, timeout=timeout)
            recent = sub.get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            dates = recent.get("filingDate", [])
            acc = recent.get("accessionNumber", [])
            docs = recent.get("primaryDocument", [])
            filings = []
            for i in range(min(len(forms), 60)):
                if forms[i] in ("10-K", "10-Q", "8-K"):
                    acc_clean = acc[i].replace("-", "")
                    filings.append(
                        {
                            "form": forms[i],
                            "filing_date": dates[i],
                            "accession_number": acc[i],
                            "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_clean}/{docs[i]}",
                        }
                    )
                    if len(filings) >= 10:
                        break
            rev = _extract_merged_annual(facts, ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"])
            op_inc = _extract_merged_annual(facts, ["OperatingIncomeLoss"])
            net_inc = _extract_merged_annual(facts, ["NetIncomeLoss"])
            ocf = _extract_merged_annual(facts, ["NetCashProvidedByUsedInOperatingActivities"])
            capex = _extract_merged_annual(facts, ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"])
            cash = _extract_merged_annual(facts, ["CashAndCashEquivalentsAtCarryingValue"])
            debt = _extract_merged_annual(facts, ["LongTermDebtAndCapitalLeaseObligations", "LongTermDebt"])
            shares = _extract_merged_annual(facts, ["WeightedAverageNumberOfDilutedSharesOutstanding"], unit="shares")
            # Never combine prior-year capex or stale balance-sheet data with current OCF.
            required = (rev, ocf, capex, cash, debt, shares)
            if not all(required) or len({series[-1]["end"] for series in required}) != 1:
                raise ValueError("Incomplete or misaligned annual SEC data.")
            latest_ocf = ocf[-1]["val"]
            latest_capex = abs(capex[-1]["val"])
            return {
                "symbol": sym,
                "cik": cik,
                "company_name": sub.get("name") or sym,
                "sic_description": sub.get("sicDescription") or "",
                "annual_revenue": rev,
                "annual_operating_income": op_inc,
                "annual_net_income": net_inc,
                "annual_operating_cash_flow": ocf,
                "annual_capex": capex,
                "latest_cash": cash[-1]["val"],
                "latest_debt": debt[-1]["val"],
                "diluted_shares": shares[-1]["val"],
                "latest_fcf": latest_ocf - latest_capex,
                "recent_filings": filings,
                "source_mode": "live",
            }
        except Exception:
            pass

    snap = load_snapshot("sec_edgar_financials.json")
    if sym not in snap:
        raise KeyError(f"SEC XBRL snapshot not found for '{sym}'. Offline symbols: {', '.join(sorted(snap.keys()))}")
    item = dict(snap[sym])
    item["source_mode"] = "offline_snapshot"
    return item


def get_recent_filings(symbol: str, limit: int = 8, offline: bool = False, timeout: float = 10.0) -> list[dict[str, Any]]:
    """Return latest 10-K, 10-Q, and 8-K filings with direct SEC.gov archive links."""
    fin = get_company_financials(symbol, offline=offline, timeout=timeout)
    return [{**item, "source_mode": fin["source_mode"]} for item in fin.get("recent_filings", [])[:limit]]


def compute_forensic_quality_flags(financials: dict[str, Any]) -> dict[str, Any]:
    """Run institutional forensic accounting quality checks on audited SEC XBRL fundamentals."""
    rev = financials.get("annual_revenue") or []
    op = financials.get("annual_operating_income") or []
    ni = financials.get("annual_net_income") or []
    fcf = float(financials.get("latest_fcf") or 0.0)
    cash = float(financials.get("latest_cash") or 0.0)
    debt = float(financials.get("latest_debt") or 0.0)

    latest_rev = rev[-1]["val"] if rev else 0.0
    prev_rev = rev[-2]["val"] if len(rev) >= 2 else latest_rev
    rev_growth = ((latest_rev / prev_rev) - 1.0) if prev_rev > 0 else 0.0

    latest_op = op[-1]["val"] if op else 0.0
    prev_op = op[-2]["val"] if len(op) >= 2 else latest_op
    op_margin = (latest_op / latest_rev) if latest_rev > 0 else 0.0
    prev_op_margin = (prev_op / prev_rev) if prev_rev > 0 else op_margin
    margin_delta_bps = (op_margin - prev_op_margin) * 10_000.0

    latest_ni = ni[-1]["val"] if ni else 0.0
    fcf_conversion = (fcf / latest_ni) if latest_ni > 0 else 0.0
    fcf_margin = (fcf / latest_rev) if latest_rev > 0 else 0.0
    net_cash = cash - debt
    debt_to_fcf = (debt / fcf) if fcf > 0 else 99.0

    flags: list[dict[str, str]] = []
    if fcf_conversion >= 0.85:
        flags.append({"code": "CASH_QUALITY", "severity": "PASS", "detail": f"Strong earnings quality: FCF / Net Income = {fcf_conversion:.2f}x (>= 0.85x)."})
    elif fcf_conversion >= 0.55:
        flags.append({"code": "CASH_QUALITY", "severity": "WATCH", "detail": f"Moderate cash conversion: FCF / Net Income = {fcf_conversion:.2f}x (elevated capex or accruals)."})
    else:
        flags.append({"code": "CASH_QUALITY", "severity": "ALERT", "detail": f"Low cash conversion: FCF / Net Income = {fcf_conversion:.2f}x — inspect working capital & capex intensity."})

    if margin_delta_bps >= 50:
        flags.append({"code": "MARGIN_TREND", "severity": "PASS", "detail": f"Operating leverage expanding: +{margin_delta_bps:.0f} bps YoY (op margin {op_margin*100:.1f}%)."})
    elif margin_delta_bps >= -150:
        flags.append({"code": "MARGIN_TREND", "severity": "WATCH", "detail": f"Operating margin stable: {margin_delta_bps:+.0f} bps YoY (op margin {op_margin*100:.1f}%)."})
    else:
        flags.append({"code": "MARGIN_TREND", "severity": "ALERT", "detail": f"Operating margin compression: {margin_delta_bps:.0f} bps YoY — check pricing power and cost inflation."})

    if net_cash >= 0:
        flags.append({"code": "BALANCE_SHEET", "severity": "PASS", "detail": f"Net cash fortress: +${net_cash/1e9:.2f}B net cash (Debt/FCF = {debt_to_fcf:.2f}x)."})
    elif debt_to_fcf <= 3.0:
        flags.append({"code": "BALANCE_SHEET", "severity": "WATCH", "detail": f"Manageable leverage: Net debt ${abs(net_cash)/1e9:.2f}B (Debt/FCF = {debt_to_fcf:.2f}x)."})
    else:
        flags.append({"code": "BALANCE_SHEET", "severity": "ALERT", "detail": f"High leverage risk: Debt/FCF = {debt_to_fcf:.2f}x — sensitive to higher refinancing yields."})

    score = sum(100 if f["severity"] == "PASS" else 65 if f["severity"] == "WATCH" else 25 for f in flags) / max(len(flags), 1)
    return {
        "symbol": financials.get("symbol"),
        "latest_revenue_b": round(latest_rev / 1e9, 2),
        "revenue_yoy_pct": round(rev_growth * 100.0, 2),
        "operating_margin_pct": round(op_margin * 100.0, 2),
        "fcf_margin_pct": round(fcf_margin * 100.0, 2),
        "fcf_to_net_income": round(fcf_conversion, 3),
        "net_cash_b": round(net_cash / 1e9, 2),
        "debt_to_fcf": round(debt_to_fcf, 2),
        "quality_score_100": round(score, 1),
        "flags": flags,
    }
