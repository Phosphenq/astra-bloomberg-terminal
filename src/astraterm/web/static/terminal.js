(() => {
  "use strict";

  const state = {
    symbol: "NVDA",
    bundle: null,
    yieldCurve: null,
    polymarket: null,
    wallstreet: null,
    sentiment: null,
    news: null,
    backtest: null,
    backtestStrategy: "trend_ribbon",
    alerts: [],
    screener: [],
    wacc: null,
    growth: null,
    tg: 0.03,
  };

  const COMMANDS = [
    { cmd: "NVDA DES", desc: "NVIDIA Corp | VPVR Volume Profile, Ribbon, MC Cone & SEC XBRL" },
    { cmd: "NVDA DCF", desc: "NVIDIA Corp | Interactive 2-Stage DCF & 5x5 Sensitivity" },
    { cmd: "NVDA BT", desc: "NVIDIA Corp | Lookahead-Free Strategy Backtest (Fees & Slippage)" },
    { cmd: "SENT", desc: "Market Pulse | Fear & Greed Gauge, AI Signal Packet & Live Wire" },
    { cmd: "AAPL DCF", desc: "Apple Inc | SEC EDGAR XBRL DCF & Formula Excel Export" },
    { cmd: "MSFT DES", desc: "Microsoft Corp | Valuation, VPVR & 30D Fat-Tail Cone" },
    { cmd: "BTCUSDT GP", desc: "Bitcoin Spot | Candlesticks, L2 Microprice & Liquidity Walls" },
    { cmd: "BTCUSDT BT", desc: "Bitcoin Spot | Walk-Forward Backtest & Deflated Sharpe" },
    { cmd: "WST27", desc: "Wall St 2027 | 18 Primary-Source Institutional Outlooks" },
    { cmd: "EQS", desc: "Multi-Asset Screener | Sortable Equities, ETFs & Crypto" },
    { cmd: "NVDA PINE", desc: "TradingView Pine Script v6 Overlay" },
    { cmd: "NVDA MEMO", desc: "GPT-6.3 Astra Investment Committee Memo" },
  ];

  function updateClock() {
    const el = document.getElementById("clock-utc");
    if (el) el.textContent = new Date().toISOString().slice(11, 19) + " UTC";
  }
  setInterval(updateClock, 1000);
  updateClock();

  function paintRangeTrack(input) {
    const min = parseFloat(input.min);
    const max = parseFloat(input.max);
    const val = parseFloat(input.value);
    const pct = ((val - min) / Math.max(0.0001, max - min)) * 100;
    const fill = input.classList.contains("pro-range-emerald") ? "#2ECC8F" : "#E5A93C";
    input.style.background = `linear-gradient(90deg, ${fill} 0%, ${fill} ${pct}%, #222328 ${pct}%, #222328 100%)`;
  }

  // Accessible Tabs (Modern Web Guidance)
  const tabs = [...document.querySelectorAll('.fn-tabs [role="tab"]')];
  const panels = [...document.querySelectorAll('[role="tabpanel"]')];

  function selectTab(tabId) {
    for (const t of tabs) {
      const active = t.id === tabId;
      t.setAttribute("aria-selected", active ? "true" : "false");
      const panel = document.getElementById(t.dataset.panel);
      if (panel) {
        if (active) {
          panel.removeAttribute("hidden");
          panel.setAttribute("tabindex", "0");
        } else {
          panel.setAttribute("hidden", "until-found");
          panel.removeAttribute("tabindex");
        }
      }
    }
    if (tabId === "tab-desk") {
      requestAnimationFrame(() => {
        drawPriceCanvas();
        drawYieldCanvas();
      });
    } else if (tabId === "tab-backtest") {
      loadBacktest(state.symbol);
    } else if (tabId === "tab-pulse") {
      requestAnimationFrame(() => drawFngGauge());
      loadNews(state.symbol);
      loadAlerts();
    } else if (tabId === "tab-memo") {
      loadMemo(state.symbol);
    }
  }

  for (const t of tabs) t.addEventListener("click", () => selectTab(t.id));
  for (const p of panels) {
    p.addEventListener("beforematch", () => {
      const owner = tabs.find((t) => t.dataset.panel === p.id);
      if (owner) selectTab(owner.id);
    });
  }

  // Native <dialog> Command Palette + Light-Dismiss Fallback
  const cmdDialog = document.getElementById("cmd-palette");
  const cmdFilter = document.getElementById("cmd-filter");
  const cmdList = document.getElementById("cmd-list");

  function renderCmdList(query = "") {
    const q = query.trim().toLowerCase();
    const matches = COMMANDS.filter(
      (c) => !q || c.cmd.toLowerCase().includes(q) || c.desc.toLowerCase().includes(q)
    );
    cmdList.innerHTML = "";
    for (const item of matches) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cmd-item";
      btn.innerHTML = `<span class="amb">${escapeHtml(item.cmd)}</span><span class="meta-inline">${escapeHtml(item.desc)}</span>`;
      btn.addEventListener("click", () => {
        cmdDialog.close();
        runGoCommand(item.cmd);
      });
      cmdList.appendChild(btn);
    }
  }

  function openCmdPalette() {
    renderCmdList("");
    cmdFilter.value = "";
    if (!cmdDialog.open) cmdDialog.showModal();
    cmdFilter.focus();
  }

  if (!("commandForElement" in HTMLButtonElement.prototype)) {
    document.getElementById("btn-open-cmd").addEventListener("click", openCmdPalette);
  } else {
    cmdDialog.addEventListener("toggle", () => { if (cmdDialog.open) renderCmdList(""); });
    document.getElementById("btn-open-cmd").addEventListener("click", () => renderCmdList(""));
  }

  if (!("closedBy" in HTMLDialogElement.prototype)) {
    let pressedOutside = false;
    const isOutside = (e) => {
      const r = cmdDialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    cmdDialog.addEventListener("pointerdown", (e) => { pressedOutside = isOutside(e); });
    cmdDialog.addEventListener("pointerup", (e) => { if (pressedOutside && isOutside(e)) cmdDialog.close(); });
  }

  cmdFilter.addEventListener("input", () => renderCmdList(cmdFilter.value));
  cmdFilter.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const val = cmdFilter.value.trim();
      cmdDialog.close();
      if (val) runGoCommand(val);
    }
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      openCmdPalette();
      return;
    }
    if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "SELECT") {
      e.preventDefault();
      document.getElementById("go-input").focus();
      return;
    }
    const fMap = {
      F1: () => openCmdPalette(),
      F2: () => selectTab("tab-desk"),
      F3: () => selectTab("tab-dcf"),
      F4: () => selectTab("tab-backtest"),
      F5: () => selectTab("tab-pulse"),
      F6: () => selectTab("tab-wst27"),
      F7: () => selectTab("tab-screener"),
      F8: () => selectTab("tab-pine"),
      F9: () => selectTab("tab-memo"),
    };
    if (fMap[e.key]) {
      e.preventDefault();
      fMap[e.key]();
    }
  });

  async function runGoCommand(raw) {
    const tokens = raw.trim().toUpperCase().split(/\s+/).filter(Boolean);
    if (!tokens.length) return;
    const fnKeywords = {
      DES: "tab-desk", GP: "tab-desk", YCRV: "tab-desk",
      DCF: "tab-dcf", FA: "tab-dcf",
      BT: "tab-backtest", BACKTEST: "tab-backtest",
      SENT: "tab-pulse", PULSE: "tab-pulse", NEWS: "tab-pulse", ALRT: "tab-pulse", WATCH: "tab-pulse",
      WST27: "tab-wst27", WS27: "tab-wst27",
      EQS: "tab-screener", SCREENER: "tab-screener",
      PINE: "tab-pine", MEMO: "tab-memo",
    };
    let targetTab = null;
    let targetSym = null;
    for (const tok of tokens) {
      if (fnKeywords[tok]) targetTab = fnKeywords[tok];
      else if (/^[A-Z^][A-Z0-9.-]{0,11}$/.test(tok)) targetSym = tok;
    }
    if (targetSym && targetSym !== state.symbol) {
      state.wacc = null;
      state.growth = null;
      if (!await loadSymbol(targetSym)) return;
    }
    if (targetTab) selectTab(targetTab);
  }

  document.getElementById("go-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const inp = document.getElementById("go-input");
    runGoCommand(inp.value);
    inp.value = "";
  });

  for (const chip of document.querySelectorAll(".chip[data-sym]")) {
    chip.addEventListener("click", () => {
      state.wacc = null;
      state.growth = null;
      loadSymbol(chip.dataset.sym);
    });
  }

  function triggerXlsxDownload() {
    if (state.symbol.endsWith("USDT")) return;
    const params = new URLSearchParams();
    if (state.wacc !== null) params.set("wacc", String(state.wacc));
    if (state.growth !== null) params.set("growth", String(state.growth));
    params.set("terminal_growth", String(state.tg));
    window.location.href = `/api/dcf/${encodeURIComponent(state.symbol)}/xlsx?${params.toString()}`;
  }
  document.getElementById("btn-export-xlsx").addEventListener("click", triggerXlsxDownload);
  document.getElementById("btn-export-xlsx-2").addEventListener("click", triggerXlsxDownload);

  async function fetchJson(url, opts = undefined) {
    const r = await fetch(url, opts);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  function escapeHtml(value) {
    return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");
  }

  let symbolRequest = 0;
  let memoRequest = 0;
  let btRequest = 0;

  function disableExports() {
    document.getElementById("btn-export-xlsx").disabled = true;
    document.getElementById("btn-export-xlsx-2").disabled = true;
  }

  async function loadSymbol(sym) {
    clearTimeout(dcfTimer);
    const request = ++symbolRequest;
    const symbol = sym.toUpperCase();
    disableExports();
    const badge = document.getElementById("feed-mode-badge");
    badge.textContent = "LOADING " + symbol;
    for (const c of document.querySelectorAll(".chip[data-sym]")) {
      c.classList.toggle("active", c.dataset.sym === symbol);
    }
    const params = new URLSearchParams();
    if (state.wacc !== null) params.set("wacc", String(state.wacc));
    if (state.growth !== null) params.set("growth", String(state.growth));
    params.set("terminal_growth", String(state.tg));
    let bundle;
    try {
      bundle = await fetchJson(`/api/terminal/${encodeURIComponent(symbol)}?${params.toString()}`);
    } catch (error) {
      if (request === symbolRequest) {
        badge.textContent = `${symbol} UNAVAILABLE (${error.message})`;
        for (const chip of document.querySelectorAll(".chip[data-sym]")) {
          chip.classList.toggle("active", chip.dataset.sym === state.symbol);
        }
      }
      return false;
    }
    if (request !== symbolRequest) return false;
    state.symbol = symbol;
    state.bundle = bundle;
    document.getElementById("alrt-sym").value = symbol;
    renderBundle(bundle);
    if (!document.getElementById("panel-backtest").hidden) loadBacktest(symbol);
    if (!document.getElementById("panel-pulse").hidden) loadNews(symbol);
    return true;
  }

  async function loadMemo(sym) {
    const box = document.getElementById("memo-body");
    document.getElementById("memo-title").textContent = `GPT-6.3 Astra Investment Committee Memo / ${sym}`;
    box.textContent = "Synthesizing institutional IC memo...";
    const request = ++memoRequest;
    let data;
    try {
      data = await fetchJson(`/api/memo/${encodeURIComponent(sym)}`);
    } catch (error) {
      if (request === memoRequest) box.textContent = error.message;
      return;
    }
    if (request !== memoRequest || sym !== state.symbol) return;
    document.getElementById("memo-engine-badge").textContent = data.engine_mode.toUpperCase();
    box.innerHTML = data.markdown
      .replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/^# (.+)$/gm, "<h1>$1</h1>")
      .replace(/^## (.+)$/gm, "<h2>$1</h2>")
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/^- (.+)$/gm, "<div>- $1</div>")
      .replace(/\n\n/g, "<br>");
  }

  async function loadBacktest(sym) {
    const reqId = ++btRequest;
    const fee = parseFloat(document.getElementById("bt-fee").value || "10");
    const slip = parseFloat(document.getElementById("bt-slip").value || "5");
    try {
      const url = `/api/backtest/${encodeURIComponent(sym)}?strategy=${encodeURIComponent(state.backtestStrategy)}&fee_bps=${fee}&slippage_bps=${slip}`;
      const bt = await fetchJson(url);
      if (reqId !== btRequest) return;
      state.backtest = bt;
      renderBacktest(bt);
    } catch (err) {
      console.error("Backtest error:", err);
    }
  }

  function renderBacktest(bt) {
    document.getElementById("bt-title").textContent = `Walk-Forward Backtest / ${bt.symbol} (${bt.strategy.toUpperCase()})`;
    const dsrPct = (bt.deflated_sharpe_prob * 100).toFixed(1);
    const dsrEl = document.getElementById("bt-dsr-badge");
    dsrEl.textContent = `DSR(3) ${dsrPct}%`;
    dsrEl.className = bt.deflated_sharpe_prob >= 0.7 ? "tag-emerald" : "tag-amber";

    document.getElementById("bt-cost-summary").textContent =
      `${bt.source_mode.toUpperCase()} | Fee ${bt.fee_bps}bps | Slip ${bt.slippage_bps}bps | Total Cost Drag $${bt.total_cost_drag_usd.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

    document.getElementById("bt-kpi-strip").innerHTML = `
      <div class="metric-cell"><span class="metric-k">NET RETURN</span><span class="metric-v ${bt.net_return_pct >= 0 ? "pos" : "neg"}">${bt.net_return_pct >= 0 ? "+" : ""}${bt.net_return_pct.toFixed(2)}%</span></div>
      <div class="metric-cell"><span class="metric-k">BUY &amp; HOLD</span><span class="metric-v ${bt.buy_and_hold_return_pct >= 0 ? "pos" : "neg"}">${bt.buy_and_hold_return_pct >= 0 ? "+" : ""}${bt.buy_and_hold_return_pct.toFixed(2)}%</span></div>
      <div class="metric-cell"><span class="metric-k">ALPHA VS B&amp;H</span><span class="metric-v ${bt.excess_return_pct >= 0 ? "pos" : "neg"}">${bt.excess_return_pct >= 0 ? "+" : ""}${bt.excess_return_pct.toFixed(2)}%</span></div>
      <div class="metric-cell"><span class="metric-k">SHARPE / MAX DD</span><span class="metric-v amb">${bt.sharpe_ratio.toFixed(2)} / ${bt.max_drawdown_pct.toFixed(1)}%</span></div>
      <div class="metric-cell"><span class="metric-k">WIN RATE / PF</span><span class="metric-v">${bt.win_rate_pct.toFixed(1)}% / ${bt.profit_factor?.toFixed(2) ?? "—"}</span></div>
      <div class="metric-cell"><span class="metric-k">ROUND TRIPS</span><span class="metric-v">${bt.trade_count}${bt.open_position ? " (+1 OPEN)" : ""}</span></div>
    `;

    drawBacktestCanvas();

    const rows = bt.round_trips || [];
    if (!rows.length) {
      document.getElementById("bt-trades-wrap").innerHTML =
        `<div class="meta-inline" style="padding:12px">No closed round-trips in this window (${bt.open_position ? "1 position currently open" : "flat"}).</div>`;
      return;
    }
    document.getElementById("bt-trades-wrap").innerHTML = `
      <table class="data-table">
        <thead><tr><th>Entry Date</th><th>Exit Date</th><th>Entry Fill ($)</th><th>Exit Fill ($)</th><th>Bars Held</th><th>Net Return</th></tr></thead>
        <tbody>
          ${rows.map((t) => `
            <tr>
              <td>${escapeHtml(t.entry_date)}</td>
              <td>${escapeHtml(t.exit_date)}</td>
              <td>$${Number(t.entry_price).toFixed(2)}</td>
              <td>$${Number(t.exit_price).toFixed(2)}</td>
              <td>${t.bars_held}</td>
              <td class="${t.net_return_pct >= 0 ? "pos" : "neg"}">${t.net_return_pct >= 0 ? "+" : ""}${t.net_return_pct.toFixed(2)}%</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  function drawBacktestCanvas() {
    const bt = state.backtest;
    if (!bt || !bt.equity_curve || bt.equity_curve.length < 2) return;
    const canvas = document.getElementById("backtest-canvas");
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 40 || rect.height < 40) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const W = rect.width, H = rect.height;
    const padL = 62, padR = 24, padT = 24, padB = 24;
    const plotW = W - padL - padR, plotH = H - padT - padB;

    ctx.fillStyle = "#0D0D0F";
    ctx.fillRect(0, 0, W, H);

    const eq = bt.equity_curve;
    const vals = [...eq.map((p) => p.strategy_equity), ...eq.map((p) => p.bh_equity)];
    let minV = Math.min(...vals), maxV = Math.max(...vals);
    const pad = (maxV - minV) * 0.08 || 1000;
    minV -= pad; maxV += pad;

    const xOf = (i) => padL + (i / (eq.length - 1)) * plotW;
    const yOf = (v) => padT + (1 - (v - minV) / (maxV - minV)) * plotH;

    ctx.strokeStyle = "rgba(239, 236, 230, 0.05)";
    ctx.font = '10px "Geist Mono", monospace';
    ctx.fillStyle = "#7A7873";
    for (let g = 0; g <= 4; g++) {
      const y = padT + (g / 4) * plotH;
      const v = maxV - (g / 4) * (maxV - minV);
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
      ctx.fillText("$" + Math.round(v / 1000) + "k", 8, y + 3);
    }

    // Buy & Hold dashed baseline
    ctx.strokeStyle = "#6E6C68";
    ctx.lineWidth = 1.5;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    eq.forEach((p, i) => i === 0 ? ctx.moveTo(xOf(i), yOf(p.bh_equity)) : ctx.lineTo(xOf(i), yOf(p.bh_equity)));
    ctx.stroke();
    ctx.setLineDash([]);

    // Strategy equity fill + Tungsten Gold line
    const grad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
    grad.addColorStop(0, "rgba(46, 204, 143, 0.18)");
    grad.addColorStop(1, "rgba(46, 204, 143, 0.00)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    eq.forEach((p, i) => i === 0 ? ctx.moveTo(xOf(i), yOf(p.strategy_equity)) : ctx.lineTo(xOf(i), yOf(p.strategy_equity)));
    ctx.lineTo(xOf(eq.length - 1), padT + plotH);
    ctx.lineTo(xOf(0), padT + plotH);
    ctx.closePath();
    ctx.fill();

    ctx.strokeStyle = "#2ECC8F";
    ctx.lineWidth = 2.0;
    ctx.beginPath();
    eq.forEach((p, i) => i === 0 ? ctx.moveTo(xOf(i), yOf(p.strategy_equity)) : ctx.lineTo(xOf(i), yOf(p.strategy_equity)));
    ctx.stroke();

    // Legend
    ctx.font = '700 10.5px "Geist Mono", monospace';
    ctx.fillStyle = "#2ECC8F";
    ctx.fillText(`STRATEGY $${Math.round(bt.ending_equity).toLocaleString("en-US")}`, padL + 8, 15);
    ctx.fillStyle = "#A09E99";
    ctx.fillText(`BUY & HOLD $${Math.round(eq[eq.length - 1].bh_equity).toLocaleString("en-US")}`, padL + 200, 15);

    ctx.fillStyle = "#7A7873";
    ctx.font = '10px "Geist Mono", monospace';
    for (const idx of [0, Math.floor(eq.length / 2), eq.length - 1]) {
      ctx.fillText(eq[idx].date.slice(2), xOf(idx) - 22, H - 7);
    }
  }

  for (const btn of document.querySelectorAll(".bt-seg-btn")) {
    btn.addEventListener("click", () => {
      state.backtestStrategy = btn.dataset.strat;
      for (const b of document.querySelectorAll(".bt-seg-btn")) b.classList.toggle("active", b === btn);
      loadBacktest(state.symbol);
    });
  }
  document.getElementById("btn-run-bt").addEventListener("click", () => loadBacktest(state.symbol));

  // Sentiment & Radial Fear & Greed Gauge
  function renderSentiment(s) {
    state.sentiment = s;
    const topFng = document.getElementById("top-fng-badge");
    topFng.textContent = `F&G ${Math.round(s.composite_score)} ${s.classification}`;
    topFng.style.color = s.composite_score < 45 ? "#EE5D52" : s.composite_score > 55 ? "#2ECC8F" : "#E5A93C";
    document.getElementById("top-btcdom-badge").textContent = `BTC DOM ${s.btc_dominance_pct.toFixed(1)}%`;

    const badge = document.getElementById("fng-class-badge");
    badge.textContent = `${s.composite_score} / 100 (${s.classification})`;
    badge.className = s.composite_score < 45 ? "tag-red" : s.composite_score > 55 ? "tag-emerald" : "tag-amber";
    document.getElementById("fng-meta-readout").textContent =
      `VIX ${s.vix_spot.toFixed(2)} | BTC Dom ${s.btc_dominance_pct.toFixed(1)}% | Crypto F&G ${s.crypto_fng.score}`;

    document.getElementById("sentiment-factors").innerHTML = s.factors.map((f) => {
      const col = f.score_100 < 40 ? "#EE5D52" : f.score_100 > 60 ? "#2ECC8F" : "#E5A93C";
      return `
        <div class="factor-row">
          <div class="factor-top">
            <span>${escapeHtml(f.label)}</span>
            <span style="color:${col};font-weight:700">${escapeHtml(f.reading)} (${f.score_100.toFixed(0)})</span>
          </div>
          <div class="factor-bar-bg">
            <div class="factor-bar-fill" style="width:${f.score_100}%;background:${col}"></div>
          </div>
        </div>
      `;
    }).join("");
    drawFngGauge();
  }

  function drawFngGauge() {
    const s = state.sentiment;
    if (!s) return;
    const canvas = document.getElementById("fng-canvas");
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 40 || rect.height < 40) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const W = rect.width, H = rect.height;
    ctx.fillStyle = "#0A0A0B";
    ctx.fillRect(0, 0, W, H);

    const cx = W / 2, cy = H * 0.68, r = Math.min(W * 0.39, H * 0.52);
    const arcSegs = [
      { a0: Math.PI, a1: Math.PI * 1.25, col: "#EE5D52" },
      { a0: Math.PI * 1.25, a1: Math.PI * 1.48, col: "#FF5A1F" },
      { a0: Math.PI * 1.48, a1: Math.PI * 1.62, col: "#E5A93C" },
      { a0: Math.PI * 1.62, a1: Math.PI * 2.0, col: "#2ECC8F" },
    ];
    ctx.lineWidth = 14;
    ctx.lineCap = "butt";
    for (const seg of arcSegs) {
      ctx.strokeStyle = seg.col;
      ctx.beginPath();
      ctx.arc(cx, cy, r, seg.a0, seg.a1);
      ctx.stroke();
    }

    // Needle pointer
    const frac = Math.max(0, Math.min(1, s.composite_score / 100));
    const ang = Math.PI + frac * Math.PI;
    ctx.strokeStyle = "#EFECE6";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(ang) * (r - 12), cy + Math.sin(ang) * (r - 12));
    ctx.stroke();
    ctx.fillStyle = "#FF5A1F";
    ctx.beginPath(); ctx.arc(cx, cy, 4.5, 0, Math.PI * 2); ctx.fill();

    ctx.textAlign = "center";
    ctx.fillStyle = "#EFECE6";
    ctx.font = '700 28px "Bricolage Grotesque", sans-serif';
    ctx.fillText(Math.round(s.composite_score), cx, cy + 28);
    ctx.fillStyle = s.composite_score < 45 ? "#EE5D52" : s.composite_score > 55 ? "#2ECC8F" : "#E5A93C";
    ctx.font = '700 10.5px "Geist Mono", monospace';
    ctx.fillText(s.classification, cx, cy + 44);
  }

  function renderAgentPacket(pkt) {
    if (!pkt) return;
    document.getElementById("agent-pkt-title").textContent = `AI Agent Signal Packet / ${pkt.symbol}`;
    const bEl = document.getElementById("agent-bias-badge");
    bEl.textContent = pkt.action_bias;
    bEl.className = pkt.action_bias === "LONG_BIAS" ? "tag-emerald" : pkt.action_bias === "SHORT_BIAS" ? "tag-red" : "tag-amber";
    document.getElementById("agent-score-readout").textContent = `Conviction ${pkt.conviction_score}/5 | RVOL ${pkt.rvol_20d ?? "—"}x`;

    const rm = pkt.risk_map;
    document.getElementById("agent-packet-box").innerHTML = `
      <div class="kpi-grid-4">
        <div class="kpi-box"><span class="k">ENTRY REF</span><span class="v">$${rm.entry_ref.toFixed(2)}</span></div>
        <div class="kpi-box"><span class="k">ATR STOP (LONG)</span><span class="v neg">$${rm.atr_stop_long.toFixed(2)}</span></div>
        <div class="kpi-box"><span class="k">1.5R TARGET</span><span class="v pos">$${rm.target_1_5r_long.toFixed(2)}</span></div>
        <div class="kpi-box"><span class="k">VPVR POC MAGNET</span><span class="v amb">$${pkt.poc_price?.toFixed(2) ?? "—"}</span></div>
      </div>
      <div class="check-list">
        ${pkt.conviction_checks.map((c) => `
          <div class="check-row">
            <strong class="${c.passed ? "pos" : "neg"}">${c.passed ? "PASS" : "FAIL"}</strong>
            <span>${escapeHtml(c.name)}</span>
            <span class="meta-inline">${escapeHtml(c.detail)}</span>
          </div>
        `).join("")}
      </div>
    `;
  }

  async function loadNews(sym) {
    try {
      const data = await fetchJson(`/api/news/${encodeURIComponent(sym)}?limit=10`);
      state.news = data;
      document.getElementById("news-wire-title").textContent = `Breaking Market & SEC Wire / ${data.symbol}`;
      document.getElementById("news-mode-badge").textContent = data.source_mode.toUpperCase();
      document.getElementById("news-sent-summary").textContent =
        `Bull ${data.sentiment_summary.bullish_pct}% | Bear ${data.sentiment_summary.bearish_pct}%`;
      document.getElementById("news-wire-list").innerHTML = data.items.map((it) => {
        const cls = it.sentiment_tag === "BULLISH" ? "pos" : it.sentiment_tag === "BEARISH" ? "neg" : "amb";
        return `
          <div class="news-row">
            <strong class="${cls}" style="font-family:var(--mono);font-size:10px">${escapeHtml(it.sentiment_tag)}</strong>
            <a href="${escapeHtml(it.url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(it.title)}">${escapeHtml(it.title)}</a>
            <span class="meta-inline">${escapeHtml(it.source)}</span>
          </div>
        `;
      }).join("");
    } catch (err) {
      console.error("News error:", err);
    }
  }

  async function loadAlerts() {
    try {
      const data = await fetchJson("/api/alerts");
      renderAlerts(data.alerts || []);
    } catch (err) {
      console.error("Alerts error:", err);
    }
  }

  function renderAlerts(alerts) {
    state.alerts = alerts;
    const trig = alerts.filter((a) => a.triggered).length;
    const badge = document.getElementById("alerts-trig-badge");
    badge.textContent = `${trig} TRIGGERED`;
    badge.className = trig > 0 ? "tag-red" : "tag-emerald";

    document.getElementById("alerts-list").innerHTML = alerts.map((a) => `
      <div class="alert-row">
        <strong class="amb">${escapeHtml(a.symbol)}</strong>
        <span>${escapeHtml(a.note)} (${escapeHtml(a.condition)} ${a.threshold})</span>
        <span class="meta-inline">Now ${a.current_value !== null ? a.current_value : "--"}</span>
        <span class="${a.triggered ? "tag-red" : "tag-emerald"}">${escapeHtml(a.status)}</span>
        <button type="button" class="btn-del-alrt" data-del="${escapeHtml(a.id)}" aria-label="Delete alert">DEL</button>
      </div>
    `).join("");

    for (const btn of document.querySelectorAll(".btn-del-alrt[data-del]")) {
      btn.addEventListener("click", async () => {
        await fetchJson(`/api/alerts/${encodeURIComponent(btn.dataset.del)}`, { method: "DELETE" });
        loadAlerts();
      });
    }
  }

  document.getElementById("alert-create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      symbol: document.getElementById("alrt-sym").value.trim().toUpperCase(),
      condition: document.getElementById("alrt-cond").value,
      threshold: parseFloat(document.getElementById("alrt-val").value),
      note: document.getElementById("alrt-note").value.trim(),
    };
    const res = await fetchJson("/api/alerts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    document.getElementById("alrt-note").value = "";
    renderAlerts(res.alerts || []);
  });

  function renderBundle(b) {
    const q = b.quote;
    document.getElementById("active-security-pill").textContent = `${b.symbol} / ${q.exchange.toUpperCase()}`;

    const modeBadge = document.getElementById("feed-mode-badge");
    const isLive = b.source_mode === "live";
    if (b.source_mode === "mixed") {
      modeBadge.innerHTML = `<span class="live-dot" aria-hidden="true"></span>LIVE + SNAPSHOT`;
    } else {
      modeBadge.innerHTML = `<span class="live-dot" aria-hidden="true"></span>${isLive ? "LIVE FEED" : "SNAPSHOT"}`;
    }
    modeBadge.classList.toggle("offline", !isLive);

    document.getElementById("chart-title").textContent = `${b.symbol} / ${q.name}`;
    document.getElementById("chart-price-badge").textContent =
      `$${Number(q.price).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    const chgEl = document.getElementById("chart-chg-badge");
    const pct = Number(q.change_pct || 0);
    chgEl.textContent = `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`;
    chgEl.className = `delta-pill ${pct >= 0 ? "pos" : "neg"}`;

    const mc = b.monte_carlo;
    const vp = b.volume_profile;
    const pkt = b.agent_packet;
    document.getElementById("mc-summary-strip").innerHTML = `
      <div class="metric-cell"><span class="metric-k">30D MC P05</span><span class="metric-v neg">$${mc.p5_terminal_price.toFixed(2)}</span></div>
      <div class="metric-cell"><span class="metric-k">30D MC MEDIAN</span><span class="metric-v amb">$${mc.median_terminal_price.toFixed(2)}</span></div>
      <div class="metric-cell"><span class="metric-k">30D MC P95</span><span class="metric-v pos">$${mc.p95_terminal_price.toFixed(2)}</span></div>
      <div class="metric-cell"><span class="metric-k">VPVR POC</span><span class="metric-v" style="color:#FF5A1F">$${vp?.poc_price != null ? vp.poc_price.toFixed(2) : "--"}</span></div>
      <div class="metric-cell"><span class="metric-k">CONVICTION</span><span class="metric-v">${pkt ? `${pkt.conviction_score}/5 ${pkt.action_bias.replace("_BIAS", "")}` : "--"}</span></div>
      <div class="metric-cell"><span class="metric-k">STUDENT-T DF / VOL</span><span class="metric-v">${mc.calibrated_student_t_df.toFixed(1)} / ${b.risk.annualized_vol_pct.toFixed(1)}%</span></div>
    `;

    drawPriceCanvas();
    renderDcfQuadrant(b);
    renderRiskQuadrant(b);
    renderFullDcfPanel(b);
    renderAgentPacket(pkt);

    document.getElementById("pine-title").textContent = `TradingView Pine Script v6 Overlay / ${b.symbol}`;
    document.getElementById("pine-code").textContent = b.pinescript_v6;
    if (b.pinescript_validation) {
      const pv = document.getElementById("pine-valid-badge");
      pv.textContent = b.pinescript_validation.valid
        ? `STATIC CHECKS PASSED (${b.pinescript_validation.line_count} LINES)`
        : "STATIC CHECK WARNING";
      pv.className = b.pinescript_validation.valid ? "tag-emerald" : "tag-red";
    }

    const hasDcf = Boolean(b.dcf);
    document.getElementById("btn-export-xlsx-2").disabled = !hasDcf;
    if (!hasDcf) document.getElementById("sec-cik-label").textContent = "";
    const btnX = document.getElementById("btn-export-xlsx");
    btnX.disabled = !hasDcf;
    btnX.style.opacity = hasDcf ? "1" : "0.4";
  }

  function renderDcfQuadrant(b) {
    const body = document.getElementById("dcf-quad-body");
    const badge = document.getElementById("dcf-verdict-badge");
    const revEl = document.getElementById("dcf-reverse-readout");
    const titleEl = document.getElementById("dcf-quad-title");

    if (b.dcf) {
      const d = b.dcf;
      const sc = d.scenarios;
      titleEl.textContent = `SEC EDGAR XBRL Valuation (${b.symbol})`;
      badge.textContent = d.valuation_verdict;
      badge.className = d.upside_base_pct >= 0 ? "tag-emerald" : "tag-amber";
      revEl.textContent = `Reverse-DCF 5Y CAGR ${d.reverse_dcf_implied_cagr_pct.toFixed(1)}%`;

      const lo = Math.min(sc.bear.implied_share_price, d.current_price) * 0.90;
      const hi = Math.max(sc.bull.implied_share_price, d.current_price) * 1.08;
      const posPct = (v) => Math.max(2, Math.min(98, ((v - lo) / Math.max(1, hi - lo)) * 100));
      const bearX = posPct(sc.bear.implied_share_price);
      const bullX = posPct(sc.bull.implied_share_price);
      const spotX = posPct(d.current_price);

      body.innerHTML = `
        <div class="kpi-grid-4">
          <div class="kpi-box"><span class="k">BEAR VALUE</span><span class="v neg">$${sc.bear.implied_share_price.toFixed(2)}</span></div>
          <div class="kpi-box"><span class="k">BASE DCF</span><span class="v ${d.upside_base_pct >= 0 ? "pos" : "neg"}">$${sc.base.implied_share_price.toFixed(2)} (${d.upside_base_pct >= 0 ? "+" : ""}${d.upside_base_pct.toFixed(1)}%)</span></div>
          <div class="kpi-box"><span class="k">BULL VALUE</span><span class="v pos">$${sc.bull.implied_share_price.toFixed(2)}</span></div>
          <div class="kpi-box"><span class="k">PROB-WEIGHTED</span><span class="v amb">$${d.probability_weighted_price.toFixed(2)}</span></div>
        </div>
        <div class="ff-wrap">
          <div class="ff-head">
            <span>VALUATION FOOTBALL FIELD (BEAR / BASE / BULL)</span>
            <span style="color:#EFECE6">SPOT $${d.current_price.toFixed(2)}</span>
          </div>
          <div class="ff-track">
            <div class="ff-range" style="left:${bearX.toFixed(1)}%;width:${Math.max(4, bullX - bearX).toFixed(1)}%"></div>
            <div class="ff-pin" style="left:${spotX.toFixed(1)}%" title="Spot $${d.current_price.toFixed(2)}"></div>
          </div>
          <div class="ff-labels">
            <span class="neg">Bear $${sc.bear.implied_share_price.toFixed(2)}</span>
            <span class="amb">Base $${sc.base.implied_share_price.toFixed(2)} (WACC ${d.inputs.wacc_pct.toFixed(2)}%)</span>
            <span class="pos">Bull $${sc.bull.implied_share_price.toFixed(2)}</span>
          </div>
        </div>
        <div class="kpi-grid-4">
          <div class="kpi-box"><span class="k">AUDITED FCF</span><span class="v">$${d.inputs.latest_fcf_b.toFixed(1)}B</span></div>
          <div class="kpi-box"><span class="k">NET CASH</span><span class="v">$${(d.inputs.cash_b - d.inputs.debt_b).toFixed(1)}B</span></div>
          <div class="kpi-box"><span class="k">BASE 5Y CAGR</span><span class="v">${d.inputs.base_growth_pct.toFixed(1)}%</span></div>
          <div class="kpi-box"><span class="k">MKT IMPLIED CAGR</span><span class="v amb">${d.reverse_dcf_implied_cagr_pct.toFixed(1)}%</span></div>
        </div>
      `;
    } else if (b.orderbook) {
      const ob = b.orderbook;
      titleEl.textContent = `L2 Crypto Orderbook Microstructure (${b.symbol})`;
      badge.textContent = ob.depth_imbalance >= 0 ? "BID-HEAVY BOOK" : "ASK-HEAVY BOOK";
      badge.className = ob.depth_imbalance >= 0 ? "tag-emerald" : "tag-red";
      revEl.textContent = `Spread ${ob.spread_bps.toFixed(2)} bps`;
      const bidShare = Math.round((ob.bid_depth_15_usd / Math.max(1, ob.bid_depth_15_usd + ob.ask_depth_15_usd)) * 100);
      body.innerHTML = `
        <div class="kpi-grid-4">
          <div class="kpi-box"><span class="k">BEST BID</span><span class="v pos">$${ob.best_bid.toLocaleString()}</span></div>
          <div class="kpi-box"><span class="k">BEST ASK</span><span class="v neg">$${ob.best_ask.toLocaleString()}</span></div>
          <div class="kpi-box"><span class="k">MICROPRICE</span><span class="v amb">$${ob.microprice.toLocaleString()}</span></div>
          <div class="kpi-box"><span class="k">IMBALANCE</span><span class="v">${(ob.depth_imbalance * 100).toFixed(1)}%</span></div>
        </div>
        <div class="ff-wrap">
          <div class="ff-head"><span>15-LEVEL LIQUIDITY BALANCE (BID ${bidShare}% / ASK ${100 - bidShare}%)</span><span>$100K SLIP ${ob.slippage_buy_100k_bps.toFixed(2)} bps</span></div>
          <div class="wst-bar" style="height:10px;margin:2px 0 0"><div class="wst-ow" style="width:${bidShare}%"></div><div class="wst-uw" style="width:${100 - bidShare}%"></div></div>
        </div>
        <div class="kpi-grid-4">
          <div class="kpi-box"><span class="k">BID DEPTH (15L)</span><span class="v">$${(ob.bid_depth_15_usd / 1e6).toFixed(2)}M</span></div>
          <div class="kpi-box"><span class="k">ASK DEPTH (15L)</span><span class="v">$${(ob.ask_depth_15_usd / 1e6).toFixed(2)}M</span></div>
          <div class="kpi-box"><span class="k">BIG BID WALL</span><span class="v pos">$${ob.largest_bid_wall.price.toLocaleString()}</span></div>
          <div class="kpi-box"><span class="k">BIG ASK WALL</span><span class="v neg">$${ob.largest_ask_wall.price.toLocaleString()}</span></div>
        </div>
      `;
    } else {
      titleEl.textContent = `ETF / Index Structure (${b.symbol})`;
      badge.textContent = b.structure.trend_bias;
      badge.className = "tag-slate";
      revEl.textContent = `Support $${b.structure.support_zone.toFixed(2)} / Res $${b.structure.resistance_zone.toFixed(2)}`;
      body.innerHTML = `<div class="meta-inline">Macro ETF/Index instruments are valued via real rates, yield curve regime, and fat-tail volatility metrics. Switch to NVDA, AAPL, MSFT, GOOGL, AMZN, META, or TSLA for audited SEC EDGAR XBRL DCF.</div>`;
    }
  }

  function renderRiskQuadrant(b) {
    const r = b.risk;
    document.getElementById("risk-regime-badge").textContent = `${r.regime} (H=${r.hurst_exponent.toFixed(2)})`;
    document.getElementById("forensic-score-badge").textContent = b.forensic
      ? `SEC Quality ${b.forensic.quality_score_100}/100`
      : `DSR(20) ${(r.deflated_sharpe_prob * 100).toFixed(1)}%`;

    let html = `
      <div class="kpi-grid-4">
        <div class="kpi-box"><span class="k">SHARPE / SORTINO</span><span class="v ${r.sharpe_ratio >= 0.5 ? "pos" : "amb"}">${r.sharpe_ratio.toFixed(2)} / ${r.sortino_ratio.toFixed(2)}</span></div>
        <div class="kpi-box"><span class="k">95% CF-VaR (1D)</span><span class="v neg">${r.cornish_fisher_var_95_pct.toFixed(2)}%</span></div>
        <div class="kpi-box"><span class="k">MAX DRAWDOWN</span><span class="v neg">${r.max_drawdown_pct.toFixed(1)}%</span></div>
        <div class="kpi-box"><span class="k">QTR-KELLY CAP</span><span class="v amb">${r.quarter_kelly_size_pct.toFixed(2)}%</span></div>
      </div>
    `;

    if (b.forensic && b.forensic.flags) {
      html += `<div class="flag-list">` +
        b.forensic.flags.map((f) =>
          `<div class="flag-row ${escapeHtml(f.severity)}"><strong class="${f.severity === "PASS" ? "pos" : f.severity === "WATCH" ? "amb" : "neg"}">${escapeHtml(f.severity)}</strong><span>${escapeHtml(f.detail)}</span></div>`
        ).join("") +
        `</div>`;
    }

    if (b.sec && b.sec.recent_filings && b.sec.recent_filings.length) {
      html += `<div class="filing-links">` +
        b.sec.recent_filings.slice(0, 5).map((f) =>
          `<a class="filing-pill" href="${escapeHtml(f.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(f.form)} ${escapeHtml(f.filing_date)}</a>`
        ).join("") +
        `</div>`;
    }
    document.getElementById("risk-quad-body").innerHTML = html;
  }

  function renderFullDcfPanel(b) {
    const cardsEl = document.getElementById("dcf-scenarios-cards");
    const sensEl = document.getElementById("dcf-sensitivity-table");
    const secEl = document.getElementById("sec-history-table");
    if (!b.dcf) {
      cardsEl.innerHTML = `<div class="meta-inline" style="padding:12px">Select a US Equity (NVDA, AAPL, MSFT, GOOGL, AMZN, META, TSLA) to run audited SEC EDGAR DCF valuation.</div>`;
      sensEl.innerHTML = "";
      secEl.innerHTML = "";
      return;
    }

    const d = b.dcf;
    const slWacc = document.getElementById("sl-wacc");
    const slGrowth = document.getElementById("sl-growth");
    const slTg = document.getElementById("sl-tg");
    slWacc.value = d.inputs.wacc_pct.toFixed(2);
    slGrowth.value = d.inputs.base_growth_pct.toFixed(1);
    slTg.value = d.inputs.terminal_growth_pct.toFixed(2);
    document.getElementById("out-wacc").textContent = `${d.inputs.wacc_pct.toFixed(2)}%`;
    document.getElementById("out-growth").textContent = `${d.inputs.base_growth_pct.toFixed(1)}%`;
    document.getElementById("out-tg").textContent = `${d.inputs.terminal_growth_pct.toFixed(2)}%`;
    [slWacc, slGrowth, slTg].forEach(paintRangeTrack);

    cardsEl.innerHTML = ["bear", "base", "bull"].map((k) => {
      const s = d.scenarios[k];
      const up = ((s.implied_share_price / d.current_price) - 1) * 100;
      return `
        <div class="kpi-box">
          <span class="k">${k.toUpperCase()} CASE (g=${s.growth_rate_pct}% / WACC ${s.wacc_pct}%)</span>
          <span class="v ${up >= 0 ? "pos" : "neg"}">$${s.implied_share_price.toFixed(2)} (${up >= 0 ? "+" : ""}${up.toFixed(1)}%)</span>
          <span class="k">EV $${s.enterprise_value_b.toFixed(1)}B / Exit ${s.implied_exit_fcf_multiple.toFixed(1)}x FCF</span>
        </div>
      `;
    }).join("");

    const sens = d.sensitivity;
    let tbl = `<table class="sens-table"><thead><tr><th>WACC \\ Term g</th>`;
    for (const tg of sens.terminal_growth_axis_pct) tbl += `<th>${tg.toFixed(2)}%</th>`;
    tbl += `</tr></thead><tbody>`;
    sens.wacc_axis_pct.forEach((w, rIdx) => {
      tbl += `<tr><th>${w.toFixed(2)}%</th>`;
      sens.matrix_prices[rIdx].forEach((val, cIdx) => {
        const cls = (val >= d.current_price ? "sens-up" : "sens-dn") + (rIdx === 2 && cIdx === 2 ? " sens-center" : "");
        tbl += `<td class="${cls}">$${val.toFixed(2)}</td>`;
      });
      tbl += `</tr>`;
    });
    tbl += `</tbody></table>`;
    sensEl.innerHTML = tbl;

    if (b.sec) {
      document.getElementById("sec-cik-label").textContent = `CIK ${b.sec.cik} / ${b.sec.sic_description}`;
      const revMap = Object.fromEntries(b.sec.annual_revenue.map((x) => [x.fy, x]));
      const opMap = Object.fromEntries(b.sec.annual_operating_income.map((x) => [x.fy, x.val]));
      const niMap = Object.fromEntries(b.sec.annual_net_income.map((x) => [x.fy, x.val]));
      const yrs = Object.keys(revMap).sort();
      secEl.innerHTML = `
        <table class="data-table">
          <thead><tr><th>Fiscal Year</th><th>Period End</th><th>Revenue ($B)</th><th>Operating Income ($B)</th><th>Net Income ($B)</th><th>Op Margin</th></tr></thead>
          <tbody>
            ${yrs.map((yr) => {
              const r = revMap[yr].val;
              const op = opMap[yr] || 0;
              const ni = niMap[yr] || 0;
              const mg = r > 0 ? (op / r) * 100 : 0;
              return `<tr><td>FY ${escapeHtml(yr)}</td><td>${escapeHtml(revMap[yr].end)}</td><td>$${(r / 1e9).toFixed(2)}B</td><td>$${(op / 1e9).toFixed(2)}B</td><td>$${(ni / 1e9).toFixed(2)}B</td><td class="amb">${mg.toFixed(1)}%</td></tr>`;
            }).join("")}
          </tbody>
        </table>
      `;
    }
  }

  let dcfTimer = null;
  function onSliderChange(e) {
    ++symbolRequest;
    disableExports();
    paintRangeTrack(e.target);
    const w = parseFloat(document.getElementById("sl-wacc").value);
    const g = parseFloat(document.getElementById("sl-growth").value);
    const tg = parseFloat(document.getElementById("sl-tg").value);
    document.getElementById("out-wacc").textContent = `${w.toFixed(2)}%`;
    document.getElementById("out-growth").textContent = `${g.toFixed(1)}%`;
    document.getElementById("out-tg").textContent = `${tg.toFixed(2)}%`;
    state.wacc = w / 100;
    state.growth = g / 100;
    state.tg = tg / 100;
    clearTimeout(dcfTimer);
    dcfTimer = setTimeout(() => loadSymbol(state.symbol), 180);
  }
  for (const id of ["sl-wacc", "sl-growth", "sl-tg"]) {
    document.getElementById(id).addEventListener("input", onSliderChange);
  }

  function drawAxisTag(ctx, x, y, text, bg, fg = "#0A0A0B") {
    ctx.font = '700 10px "Geist Mono", monospace';
    const w = Math.max(54, ctx.measureText(text).width + 12);
    const h = 16;
    ctx.fillStyle = bg;
    ctx.beginPath();
    ctx.roundRect(x, y - h / 2, w, h, 2);
    ctx.fill();
    ctx.fillStyle = fg;
    ctx.fillText(text, x + 6, y + 3.5);
  }

  // Canvas 1: Candlesticks + 5-EMA Ribbon + VPVR Volume Profile + Supply/Demand Zones + 30D MC + MACD Sub-Pane
  function drawPriceCanvas(hoverX = null) {
    const b = state.bundle;
    if (!b || !b.candles || !b.candles.length) return;
    if (hoverX === null) {
      const mode = (b.sources && b.sources.candles) || b.quote.source_mode;
      document.getElementById("chart-crosshair-readout").textContent =
        mode === "live" ? "OHLCV LIVE" : "OHLCV SNAPSHOT";
    }
    const canvas = document.getElementById("price-canvas");
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 40 || rect.height < 40) return;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const W = rect.width;
    const H = rect.height;
    const padL = 12, padR = 70, padT = 24, padB = 20;
    const macdH = Math.max(46, Math.round((H - padT - padB) * 0.22));
    const plotW = W - padL - padR;
    const plotH = H - padT - padB - macdH - 8;
    const macdTop = padT + plotH + 8;

    ctx.fillStyle = "#0D0D0F";
    ctx.fillRect(0, 0, W, H);

    const candles = b.candles.slice(-95);
    const offsetIdx = b.candles.length - candles.length;
    const showRibbon = document.getElementById("chk-vwap").checked;
    const showVpvr = document.getElementById("chk-vpvr").checked;
    const showMc = document.getElementById("chk-mc").checked;
    const cone = b.monte_carlo.cone;
    const mcSteps = showMc ? (cone.p50.length - 1) : 0;
    const totalCols = candles.length + mcSteps;

    let minP = Infinity;
    let maxP = -Infinity;
    for (const c of candles) {
      if (c.low < minP) minP = c.low;
      if (c.high > maxP) maxP = c.high;
    }
    if (showMc) {
      for (const v of cone.p5) if (v < minP) minP = v;
      for (const v of cone.p95) if (v > maxP) maxP = v;
    }
    const padP = (maxP - minP) * 0.08 || 1;
    minP -= padP;
    maxP += padP;

    const xOf = (i) => padL + ((i + 0.5) / totalCols) * plotW;
    const yOf = (p) => padT + (1 - (p - minP) / (maxP - minP)) * plotH;
    const startCol = candles.length - 1;
    const xNow = xOf(startCol);

    // Supply & Demand Shaded Institutional Zones
    if (showVpvr && b.zones) {
      const sz = b.zones.supply_zone;
      const dz = b.zones.demand_zone;
      const drawZone = (lo, hi, fill, stroke, label) => {
        const yTop = Math.max(padT, yOf(hi));
        const yBot = Math.min(padT + plotH, yOf(lo));
        if (yBot - yTop < 2) return;
        ctx.fillStyle = fill;
        ctx.fillRect(padL, yTop, xNow - padL, yBot - yTop);
        ctx.strokeStyle = stroke;
        ctx.lineWidth = 1;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(padL, yTop); ctx.lineTo(xNow, yTop);
        ctx.moveTo(padL, yBot); ctx.lineTo(xNow, yBot);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = stroke;
        ctx.font = '700 8.5px "Geist Mono", monospace';
        ctx.fillText(label, padL + 6, yTop + 10);
      };
      drawZone(sz.low, sz.high, "rgba(238, 93, 82, 0.11)", "rgba(238, 93, 82, 0.55)", "SUPPLY ZONE");
      drawZone(dz.low, dz.high, "rgba(46, 204, 143, 0.11)", "rgba(46, 204, 143, 0.55)", "DEMAND ZONE");
    }

    // Visible Range Volume Profile (VPVR) anchored to the right wall of the historical plot
    if (showVpvr && b.volume_profile?.bins?.length) {
      const vp = b.volume_profile;
      const maxBarW = Math.min(82, plotW * 0.14);
      const anchorX = xNow;
      for (const bin of vp.bins) {
        const yTop = yOf(bin.price_high);
        const yBot = yOf(bin.price_low);
        const bh = Math.max(1.5, yBot - yTop - 1);
        const bw = bin.norm_weight * maxBarW;
        if (bin.is_poc) ctx.fillStyle = "rgba(255, 90, 31, 0.48)";
        else if (bin.in_value_area) ctx.fillStyle = "rgba(229, 169, 60, 0.22)";
        else ctx.fillStyle = "rgba(239, 236, 230, 0.09)";
        ctx.fillRect(anchorX - bw, yTop, bw, bh);
      }
      // POC horizontal line
      const yPoc = yOf(vp.poc_price);
      ctx.strokeStyle = "rgba(255, 90, 31, 0.65)";
      ctx.lineWidth = 1.2;
      ctx.setLineDash([2, 2]);
      ctx.beginPath();
      ctx.moveTo(padL, yPoc);
      ctx.lineTo(anchorX, yPoc);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // Horizontal hairline coordinate grid (skip muted axis labels colliding with active right-axis tags)
    const occupiedYs = [yOf(candles[candles.length - 1].close)];
    if (showMc && mcSteps > 0) {
      occupiedYs.push(yOf(cone.p95[cone.p95.length - 1]), yOf(cone.p5[cone.p5.length - 1]));
    }
    ctx.strokeStyle = "rgba(239, 236, 230, 0.045)";
    ctx.lineWidth = 1;
    ctx.font = '10px "Geist Mono", monospace';
    ctx.fillStyle = "#7A7873";
    for (let g = 0; g <= 4; g++) {
      const y = padT + (g / 4) * plotH;
      const val = maxP - (g / 4) * (maxP - minP);
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(W - padR, y);
      ctx.stroke();
      if (occupiedYs.every((oy) => Math.abs(oy - y) > 16)) {
        ctx.fillText(val >= 1000 ? val.toFixed(0) : val.toFixed(2), W - padR + 7, y + 3);
      }
    }

    // 5-EMA Trend Ribbon fill (EMA8 vs EMA55) + VWAP20
    if (showRibbon && b.overlays.ema8 && b.overlays.ema55) {
      const e8 = b.overlays.ema8;
      const e21 = b.overlays.ema21;
      const e55 = b.overlays.ema55;
      ctx.fillStyle = "rgba(229, 169, 60, 0.09)";
      ctx.beginPath();
      for (let i = 0; i < candles.length; i++) {
        const x = xOf(i), y = yOf(e8[offsetIdx + i]);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      for (let i = candles.length - 1; i >= 0; i--) {
        ctx.lineTo(xOf(i), yOf(e55[offsetIdx + i]));
      }
      ctx.closePath();
      ctx.fill();

      const drawLine = (series, color, width = 1.2) => {
        ctx.strokeStyle = color;
        ctx.lineWidth = width;
        ctx.beginPath();
        let started = false;
        for (let i = 0; i < candles.length; i++) {
          const v = series[offsetIdx + i];
          if (v === null || v === undefined) continue;
          const x = xOf(i), y = yOf(v);
          if (!started) { ctx.moveTo(x, y); started = true; } else { ctx.lineTo(x, y); }
        }
        ctx.stroke();
      };
      drawLine(e8, "#E5A93C", 1.3);
      drawLine(e21, "rgba(229, 169, 60, 0.55)", 1.0);
      drawLine(e55, "rgba(160, 158, 153, 0.55)", 1.0);
      drawLine(b.overlays.vwap20, "rgba(239, 236, 230, 0.72)", 1.1);
    }

    // Candlesticks
    const stepW = plotW / totalCols;
    const bodyW = Math.max(2.2, stepW * 0.60);
    for (let i = 0; i < candles.length; i++) {
      const c = candles[i];
      const x = xOf(i);
      const up = c.close >= c.open;
      const col = up ? "#2ECC8F" : "#EE5D52";
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.moveTo(x, yOf(c.high));
      ctx.lineTo(x, yOf(c.low));
      ctx.stroke();
      const y1 = yOf(c.open), y2 = yOf(c.close);
      ctx.fillRect(x - bodyW / 2, Math.min(y1, y2), bodyW, Math.max(1.5, Math.abs(y2 - y1)));
    }

    // 30D Student-t Monte Carlo Cone
    if (showMc && mcSteps > 0) {
      ctx.fillStyle = "rgba(229, 169, 60, 0.03)";
      ctx.fillRect(xNow, padT, W - padR - xNow, plotH);

      const fillBand = (upper, lower, fill) => {
        ctx.fillStyle = fill;
        ctx.beginPath();
        for (let k = 0; k < upper.length; k++) {
          const x = xOf(startCol + k), y = yOf(upper[k]);
          if (k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        for (let k = lower.length - 1; k >= 0; k--) ctx.lineTo(xOf(startCol + k), yOf(lower[k]));
        ctx.closePath();
        ctx.fill();
      };
      const outerGrad = ctx.createLinearGradient(xNow, 0, W - padR, 0);
      outerGrad.addColorStop(0, "rgba(229, 169, 60, 0.17)");
      outerGrad.addColorStop(1, "rgba(229, 169, 60, 0.06)");
      fillBand(cone.p95, cone.p5, outerGrad);
      fillBand(cone.p75, cone.p25, "rgba(229, 169, 60, 0.18)");

      ctx.strokeStyle = "#E5A93C";
      ctx.lineWidth = 1.8;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      for (let k = 0; k < cone.p50.length; k++) {
        const x = xOf(startCol + k), y = yOf(cone.p50[k]);
        if (k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.strokeStyle = "rgba(239, 236, 230, 0.25)";
      ctx.lineWidth = 1;
      ctx.setLineDash([2, 3]);
      ctx.beginPath(); ctx.moveTo(xNow, padT); ctx.lineTo(xNow, padT + plotH); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#E5A93C";
      ctx.font = '700 9px "Geist Mono", monospace';
      ctx.fillText("TODAY | +30D CONE", xNow + 5, padT + 10);

      drawAxisTag(ctx, W - padR + 4, yOf(cone.p95[cone.p95.length - 1]), cone.p95[cone.p95.length - 1].toFixed(1), "rgba(46,204,143,0.20)", "#2ECC8F");
      drawAxisTag(ctx, W - padR + 4, yOf(cone.p5[cone.p5.length - 1]), cone.p5[cone.p5.length - 1].toFixed(1), "rgba(238,93,82,0.20)", "#EE5D52");
    }

    // Spot horizontal rule + Vermilion tag
    const lastC = candles[candles.length - 1];
    const spotY = yOf(lastC.close);
    ctx.strokeStyle = "rgba(255, 90, 31, 0.45)";
    ctx.lineWidth = 1;
    ctx.setLineDash([2, 3]);
    ctx.beginPath(); ctx.moveTo(padL, spotY); ctx.lineTo(W - padR, spotY); ctx.stroke();
    ctx.setLineDash([]);
    drawAxisTag(ctx, W - padR + 4, spotY, lastC.close >= 1000 ? lastC.close.toFixed(0) : lastC.close.toFixed(2), "#FF5A1F", "#0A0A0B");

    // Lower MACD (12, 26, 9) Momentum Sub-Pane
    ctx.strokeStyle = "#232428";
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(padL, macdTop - 4); ctx.lineTo(W - padR, macdTop - 4); ctx.stroke();

    if (b.overlays.macd_hist) {
      const mLine = b.overlays.macd.slice(offsetIdx);
      const mSig = b.overlays.macd_signal.slice(offsetIdx);
      const mHist = b.overlays.macd_hist.slice(offsetIdx);
      const maxM = Math.max(0.01, ...mLine.map(Math.abs), ...mSig.map(Math.abs), ...mHist.map(Math.abs));
      const yM = (v) => macdTop + macdH / 2 - (v / maxM) * (macdH * 0.44);
      const yZero = macdTop + macdH / 2;

      ctx.strokeStyle = "rgba(239, 236, 230, 0.08)";
      ctx.beginPath(); ctx.moveTo(padL, yZero); ctx.lineTo(xNow, yZero); ctx.stroke();

      for (let i = 0; i < candles.length; i++) {
        const hv = mHist[i] || 0;
        const yv = yM(hv);
        ctx.fillStyle = hv >= 0 ? "rgba(46, 204, 143, 0.50)" : "rgba(238, 93, 82, 0.50)";
        ctx.fillRect(xOf(i) - bodyW / 2, Math.min(yZero, yv), bodyW, Math.max(1, Math.abs(yv - yZero)));
      }
      const drawM = (arr, col) => {
        ctx.strokeStyle = col;
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        arr.forEach((v, i) => i === 0 ? ctx.moveTo(xOf(i), yM(v)) : ctx.lineTo(xOf(i), yM(v)));
        ctx.stroke();
      };
      drawM(mLine, "#E5A93C");
      drawM(mSig, "#8A8884");
      ctx.fillStyle = "#7A7873";
      ctx.font = '700 9px "Geist Mono", monospace';
      ctx.fillText("MACD (12,26,9)", padL + 4, macdTop + 9);
    }

    // Top-left OHLCV HUD
    const activeIdx = hoverX !== null && hoverX >= padL && hoverX <= W - padR
      ? Math.min(candles.length - 1, Math.max(0, Math.floor(((hoverX - padL) / plotW) * totalCols)))
      : candles.length - 1;
    const hc = candles[activeIdx];
    ctx.font = '10px "Geist Mono", monospace';
    ctx.fillStyle = "#A09E99";
    const hudStr = `${hc.date}   O ${hc.open.toFixed(2)}   H ${hc.high.toFixed(2)}   L ${hc.low.toFixed(2)}   C ${hc.close.toFixed(2)}` +
      (b.volume_profile?.poc_price != null ? `   POC ${b.volume_profile.poc_price.toFixed(2)}` : "");
    ctx.fillText(hudStr, padL + 2, 15);

    ctx.fillStyle = "#7A7873";
    ctx.font = '9.5px "Geist Mono", monospace';
    for (const idx of [0, Math.floor(candles.length / 2), candles.length - 1]) {
      if (candles[idx]) ctx.fillText(candles[idx].date.slice(5), xOf(idx) - 14, H - 5);
    }

    if (hoverX !== null && hoverX >= padL && hoverX <= W - padR) {
      const cx = xOf(activeIdx);
      ctx.strokeStyle = "rgba(255, 90, 31, 0.55)";
      ctx.setLineDash([2, 2]);
      ctx.beginPath(); ctx.moveTo(cx, padT); ctx.lineTo(cx, padT + plotH); ctx.stroke();
      ctx.setLineDash([]);
      document.getElementById("chart-crosshair-readout").textContent = `${hc.date} C $${hc.close.toFixed(2)}`;
    }
  }

  document.getElementById("price-canvas").addEventListener("mousemove", (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    drawPriceCanvas(e.clientX - r.left);
  });
  document.getElementById("price-canvas").addEventListener("mouseleave", () => drawPriceCanvas(null));
  document.getElementById("chk-vwap").addEventListener("change", () => drawPriceCanvas(null));
  document.getElementById("chk-vpvr").addEventListener("change", () => drawPriceCanvas(null));
  document.getElementById("chk-mc").addEventListener("change", () => drawPriceCanvas(null));

  // Canvas 2: US Treasury Yield Curve
  function drawYieldCanvas() {
    const yc = state.yieldCurve;
    if (!yc || !yc.curve || !yc.curve.length) return;
    const canvas = document.getElementById("yield-canvas");
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 40 || rect.height < 40) return;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const W = rect.width, H = rect.height;
    const padL = 44, padR = 16, padT = 18, padB = 22;
    const plotW = W - padL - padR, plotH = H - padT - padB;

    ctx.fillStyle = "#0D0D0F";
    ctx.fillRect(0, 0, W, H);

    const allY = [...yc.curve.map((p) => p.yield_pct), ...(yc.comparison_curve || []).map((p) => p.yield_pct)];
    const minY = Math.floor((Math.min(...allY) - 0.25) * 4) / 4;
    const maxY = Math.ceil((Math.max(...allY) + 0.25) * 4) / 4;

    const xOf = (idx) => padL + (idx / Math.max(1, yc.curve.length - 1)) * plotW;
    const yOf = (val) => padT + (1 - (val - minY) / Math.max(0.25, maxY - minY)) * plotH;

    ctx.strokeStyle = "rgba(239, 236, 230, 0.05)";
    ctx.font = '10px "Geist Mono", monospace';
    ctx.fillStyle = "#7A7873";
    for (let g = 0; g <= 4; g++) {
      const y = padT + (g / 4) * plotH;
      const val = maxY - (g / 4) * (maxY - minY);
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
      ctx.fillText(val.toFixed(2) + "%", 5, y + 3);
    }

    if (yc.comparison_curve && yc.comparison_curve.length === yc.curve.length) {
      ctx.strokeStyle = "#5E5D59";
      ctx.lineWidth = 1.4;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      yc.comparison_curve.forEach((pt, i) => i === 0 ? ctx.moveTo(xOf(i), yOf(pt.yield_pct)) : ctx.lineTo(xOf(i), yOf(pt.yield_pct)));
      ctx.stroke();
      ctx.setLineDash([]);
    }

    const areaGrad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
    areaGrad.addColorStop(0, "rgba(229, 169, 60, 0.20)");
    areaGrad.addColorStop(1, "rgba(229, 169, 60, 0.00)");
    ctx.fillStyle = areaGrad;
    ctx.beginPath();
    yc.curve.forEach((pt, i) => i === 0 ? ctx.moveTo(xOf(i), yOf(pt.yield_pct)) : ctx.lineTo(xOf(i), yOf(pt.yield_pct)));
    ctx.lineTo(xOf(yc.curve.length - 1), padT + plotH);
    ctx.lineTo(xOf(0), padT + plotH);
    ctx.closePath();
    ctx.fill();

    ctx.strokeStyle = "#E5A93C";
    ctx.lineWidth = 2.0;
    ctx.beginPath();
    yc.curve.forEach((pt, i) => i === 0 ? ctx.moveTo(xOf(i), yOf(pt.yield_pct)) : ctx.lineTo(xOf(i), yOf(pt.yield_pct)));
    ctx.stroke();

    yc.curve.forEach((pt, i) => {
      const x = xOf(i), y = yOf(pt.yield_pct);
      const keyNode = pt.tenor === "2 Yr" || pt.tenor === "10 Yr";
      ctx.fillStyle = keyNode ? "#FF5A1F" : "#E5A93C";
      ctx.beginPath();
      ctx.arc(x, y, keyNode ? 3.4 : 2.2, 0, Math.PI * 2);
      ctx.fill();
      if (keyNode) {
        ctx.fillStyle = "#EFECE6";
        ctx.font = '700 9.5px "Geist Mono", monospace';
        const lx = pt.tenor === "10 Yr" ? x - 26 : x - 14;
        ctx.fillText(`${pt.yield_pct.toFixed(2)}%`, lx, y - 10);
      }
      if (i % 2 === 0 || i === yc.curve.length - 1) {
        ctx.fillStyle = "#7A7873";
        ctx.font = '10px "Geist Mono", monospace';
        ctx.fillText(pt.tenor.replace(" ", ""), x - 9, H - 6);
      }
    });
  }

  // Sortable Screener Table (Modern Web Guidance)
  const screenerTable = document.getElementById("screener-table");
  const screenerTbody = document.getElementById("screener-tbody");
  const screenerStatus = document.getElementById("screener-status");
  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

  function sortScreenerBy(button) {
    const th = button.closest("th");
    const dir = th.getAttribute("aria-sort") === "ascending" ? "descending" : "ascending";
    for (const h of screenerTable.tHead.rows[0].cells) h.removeAttribute("aria-sort");
    th.setAttribute("aria-sort", dir);

    const idx = th.cellIndex;
    const type = th.dataset.type;
    const factor = dir === "ascending" ? 1 : -1;
    const rows = [...screenerTbody.rows];
    rows.sort((a, b) => {
      const va = a.cells[idx].dataset.value ?? a.cells[idx].textContent.trim();
      const vb = b.cells[idx].dataset.value ?? b.cells[idx].textContent.trim();
      return factor * (type === "number" ? Number(va) - Number(vb) : collator.compare(va, vb));
    });
    for (const row of rows) {
      if (typeof screenerTbody.moveBefore === "function") screenerTbody.moveBefore(row, null);
      else screenerTbody.appendChild(row);
    }
    screenerStatus.textContent = `Sorted by ${button.textContent.trim()}, ${dir}, ${rows.length} rows`;
  }

  screenerTable.addEventListener("command", (e) => { if (e.command === "--sort") sortScreenerBy(e.source); });
  if (!("commandForElement" in HTMLButtonElement.prototype)) {
    for (const btn of screenerTable.tHead.querySelectorAll('button[command="--sort"]')) {
      btn.addEventListener("click", () => sortScreenerBy(btn));
    }
  }

  function renderMacroAndPolymarket(yc, poly) {
    document.getElementById("ust-regime-badge").textContent = `${yc.curve_regime} (${yc.as_of_date})`;
    document.getElementById("ust-spread-meta").textContent =
      `2Y ${yc.yield_2y.toFixed(2)}% | 10Y ${yc.yield_10y.toFixed(2)}% | 2s10s ${yc.spread_2s10s_bps >= 0 ? "+" : ""}${yc.spread_2s10s_bps}bps | RecProb ${yc.recession_prob_12m_pct}%`;
    drawYieldCanvas();

    document.getElementById("poly-mode-tag").textContent = `${poly.count} markets (${poly.source_mode})`;
    document.getElementById("poly-list").innerHTML = poly.markets.slice(0, 6).map((m) => {
      const w = Math.max(4, Math.min(100, m.yes_prob_pct));
      return `
        <div class="poly-row">
          <div class="poly-fill" style="width:${w}%"></div>
          <span class="poly-q" title="${escapeHtml(m.question)}">${escapeHtml(m.question)}</span>
          <span class="poly-prob">YES ${m.yes_prob_pct.toFixed(1)}%</span>
          <span class="poly-vol">$${(m.volume_usd / 1e6).toFixed(1)}M</span>
        </div>
      `;
    }).join("");
  }

  function renderWallStreet2027(ws) {
    document.getElementById("wst-crowded-badge").textContent = `NORMALIZED SCENARIO SAMPLE | ${ws.most_crowded_trade}`;
    const noteEl = document.getElementById("wst-source-note");
    if (noteEl && ws.source_note) noteEl.textContent = ws.source_note;
    const sp = ws.target_dispersion && ws.target_dispersion.sp500_2027;
    const gd = ws.target_dispersion && ws.target_dispersion.gold_oz_usd_2027;
    if (sp && gd) {
      document.getElementById("wst-targets-strip").innerHTML = `
        <div class="metric-cell"><span class="metric-k">S&amp;P 500 TARGET RANGE</span><span class="metric-v pos">${sp.min.toLocaleString("en-US")} - ${sp.max.toLocaleString("en-US")}</span></div>
        <div class="metric-cell"><span class="metric-k">S&amp;P 500 MEDIAN (${sp.count} BANKS)</span><span class="metric-v amb">${sp.median.toLocaleString("en-US")}</span></div>
        <div class="metric-cell"><span class="metric-k">GOLD 2027 TARGETS</span><span class="metric-v amb">$${gd.min.toLocaleString("en-US")} - $${gd.max.toLocaleString("en-US")}/oz</span></div>
        <div class="metric-cell"><span class="metric-k">LINKED 2027 REPORTS</span><span class="metric-v pos">${ws.bank_count} SOURCE LINKS (VERIFY STANCES)</span></div>
      `;
    }

    document.getElementById("wst-matrix-bars").innerHTML = ws.matrix.map((m) => `
      <div class="wst-card">
        <div style="display:flex;justify-content:space-between;font-family:var(--mono);font-size:11px;font-weight:700">
          <span>${escapeHtml(m.asset_label)}</span>
          <span class="pos">${m.overweight_pct.toFixed(0)}% OW</span>
        </div>
        <div class="wst-bar">
          <div class="wst-ow" style="width:${m.overweight_pct}%"></div>
          <div class="wst-neu" style="width:${m.neutral_pct}%"></div>
          <div class="wst-uw" style="width:${m.underweight_pct}%"></div>
        </div>
        <div class="meta-inline">OW ${m.overweight_count} / NEU ${m.neutral_count} / UW ${m.underweight_count} (${escapeHtml(m.consensus_label)})</div>
      </div>
    `).join("");

    document.getElementById("wst-banks-wrap").innerHTML = `
      <table class="data-table">
        <thead><tr><th>Institution</th><th>2027 Outlook Report</th><th>US Eq</th><th>Ex-US</th><th>UST</th><th>Gold</th><th>AI</th><th>Source</th><th>Flagship 2027 Theme</th></tr></thead>
        <tbody>
          ${ws.banks.map((b) => {
            const pill = (v) => `<span class="${v === "Overweight" ? "pos" : v === "Underweight" ? "neg" : "meta-inline"}">${v === "Overweight" ? "OW" : v === "Underweight" ? "UW" : "NEU"}</span>`;
            return `<tr>
              <td><strong>${escapeHtml(b.bank)}</strong></td>
              <td style="white-space:normal;max-width:220px">${escapeHtml(b.report_title)}</td>
              <td>${pill(b.stances.equities_us)}</td>
              <td>${pill(b.stances.equities_ex_us)}</td>
              <td>${pill(b.stances.duration_ust)}</td>
              <td>${pill(b.stances.gold_commodities)}</td>
              <td>${pill(b.stances.ai_infrastructure)}</td>
              <td><a class="source-link" href="${escapeHtml(b.source_url)}" target="_blank" rel="noopener noreferrer">LINK ↗</a></td>
              <td style="white-space:normal;max-width:300px">${escapeHtml(b.flagship_trade)}</td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>
    `;
  }

  function renderScreener(rows) {
    document.getElementById("screener-count-badge").textContent = `${rows.length} instruments`;
    const tape = document.getElementById("ticker-tape");
    tape.innerHTML = rows.slice(0, 7).map((r) => `
      <span class="tape-item" data-sym="${escapeHtml(r.symbol)}">
        <span class="tape-sym">${escapeHtml(r.symbol)}</span>
        <span>$${r.price.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
        <span class="${r.change_pct >= 0 ? "pos" : "neg"}">${r.change_pct >= 0 ? "+" : ""}${r.change_pct.toFixed(2)}%</span>
      </span>
    `).join("");
    for (const item of tape.querySelectorAll(".tape-item")) {
      item.addEventListener("click", () => {
        state.wacc = null;
        state.growth = null;
        loadSymbol(item.dataset.sym);
      });
    }

    screenerTbody.innerHTML = "";
    for (const r of rows) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <th scope="row" data-value="${escapeHtml(r.symbol)}"><strong class="amb">${escapeHtml(r.symbol)}</strong></th>
        <td data-value="${escapeHtml(r.asset_class)}">${escapeHtml(r.asset_class)}</td>
        <td data-value="${r.price}">$${r.price.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
        <td data-value="${r.change_pct}" class="${r.change_pct >= 0 ? "pos" : "neg"}">${r.change_pct >= 0 ? "+" : ""}${r.change_pct.toFixed(2)}%</td>
        <td data-value="${r.return_1m_pct}" class="${r.return_1m_pct >= 0 ? "pos" : "neg"}">${r.return_1m_pct >= 0 ? "+" : ""}${r.return_1m_pct.toFixed(2)}%</td>
        <td data-value="${r.ann_vol_pct}">${r.ann_vol_pct.toFixed(1)}%</td>
        <td data-value="${r.rsi_14}">${r.rsi_14.toFixed(1)}</td>
        <td data-value="${r.sharpe}" class="${r.sharpe >= 0.5 ? "pos" : ""}">${r.sharpe.toFixed(2)}</td>
      `;
      tr.addEventListener("click", () => {
        state.wacc = null;
        state.growth = null;
        loadSymbol(r.symbol).then(() => selectTab("tab-desk"));
      });
      screenerTbody.appendChild(tr);
    }
  }

  document.getElementById("btn-copy-pine").addEventListener("click", async () => {
    const code = document.getElementById("pine-code").textContent;
    try {
      await navigator.clipboard.writeText(code);
      document.getElementById("btn-copy-pine").textContent = "COPIED";
      setTimeout(() => { document.getElementById("btn-copy-pine").textContent = "COPY PINE v6"; }, 1800);
    } catch {}
  });

  window.addEventListener("resize", () => {
    drawPriceCanvas();
    drawYieldCanvas();
    drawBacktestCanvas();
    drawFngGauge();
  });

  async function boot() {
    const [yc, poly, ws, scr, sent] = await Promise.all([
      fetchJson("/api/yield-curve"),
      fetchJson("/api/polymarket?limit=8"),
      fetchJson("/api/wallstreet-2027"),
      fetchJson("/api/screener"),
      fetchJson("/api/sentiment"),
    ]);
    state.yieldCurve = yc;
    state.polymarket = poly;
    state.wallstreet = ws;
    state.screener = scr.rows || [];
    renderMacroAndPolymarket(yc, poly);
    renderWallStreet2027(ws);
    renderScreener(state.screener);
    renderSentiment(sent);
    await loadSymbol("NVDA");
  }

  boot().catch((err) => console.error("Terminal boot error:", err));
})();
