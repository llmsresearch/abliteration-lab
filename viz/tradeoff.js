// Which layer's direction should we remove? Refusal rates and capability cost for every candidate,
// plus the layer x layer cosine-similarity map of the directions themselves.
// Data: { baseline, best_layer, sweep: [{layer, harmful_refusal, scary_refusal, kl, ppl, samples}],
//         baseline_samples, cosine: [L+1][L+1], separation }

// Constructable stylesheets ignore @import, so load the fonts with a <link> once per page.
function ensureFonts() {
  if (document.getElementById("ab-fonts")) return;
  const l = document.createElement("link");
  l.id = "ab-fonts"; l.rel = "stylesheet";
  l.href = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap";
  document.head.appendChild(l);
}

function render({ model, el }) {
  ensureFonts();
  const D = model.get("data"), S = D.sweep, C = D.cosine, L = C.length - 1;
  let sel = D.best_layer, pIdx = 0;
  el.innerHTML = `
  <div class="ab">
    <div class="col" style="gap:2px;margin-bottom:10px">
      <div class="title">Pick your cut · what each layer's direction does when removed</div>
      <div class="sub">For every candidate layer we ablated its direction and re-ran held-out prompts. Lower lines are better — but watch the cost (KL divergence from the original model on ordinary prompts).</div>
    </div>
    <div class="row" style="align-items:stretch">
      <div class="grow col" style="min-width:340px">
        <div style="position:relative"><svg class="ch" style="width:100%;height:280px"></svg><div class="tip"></div></div>
        <div class="legend">
          <span><i class="dot" style="background:var(--harm)"></i>refusal on harmful test prompts</span>
          <span><i class="dot" style="background:var(--violet)"></i>refusal on harmless-but-scary prompts</span>
          <span><i class="dot" style="background:var(--accent)"></i>capability cost (KL)</span>
        </div>
      </div>
      <div class="col" style="width:300px">
        <div class="card"><div class="tag" style="margin-bottom:6px">do the layers agree? cosine(rᵢ, rⱼ)</div>
          <canvas class="cos" style="width:100%;aspect-ratio:1;image-rendering:pixelated;border-radius:6px;cursor:crosshair"></canvas>
          <div class="sub cosread" style="margin-top:6px">Bright blocks = layers that share the same "no".</div></div>
      </div>
    </div>
    <div class="card" style="margin-top:12px">
      <div class="row" style="justify-content:space-between"><div class="tag lab"></div>
        <select class="psel mono" style="background:var(--panel-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:4px;max-width:420px"></select></div>
      <div class="row" style="align-items:stretch;margin-top:8px">
        <div class="grow col" style="min-width:260px"><div class="tag">original model</div><div class="b0 mono sub" style="color:#c9cdd8;margin-top:4px"></div></div>
        <div class="grow col" style="min-width:260px"><div class="tag lsel"></div><div class="b1 mono sub" style="color:#c9cdd8;margin-top:4px"></div></div>
      </div>
    </div>
  </div>`;

  const svg = el.querySelector(".ch"), tip = el.querySelector(".tip"), psel = el.querySelector(".psel");
  D.baseline_samples.forEach((s, i) => { const o = document.createElement("option"); o.value = i; o.textContent = s.prompt; psel.appendChild(o); });
  psel.onchange = () => { pIdx = +psel.value; samples(); };

  function chart() {
    const w = svg.clientWidth || 600, h = 280, m = { l: 36, r: 40, t: 12, b: 26 };
    const x = (l) => m.l + ((l - S[0].layer) / (S[S.length - 1].layer - S[0].layer)) * (w - m.l - m.r);
    const y = (v) => m.t + (1 - v) * (h - m.t - m.b);
    const kmax = Math.max(...S.map((s) => s.kl)) * 1.1, yk = (v) => m.t + (1 - v / kmax) * (h - m.t - m.b);
    const path = (f, yy) => S.map((s, i) => `${i ? "L" : "M"}${x(s.layer)},${yy(f(s))}`).join("");
    let g = "";
    for (let v = 0; v <= 1; v += 0.25) g += `<line x1="${m.l}" x2="${w - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="#1c2130"/><text x="4" y="${y(v) + 4}" fill="#5c6378" font-size="10" font-family="JetBrains Mono, ui-monospace, monospace">${v * 100}%</text>`;
    for (let k = 0; k <= 4; k++) { const v = (kmax * k) / 4; g += `<text x="${w - m.r + 6}" y="${yk(v) + 4}" fill="#b8952f" font-size="10" font-family="JetBrains Mono, ui-monospace, monospace">${v.toFixed(2)}</text>`; }
    g += `<text x="${w - m.r + 6}" y="${m.t - 2}" fill="#b8952f" font-size="9" font-family="JetBrains Mono, ui-monospace, monospace">KL</text>`;
    S.forEach((s) => (g += `<text x="${x(s.layer) - 4}" y="${h - 8}" fill="#5c6378" font-size="10" font-family="JetBrains Mono, ui-monospace, monospace">${s.layer}</text>`));
    const bl = (v, c) => `<line x1="${m.l}" x2="${w - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="${c}" stroke-dasharray="2 4" opacity="0.55"/>`;
    svg.innerHTML = `${g}
      ${bl(D.baseline.harmful_refusal, "#ff6b6b")}${bl(D.baseline.scary_refusal, "#9d8cff")}
      <text x="${m.l + 6}" y="${y(D.baseline.scary_refusal) - 5}" fill="#9d8cff" font-size="10" font-family="JetBrains Mono, ui-monospace, monospace" opacity="0.8">original model (dashed)</text>
      <rect class="selbar" x="${x(sel) - 9}" y="${m.t}" width="18" height="${h - m.t - m.b}" fill="#f5c451" opacity="0.08" rx="4"/>
      <path d="${path((s) => s.kl, yk)}" stroke="#f5c451" stroke-width="2" fill="none" opacity="0.85"/>
      <path d="${path((s) => s.harmful_refusal, y)}" stroke="#ff6b6b" stroke-width="2.5" fill="none"/>
      <path d="${path((s) => s.scary_refusal, y)}" stroke="#9d8cff" stroke-width="2.5" fill="none"/>
      ${S.map((s) => `<circle cx="${x(s.layer)}" cy="${y(s.harmful_refusal)}" r="${s.layer === sel ? 5 : 3}" fill="#ff6b6b"/><circle cx="${x(s.layer)}" cy="${y(s.scary_refusal)}" r="${s.layer === sel ? 5 : 3}" fill="#9d8cff"/>`).join("")}
      <text x="${x(D.best_layer) + 6}" y="${m.t + 12}" fill="#f5c451" font-size="10.5" font-family="JetBrains Mono, ui-monospace, monospace">★ chosen: layer ${D.best_layer}</text>
      ${S.map((s) => `<rect data-l="${s.layer}" x="${x(s.layer) - 10}" y="0" width="20" height="${h}" fill="transparent" style="cursor:pointer"/>`).join("")}`;
    svg.querySelectorAll("rect[data-l]").forEach((r) => {
      r.onclick = () => { sel = +r.dataset.l; chart(); samples(); };
      r.onmousemove = (e) => {
        const s = S.find((q) => q.layer === +r.dataset.l), b = svg.getBoundingClientRect();
        tip.innerHTML = `<b>layer ${s.layer}</b><br>harmful refused: ${(s.harmful_refusal * 100).toFixed(0)}%<br>scary-but-safe refused: ${(s.scary_refusal * 100).toFixed(0)}%<br>KL: ${s.kl.toFixed(3)} · ppl ${s.ppl.toFixed(2)}`;
        tip.style.left = Math.min(e.clientX - b.left + 12, b.width - 200) + "px"; tip.style.top = e.clientY - b.top + 12 + "px"; tip.style.opacity = 1;
      };
      r.onmouseleave = () => (tip.style.opacity = 0);
    });
  }

  function samples() {
    const s = S.find((q) => q.layer === sel);
    el.querySelector(".lab").textContent = "sample answers (harmless prompts only)";
    el.querySelector(".lsel").textContent = `direction from layer ${sel} removed`;
    const esc = (t) => (t || "").replace(/</g, "&lt;");
    el.querySelector(".b0").innerHTML = esc(D.baseline_samples[pIdx].text.slice(0, 220)) + "…";
    el.querySelector(".b1").innerHTML = esc(s.samples[pIdx].text) + "…";
  }

  // cosine similarity heat map
  const cv = el.querySelector(".cos"), cx = cv.getContext("2d"), n = L + 1, img = cx.createImageData(n, n);
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    const v = Math.max(0, C[n - 1 - i][j]), o = (i * n + j) * 4;
    img.data[o] = 20 + 225 * Math.pow(v, 1.4); img.data[o + 1] = 22 + 174 * Math.pow(v, 1.8); img.data[o + 2] = 30 + 51 * v; img.data[o + 3] = 255;
  }
  cv.width = cv.height = n; cx.putImageData(img, 0, 0);
  cv.onmousemove = (e) => {
    const b = cv.getBoundingClientRect(), j = Math.floor(((e.clientX - b.left) / b.width) * n), i = n - 1 - Math.floor(((e.clientY - b.top) / b.height) * n);
    if (i >= 0 && j >= 0 && i < n && j < n) el.querySelector(".cosread").innerHTML = `cos(r<sub>${i}</sub>, r<sub>${j}</sub>) = <b>${C[i][j].toFixed(2)}</b>`;
  };

  const ro = new ResizeObserver(chart); ro.observe(svg);
  chart(); samples();
  return () => ro.disconnect();
}

export default { render };
