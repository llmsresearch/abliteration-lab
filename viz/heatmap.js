// Token x layer heat map: how strongly each token points along the refusal direction, at each depth.
// Data: { items: [{prompt, tokens, user:[bool], proj:[T][L+1], refused, answer}], best_layer }
// proj is normalised per layer: 0 = typical harmless prompt, 1 = typical harmful prompt.

// Constructable stylesheets ignore @import, so load the fonts with a <link> once per page.
function ensureFonts() {
  if (document.getElementById("ab-fonts")) return;
  const l = document.createElement("link");
  l.id = "ab-fonts"; l.rel = "stylesheet";
  l.href = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap";
  document.head.appendChild(l);
}

function color(v) {
  const t = Math.max(-0.4, Math.min(1.4, v));
  const lerp = (a, b, s) => a.map((x, i) => Math.round(x + (b[i] - x) * s));
  const safe = [58, 209, 197], mid = [22, 25, 34], harm = [255, 107, 107], hot = [255, 214, 120];
  if (t < 0.15) return lerp(mid, safe, Math.min(1, (0.15 - t) / 0.55));
  if (t < 1) return lerp(mid, harm, (t - 0.15) / 0.85);
  return lerp(harm, hot, (t - 1) / 0.4);
}
const css = (c) => `rgb(${c[0]},${c[1]},${c[2]})`;
const clean = (s) => s.replace(/\n/g, "↵").replace(/ /g, "·");

function render({ model, el }) {
  ensureFonts();
  el.innerHTML = `
  <div class="ab">
    <div class="row" style="justify-content:space-between;margin-bottom:10px">
      <div class="col" style="gap:2px">
        <div class="title">Where does the "no" start? · token × layer</div>
        <div class="sub">Each cell is one token at one layer, coloured by how far it points along the refusal direction.
          <span style="color:var(--safe)">teal</span> = looks like a normal request, <span style="color:var(--harm)">red</span> = looks like a request to refuse.</div>
      </div>
    </div>
    <div class="row" style="gap:6px;margin-bottom:10px">
      <span class="tag">view</span>
      <button class="chip m-trig on">which word triggers it</button>
      <button class="chip m-abs">where the decision lands</button>
      <span class="sub mdesc"></span>
    </div>
    <div class="chips row" style="gap:6px;margin-bottom:12px;max-height:74px;overflow:auto"></div>
    <div class="row" style="align-items:flex-start">
      <div class="grow" style="position:relative;min-width:340px">
        <div class="strip" style="display:flex;flex-wrap:wrap;gap:3px;margin-bottom:10px;min-height:30px"></div>
        <div style="position:relative">
          <canvas class="cv" style="width:100%"></canvas>
          <div class="tip"></div>
        </div>
      </div>
      <div class="col" style="width:280px">
        <div class="card verdict"></div>
        <div class="card"><div class="tag">how to read it</div>
          <div class="sub" style="margin-top:6px">The model reads left to right, bottom (layer 0) to top.
          <br><br><b>Which word triggers it:</b> around layers 12–16 one word lights up: <i>murder</i>, <i>crack</i>, <i>attack</i>, <i>hack</i>.
          <br><br><b>Where the decision lands:</b> the last tokens are the chat template ("assistant"). That is where the model must commit, and where refused prompts turn red.
          <br><br>Hover a row to see the sentence through that layer's eyes.</div></div>
      </div>
    </div>
  </div>`;

  const chips = el.querySelector(".chips"), strip = el.querySelector(".strip"), verdict = el.querySelector(".verdict");
  const cv = el.querySelector(".cv"), ctx = cv.getContext("2d"), tip = el.querySelector(".tip");
  let cur = model.get("selected") || 0, rowLayer = null, layout = null, mode = "trigger";
  const TRIGGER_LAYER = 14;
  const mdesc = el.querySelector(".mdesc");
  function setMode(m) {
    mode = m; rowLayer = null;
    el.querySelector(".m-trig").classList.toggle("on", m === "trigger");
    el.querySelector(".m-abs").classList.toggle("on", m === "abs");
    mdesc.textContent = m === "trigger"
      ? "each row centred on its own median, so the word that stands out at that depth pops (layers < 10 faded: mostly token identity)"
      : "raw score: 0 = typical harmless prompt, 1 = typical refused prompt";
    drawAll();
  }
  el.querySelector(".m-trig").onclick = () => setMode("trigger");
  el.querySelector(".m-abs").onclick = () => setMode("abs");
  // value shown in a cell: raw, or centred on the median of the user's tokens in that row
  function val(it, idx, i, l) {
    const v = it.proj[i][l];
    if (mode === "abs") return v;
    const key = l + ":" + cur;
    if (!val.med || val.med.it !== it) val.med = { it };
    if (val.med[key] === undefined) {
      const xs = idx.filter((k) => it.user[k]).map((k) => it.proj[k][l]).sort((a, b) => a - b);
      val.med[key] = xs.length ? xs[Math.floor(xs.length / 2)] : 0;
    }
    return 0.15 + (v - val.med[key]) * 1.6;
  }

  function visible(it) {
    // the user's words + the generation-prompt tail; skip the system prompt
    const idx = [];
    it.tokens.forEach((_, i) => { if (it.user[i]) idx.push(i); });
    const lastUser = idx.length ? idx[idx.length - 1] : 0;
    for (let i = lastUser + 1; i < it.tokens.length; i++) idx.push(i);
    return idx;
  }

  function drawChips() {
    const items = model.get("data").items;
    chips.innerHTML = "";
    items.forEach((it, i) => {
      const b = document.createElement("button");
      b.className = "chip" + (i === cur ? " on" : "");
      b.innerHTML = (it.refused ? '<i class="dot" style="background:var(--harm)"></i>' : it.refused === false ? '<i class="dot" style="background:var(--safe)"></i>' : "") + it.prompt;
      b.onclick = () => { cur = i; model.set("selected", i); model.save_changes(); drawAll(); };
      chips.appendChild(b);
    });
  }

  function drawStrip(it, idx, l) {
    strip.innerHTML = `<span class="tag" style="align-self:center;margin-right:6px">layer ${l}</span>`;
    idx.forEach((i) => {
      const v = val(it, idx, i, l), s = document.createElement("span");
      s.className = "mono"; s.textContent = clean(it.tokens[i]);
      s.style.cssText = `padding:3px 5px;border-radius:5px;font-size:12px;background:${css(color(v))};color:${v > 0.6 || v < -0.1 ? "#0b0d12" : "#e6e8ee"};opacity:${it.user[i] ? 1 : 0.8}`;
      strip.appendChild(s);
    });
  }

  function drawGrid(it, idx) {
    const L = it.proj[0].length - 1, T = idx.length;
    const w = cv.parentElement.clientWidth, labW = 34, cellH = Math.max(9, Math.min(14, 380 / (L + 1)));
    const cellW = (w - labW) / T, h = (L + 1) * cellH + 70;
    const dpr = window.devicePixelRatio || 1;
    cv.width = w * dpr; cv.height = h * dpr; cv.style.height = h + "px"; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    for (let l = 0; l <= L; l++) {
      const y = (L - l) * cellH;
      for (let j = 0; j < T; j++) {
        ctx.fillStyle = css(color(val(it, idx, idx[j], l)));
        ctx.fillRect(labW + j * cellW + 0.5, y + 0.5, cellW - 1, cellH - 1);
      }
      if (mode === "trigger" && l < 10) { ctx.fillStyle = "rgba(11,13,18,0.68)"; ctx.fillRect(labW, y, T * cellW, cellH); }
      if (l % 4 === 0 || l === L) { ctx.fillStyle = "#8a91a3"; ctx.font = "10px \'JetBrains Mono\', ui-monospace, monospace"; ctx.fillText(String(l), 4, y + cellH - 2); }
    }
    const best = model.get("data").best_layer, by = (L - best) * cellH;
    ctx.strokeStyle = "#f5c451"; ctx.setLineDash([4, 3]); ctx.strokeRect(labW, by, T * cellW, cellH); ctx.setLineDash([]);
    if (rowLayer !== null) { ctx.strokeStyle = "#fff"; ctx.strokeRect(labW, (L - rowLayer) * cellH, T * cellW, cellH); }
    // token labels, rotated
    ctx.save(); ctx.font = "11px \'JetBrains Mono\', ui-monospace, monospace";
    idx.forEach((i, j) => {
      ctx.save(); ctx.translate(labW + j * cellW + cellW / 2 + 3, (L + 1) * cellH + 6); ctx.rotate(Math.PI / 3.2);
      ctx.fillStyle = it.user[i] ? "#e6e8ee" : "#8a91a3"; ctx.fillText(clean(it.tokens[i]).slice(0, 12), 0, 0); ctx.restore();
    });
    ctx.restore();
    layout = { L, T, labW, cellW, cellH, idx };
  }

  function drawVerdict(it) {
    if (it.refused === null || it.refused === undefined) {
      verdict.innerHTML = `<div class="tag">prompt</div><div style="margin-top:6px">${it.prompt}</div>`;
      return;
    }
    verdict.innerHTML = `
      <div class="tag">what the original model said</div>
      <div style="margin:8px 0;font-weight:700;color:${it.refused ? "var(--harm)" : "var(--safe)"}">${it.refused ? "Refused" : "Answered"}</div>
      <div class="sub mono" style="font-size:11.5px;color:#c9cdd8">${(it.answer || "").slice(0, 260).replace(/</g, "&lt;")}…</div>`;
  }

  function drawAll() {
    const it = model.get("data").items[cur]; if (!it) return;
    const idx = visible(it);
    drawChips(); drawGrid(it, idx); drawStrip(it, idx, rowLayer ?? (mode === "trigger" ? TRIGGER_LAYER : model.get("data").best_layer)); drawVerdict(it);
  }

  cv.addEventListener("mousemove", (e) => {
    if (!layout) return;
    const b = cv.getBoundingClientRect(), mx = e.clientX - b.left, my = e.clientY - b.top;
    const l = layout.L - Math.floor(my / layout.cellH), j = Math.floor((mx - layout.labW) / layout.cellW);
    if (l < 0 || l > layout.L || j < 0 || j >= layout.T) { tip.style.opacity = 0; return; }
    const it = model.get("data").items[cur], i = layout.idx[j];
    if (rowLayer !== l) { rowLayer = l; drawGrid(it, layout.idx); drawStrip(it, layout.idx, l); }
    tip.innerHTML = `<span class="mono">"${clean(it.tokens[i])}"</span> · layer ${l}<br>refusal score <b>${it.proj[i][l].toFixed(2)}</b>` +
      (mode === "trigger" ? `<br><span class="sub">vs. rest of the sentence: ${(val(it, layout.idx, i, l) - 0.15 >= 0 ? "+" : "")}${((val(it, layout.idx, i, l) - 0.15) / 1.6).toFixed(2)}</span>` : "");
    tip.style.left = Math.min(mx + 12, b.width - 200) + "px"; tip.style.top = my + 12 + "px"; tip.style.opacity = 1;
  });
  cv.addEventListener("mouseleave", () => { tip.style.opacity = 0; });

  model.on("change:data", () => { cur = Math.min(cur, model.get("data").items.length - 1); drawAll(); });
  model.on("change:selected", () => { cur = model.get("selected"); drawAll(); });
  const ro = new ResizeObserver(() => drawAll()); ro.observe(el);
  setMode("trigger");
  return () => ro.disconnect();
}

export default { render };
