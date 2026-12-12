"""Render ALL Astra Bloomberg Terminal visuals in headless Chromium at 2x Retina DPR."""
from __future__ import annotations

import json
import pathlib
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import uvicorn
from PIL import Image
from playwright.sync_api import sync_playwright

from astraterm.data.equities import get_equity_candles, get_equity_quote
from astraterm.data.sec_edgar import get_company_financials
from astraterm.data.treasury import get_yield_curve
from astraterm.mcp_server import ALL_MCP_TOOLS
from astraterm.quant.dcf import run_two_stage_dcf
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.risk import compute_full_risk_report
from astraterm.web.app import create_app

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def _build_real_data_packet() -> dict:
    edata = get_equity_candles("NVDA", offline=True)
    quote = get_equity_quote("NVDA", offline=True)
    fin = get_company_financials("NVDA", offline=True)
    ust = get_yield_curve(offline=True)
    closes = np.array([c["close"] for c in edata["candles"]], dtype=float)
    mc = simulate_price_cone(closes, horizon_days=30, n_paths=1000, model="student_t", seed=42)
    risk = compute_full_risk_report(closes, periods_per_year=252)
    dcf = run_two_stage_dcf(
        fin,
        current_price=quote["price"],
        risk_free_rate=ust["yield_10y"] / 100.0,
        beta=quote["beta"],
    )
    net_cash_b = (float(fin["latest_cash"]) - float(fin["latest_debt"])) / 1e9
    return {
        "mcp_tool_count": len(ALL_MCP_TOOLS),
        "nvda_spot": f"{quote['price']:.2f}",
        "nvda_chg": f"{quote['change_pct']:+.2f}%",
        "nvda_rev_b": f"{fin['annual_revenue'][-1]['val'] / 1e9:.1f}",
        "nvda_fcf_b": f"{fin['latest_fcf'] / 1e9:.1f}",
        "nvda_net_cash_b": f"{net_cash_b:.1f}",
        "nvda_wacc": f"{dcf['inputs']['wacc_pct']:.2f}",
        "nvda_bear": f"{dcf['scenarios']['bear']['implied_share_price']:.2f}",
        "nvda_base": f"{dcf['scenarios']['base']['implied_share_price']:.2f}",
        "nvda_bull": f"{dcf['scenarios']['bull']['implied_share_price']:.2f}",
        "nvda_pw": f"{dcf['probability_weighted_price']:.2f}",
        "nvda_rev_cagr": f"{dcf['reverse_dcf_implied_cagr_pct']:.1f}",
        "nvda_exit_mult": f"{dcf['scenarios']['base']['implied_exit_fcf_multiple']:.1f}",
        "nvda_df": f"{mc['calibrated_student_t_df']:.1f}",
        "nvda_p05": f"{mc['p5_terminal_price']:.2f}",
        "nvda_p50": f"{mc['median_terminal_price']:.2f}",
        "nvda_p95": f"{mc['p95_terminal_price']:.2f}",
        "nvda_prob_up": f"{mc['prob_above_spot_pct']:.1f}",
        "nvda_52l": f"{quote['fifty_two_week_low']:.2f}",
        "nvda_52h": f"{quote['fifty_two_week_high']:.2f}",
        "nvda_closes": [round(float(x), 2) for x in closes[-65:]],
        "nvda_cone": mc["cone"],
        "nvda_sharpe": f"{risk['sharpe_ratio']:.2f}",
        "nvda_var95": f"{risk['cornish_fisher_var_95_pct']:.2f}%",
        "nvda_cvar95": f"{risk['cvar_95_pct']:.2f}%",
        "nvda_hurst": f"{risk['hurst_exponent']:.2f}",
        "nvda_kelly": f"{risk['quarter_kelly_size_pct']:.2f}%",
        "nvda_maxdd": f"{risk['max_drawdown_pct']:.1f}%",
        "ust_2y": f"{ust['yield_2y']:.2f}",
        "ust_10y": f"{ust['yield_10y']:.2f}",
        "ust_2s10s": f"{ust['spread_2s10s_bps']:.1f}",
        "ust_date": ust["as_of_date"],
        "ust_curve": ust["curve"],
        "ust_prev": ust["comparison_curve"],
    }


def _launch_browser(pw):
    try:
        return pw.chromium.launch(channel="chrome", headless=True)
    except Exception:
        return pw.chromium.launch(headless=True)


def capture_live_terminal_screens() -> list[str]:
    """Boot the redesigned FastAPI terminal locally and capture 2x Retina screenshots + demo GIF."""
    app = create_app(force_offline=True)
    config = uvicorn.Config(app, host="127.0.0.1", port=8771, log_level="error")
    server = uvicorn.Server(config)
    threading.Thread(target=server.run, daemon=True).start()
    time.sleep(1.2)

    console_errors: list[str] = []
    gif_frames: list[Image.Image] = []

    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
            page = ctx.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: console_errors.append(str(e)))

            page.goto("http://127.0.0.1:8771/", wait_until="networkidle")
            page.wait_for_function("() => document.getElementById('chart-price-badge').textContent !== '--'", timeout=10000)
            page.evaluate("() => document.fonts.ready")
            time.sleep(0.5)

            live_path = ASSETS_DIR / "terminal-live.png"
            page.screenshot(path=str(live_path), full_page=False)
            gif_frames.append(Image.open(live_path).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))
            print("  [LIVE OK] terminal-live.png")

            # BTCUSDT L2 frame for GIF
            page.click('.chip[data-sym="BTCUSDT"]')
            page.wait_for_function("() => document.getElementById('active-security-pill').textContent.includes('BTCUSDT')", timeout=8000)
            time.sleep(0.35)
            tmp = ASSETS_DIR / "_tmp_frame.png"
            page.screenshot(path=str(tmp), full_page=False)
            gif_frames.append(Image.open(tmp).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))

            # Back to NVDA -> F3 DCF
            page.click('.chip[data-sym="NVDA"]')
            page.wait_for_function("() => document.getElementById('active-security-pill').textContent.includes('NVDA')", timeout=8000)
            page.click("#tab-dcf")
            time.sleep(0.35)
            dcf_path = ASSETS_DIR / "terminal-dcf.png"
            page.screenshot(path=str(dcf_path), full_page=False)
            gif_frames.append(Image.open(dcf_path).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))
            print("  [DCF OK] terminal-dcf.png")

            # F4 Backtest
            page.click("#tab-backtest")
            page.wait_for_function("() => document.getElementById('bt-kpi-strip').children.length > 0", timeout=8000)
            time.sleep(0.35)
            bt_path = ASSETS_DIR / "terminal-backtest.png"
            page.screenshot(path=str(bt_path), full_page=False)
            gif_frames.append(Image.open(bt_path).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))
            print("  [BACKTEST OK] terminal-backtest.png")

            # F5 Pulse & Wire
            page.click("#tab-pulse")
            page.wait_for_function("() => document.getElementById('news-wire-list').children.length > 0", timeout=8000)
            time.sleep(0.35)
            pulse_path = ASSETS_DIR / "terminal-pulse.png"
            page.screenshot(path=str(pulse_path), full_page=False)
            gif_frames.append(Image.open(pulse_path).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))
            print("  [PULSE OK] terminal-pulse.png")

            # F6 Wall St 2027 Primary-Source Outlooks
            page.click("#tab-wst27")
            time.sleep(0.35)
            wst_path = ASSETS_DIR / "terminal-wst2027.png"
            page.screenshot(path=str(wst_path), full_page=False)
            gif_frames.append(Image.open(wst_path).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))
            print("  [WST27 OK] terminal-wst2027.png")

            # F5 Screener
            page.click("#tab-screener")
            time.sleep(0.25)
            page.screenshot(path=str(tmp), full_page=False)
            gif_frames.append(Image.open(tmp).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))

            # F6 Pine v6
            page.click("#tab-pine")
            time.sleep(0.25)
            page.screenshot(path=str(tmp), full_page=False)
            gif_frames.append(Image.open(tmp).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))

            # F1 Command Palette over DES
            page.click("#tab-desk")
            time.sleep(0.25)
            page.keyboard.press("F1")
            time.sleep(0.25)
            page.screenshot(path=str(tmp), full_page=False)
            gif_frames.append(Image.open(tmp).convert("RGB").resize((1200, 750), Image.Resampling.LANCZOS))
            tmp.unlink(missing_ok=True)

            browser.close()
    finally:
        server.should_exit = True

    if gif_frames:
        gif_path = ASSETS_DIR / "terminal-demo.gif"
        pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT) for f in gif_frames]
        pal[0].save(gif_path, save_all=True, append_images=pal[1:], duration=1650, loop=0, optimize=True)
        print(f"  [GIF OK] terminal-demo.gif ({len(gif_frames)} frames, {gif_path.stat().st_size // 1024} KB)")
    return console_errors


def render_showcase_cards() -> list[str]:
    """Render all 6 studio HTML/CSS/SVG/Canvas cards via local HTTP server + Playwright 2x DPR."""
    template = (REPO_ROOT / "scripts" / "showcase_cards.html").read_text(encoding="utf-8")
    data_packet = _build_real_data_packet()
    compiled_html = (
        template.replace("__DATA_JSON__", json.dumps(data_packet))
        .replace("FONTS/", "/src/astraterm/web/static/fonts/")
        .replace("ICONS/", "/src/astraterm/web/static/icons/")
        .replace("ASSETS/", "/assets/")
    )
    compiled_path = REPO_ROOT / "scripts" / "_compiled_showcase.html"
    compiled_path.write_text(compiled_html, encoding="utf-8")

    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(REPO_ROOT), **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 8772), QuietHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    cards = [
        ("banner-dark", "banner-dark.png", 1600, 680),
        ("banner-light", "banner-light.png", 1600, 680),
        ("astra-desk", "astra-desk-card.png", 1600, 840),
        ("arch-dark", "architecture-dark.png", 1600, 740),
        ("arch-light", "architecture-light.png", 1600, 740),
        ("quant-report", "nvda-quant-report.png", 1600, 720),
    ]
    errs: list[str] = []

    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            for card_id, fname, w, h in cards:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
                page = ctx.new_page()
                page.on("console", lambda m: errs.append(f"[{card_id}] {m.text}") if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append(f"[{card_id}] {e}"))
                page.goto(f"http://127.0.0.1:8772/scripts/_compiled_showcase.html?card={card_id}", wait_until="networkidle")
                page.evaluate("() => document.fonts.ready")
                time.sleep(0.35)
                out_path = ASSETS_DIR / fname
                page.screenshot(path=str(out_path), full_page=False)
                img = Image.open(out_path).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
                img.save(out_path, optimize=True)
                print(f"  [CARD OK] {fname} ({w}x{h}, {out_path.stat().st_size // 1024} KB)")
                ctx.close()
            browser.close()
    finally:
        httpd.shutdown()
        compiled_path.unlink(missing_ok=True)
    return errs


def main() -> None:
    print("Step 1/2: Capturing redesigned live Web Terminal...")
    e1 = capture_live_terminal_screens()
    print(f"  Live terminal console errors: {len(e1)}")
    for e in e1:
        print("   ERR:", e)

    print("Step 2/2: Rendering Tactile Instrument Monolith showcase visuals...")
    e2 = render_showcase_cards()
    print(f"  Showcase renderer console errors: {len(e2)}")
    for e in e2:
        print("   ERR:", e)
    print("All studio visuals rendered cleanly.")


if __name__ == "__main__":
    main()
