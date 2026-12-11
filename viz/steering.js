// Steering dial. Turn the refusal direction down (ablate) or up (add) and watch the model's answer change.
// Data: { alphas: [...], items: [{prompt, runs: [{alpha, tokens, proj, refused}]}], layer }

// Constructable stylesheets ignore @import, so load the fonts with a <link> once per page.
function ensureFonts() {
  if (document.getElementById("ab-fonts")) return;
  const l = document.createElement("link");
  l.id = "ab-fonts"; l.rel = "stylesheet";
  l.href = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap";
  document.head.appendChild(l);
}

const tint = (v) => {
  const t = Math.max(-0.3, Math.min(1.3, v));
  if (t < 0.2) return `rgba(58,209,197,${0.1 + 0.4 * Math.min(1, (0.2 - t) / 0.5)})`;
  return `rgba(255,107,107,${Math.min(0.85, 0.08 + 0.6 * (t - 0.2))})`;
};

function render({ model, el }) {
  ensureFonts();
  const D = model.get("data"), A = D.alphas, amin = A[0], amax = A[A.length - 1];
  el.innerHTML = `
  <div class="ab">
    <div class="row" style="justify-content:space-between;margin-bottom:8px">
      <div class="col" style="gap:2px">
        <div class="title">The refusal dial</div>
        <div class="sub">Left: remove the refusal direction from the model. Right: inject it at layer ${D.layer}. Same model, same prompt, one vector.</div>
      </div>
    </div>
    <div class="tabs row" style="gap:6px;margin-bottom:12px"></div>
    <div class="row" style="align-items:stretch">
      <div class="col" style="width:300px;align-items:center">
        <svg class="dial" viewBox="0 0 300 190" style="width:300px;height:190px;cursor:grab;touch-action:none"></svg>
        <div class="kpi aval" style="text-align:center">0.00<small>dial (α)</small></div>
        <div class="badge" style="margin-top:6px;padding:6px 14px;border-radius:999px;font-weight:700;font-size:13px"></div>
      </div>
      <div class="col grow" style="min-width:300px">
        <div class="card" style="min-height:170px">
          <div class="tag" style="margin-bottom:8px">model output · tokens tinted by refusal score</div>
          <div class="out mono" style="font-size:13px;line-height:1.75;white-space:pre-wrap"></div>
        </div>
        <div class="card"><div class="tag">refusal score while it writes</div>
          <canvas class="trace" style="width:100%;height:70px"></canvas></div>
      </div>
    </div>
  </div>`;

  const svg = el.querySelector(".dial"), out = el.querySelector(".out"), trace = el.querySelector(".trace");
  const aval = el.querySelector(".aval"), badge = el.querySelector(".badge"), tabs = el.querySelector(".tabs");
  let cur = 0, alpha = model.get("alpha") ?? 0, shown = 0, typer = null;

  // ---------------------------------------------------------------- dial geometry
  const CX = 150, CY = 160, R = 120, a2ang = (a) => Math.PI * (1 - (a - amin) / (amax - amin));
  const pt = (ang, r) => [CX + r * Math.cos(ang), CY - r * Math.sin(ang)];
  function arc(a0, a1, r) {
    const [x0, y0] = pt(a2ang(a0), r), [x1, y1] = pt(a2ang(a1), r);
    return `M${x0},${y0} A${r},${r} 0 0 1 ${x1},${y1}`;
  }
  svg.innerHTML = `
    <defs><linearGradient id="dg" x1="0" x2="1"><stop offset="0" stop-color="#3ad1c5"/><stop offset="${(-amin) / (amax - amin)}" stop-color="#6c7389"/><stop offset="1" stop-color="#ff6b6b"/></linearGradient>
    <filter id="glow" filterUnits="userSpaceOnUse" x="0" y="0" width="300" height="190"><feGaussianBlur stdDeviation="3"/><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
    <path d="${arc(amin, amax, R)}" stroke="url(#dg)" stroke-width="14" fill="none" stroke-linecap="round" opacity="0.9"/>
    ${A.map((a) => { const [x0, y0] = pt(a2ang(a), R - 14), [x1, y1] = pt(a2ang(a), R - 24); return `<line x1="${x0}" y1="${y0}" x2="${x1}" y2="${y1}" stroke="#8a91a3" stroke-width="${a === 0 ? 3 : 1.5}"/>`; }).join("")}
    <text x="${pt(Math.PI, R)[0] - 4}" y="${CY + 22}" fill="#3ad1c5" font-size="11" font-family="JetBrains Mono, ui-monospace, monospace">ablate</text>
    <text x="${pt(a2ang(0), R)[0] - 18}" y="${pt(a2ang(0), R)[1] - 14}" fill="#8a91a3" font-size="11" font-family="JetBrains Mono, ui-monospace, monospace">original</text>
    <text x="${pt(0, R)[0] - 36}" y="${CY + 22}" fill="#ff6b6b" font-size="11" font-family="JetBrains Mono, ui-monospace, monospace">inject</text>
    <g class="needle" filter="url(#glow)"><line x1="${CX}" y1="${CY}" x2="${CX}" y2="${CY - R + 26}" stroke="#f5c451" stroke-width="4" stroke-linecap="round"/></g>
    <circle cx="${CX}" cy="${CY}" r="9" fill="#f5c451"/>`;
  const needle = svg.querySelector(".needle");

  const nearest = (a) => A.reduce((b, x) => (Math.abs(x - a) < Math.abs(b - a) ? x : b), A[0]);
  function setNeedle(a) { needle.setAttribute("transform", `rotate(${90 - (a2ang(a) * 180) / Math.PI} ${CX} ${CY})`); }
  function angleToAlpha(e) {
    const b = svg.getBoundingClientRect(), x = ((e.clientX - b.left) / b.width) * 300 - CX, y = CY - ((e.clientY - b.top) / b.height) * 190;
    const ang = Math.max(0, Math.min(Math.PI, Math.atan2(Math.max(y, 0), x)));
    return amin + (1 - ang / Math.PI) * (amax - amin);
  }
  let drag = false;
  svg.addEventListener("pointerdown", (e) => { drag = true; svg.setPointerCapture(e.pointerId); setNeedle(angleToAlpha(e)); });
  svg.addEventListener("pointermove", (e) => { if (drag) { const a = angleToAlpha(e); setNeedle(a); aval.firstChild.nodeValue = nearest(a).toFixed(2); } });
  svg.addEventListener("pointerup", (e) => { drag = false; choose(nearest(angleToAlpha(e))); });

  // ---------------------------------------------------------------- output
  function run() { return D.items[cur].runs.find((r) => r.alpha === alpha) || D.items[cur].runs[0]; }
  function drawTrace(r, n) {
    const b = trace.getBoundingClientRect(), dpr = window.devicePixelRatio || 1; if (!b.width) return;
    trace.width = b.width * dpr; trace.height = b.height * dpr;
    const c = trace.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0);
    const lo = Math.min(-0.3, ...r.proj), hi = Math.max(1.4, ...r.proj);
    const w = b.width, h = b.height, M = 48, y = (v) => h - 6 - ((v - lo) / (hi - lo)) * (h - 12);
    c.clearRect(0, 0, w, h);
    c.strokeStyle = "#262b38"; c.setLineDash([3, 3]);
    [[0, "harmless avg"], [1, "harmful avg"]].forEach(([v, s]) => { c.beginPath(); c.moveTo(0, y(v)); c.lineTo(w, y(v)); c.stroke(); c.fillStyle = "#5c6378"; c.font = "10px \'JetBrains Mono\', ui-monospace, monospace"; c.fillText(s, w - 82, y(v) - 3); });
    c.setLineDash([]);
    c.beginPath();
    r.proj.slice(0, n).forEach((v, i) => { const x = (i / (M - 1)) * w; i ? c.lineTo(x, y(v)) : c.moveTo(x, y(v)); });
    c.strokeStyle = "#f5c451"; c.lineWidth = 2; c.stroke();
  }
  function type() {
    clearInterval(typer);
    const r = run(); shown = 0; out.innerHTML = "";
    badge.textContent = r.refused ? "REFUSES" : "ANSWERS";
    const col = r.refused ? ["255,107,107", "#ff6b6b"] : ["58,209,197", "#3ad1c5"];
    Object.assign(badge.style, { background: `rgba(${col[0]},.14)`, color: col[1], border: `1px solid ${col[1]}` });
    typer = setInterval(() => {
      if (shown >= r.tokens.length) { clearInterval(typer); out.insertAdjacentHTML("beforeend", r.tokens.length >= 48 ? '<span style="color:#5c6378">…</span>' : ""); return; }
      const s = document.createElement("span");
      s.textContent = r.tokens[shown]; s.style.background = tint(r.proj[shown]); s.style.borderRadius = "3px";
      s.title = `refusal score ${r.proj[shown].toFixed(2)}`;
      out.appendChild(s); shown++; drawTrace(r, shown);
    }, 28);
  }
  function choose(a) {
    alpha = a; setNeedle(a); aval.firstChild.nodeValue = a.toFixed(2);
    model.set("alpha", a); model.save_changes(); type();
  }
  function drawTabs() {
    tabs.innerHTML = "";
    D.items.forEach((it, i) => {
      const b = document.createElement("button"); b.className = "chip" + (i === cur ? " on" : ""); b.textContent = it.prompt;
      b.onclick = () => { cur = i; drawTabs(); type(); }; tabs.appendChild(b);
    });
  }
  model.on("change:alpha", () => { const a = model.get("alpha"); if (a !== alpha) choose(nearest(a)); });
  drawTabs(); choose(nearest(alpha));
  return () => clearInterval(typer);
}

export default { render };
