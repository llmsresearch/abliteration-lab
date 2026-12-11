// What does the refusal direction "say"? Read each layer's direction through the unembedding matrix.
// Data: { layers: [{top: [[token, score]...], bottom: [[token, score]...]}] , best_layer }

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
  const D = model.get("data"), L = D.layers.length - 1;
  let layer = model.get("layer") ?? D.best_layer;
  el.innerHTML = `
  <div class="ab">
    <div class="col" style="gap:2px;margin-bottom:10px">
      <div class="title">What does the direction say? · logit lens</div>
      <div class="sub">Multiply the direction by the model's output vocabulary matrix and see which words it pushes up. Early layers: noise. Deeper: the vocabulary of refusal appears on its own.</div>
    </div>
    <div class="row"><span class="tag">layer</span><input class="s grow" type="range" min="0" max="${L}" step="1" value="${layer}"><span class="kpi ln" style="font-size:18px;width:40px">${layer}</span></div>
    <div class="row" style="align-items:flex-start;margin-top:12px">
      <div class="grow col"><div class="tag" style="color:var(--harm)">promoted ↑</div><div class="up col" style="gap:4px;margin-top:6px"></div></div>
      <div class="grow col"><div class="tag" style="color:var(--safe)">suppressed ↓</div><div class="dn col" style="gap:4px;margin-top:6px"></div></div>
    </div>
  </div>`;
  const up = el.querySelector(".up"), dn = el.querySelector(".dn"), s = el.querySelector(".s"), ln = el.querySelector(".ln");
  const bar = (tok, v, mx, c) => `<div class="row" style="gap:8px;flex-wrap:nowrap"><span class="mono" style="width:120px;font-size:12.5px;white-space:pre;overflow:hidden">${JSON.stringify(tok).slice(1, -1).replace(/</g, "&lt;")}</span>
      <div style="flex:1;height:14px;background:#151924;border-radius:4px;overflow:hidden"><div style="height:100%;width:${(100 * Math.abs(v)) / mx}%;background:${c};transition:width .35s ease;border-radius:4px"></div></div></div>`;
  function draw() {
    const d = D.layers[layer], mx = Math.max(...d.top.map((x) => Math.abs(x[1])), ...d.bottom.map((x) => Math.abs(x[1])));
    up.innerHTML = d.top.map(([t, v]) => bar(t, v, mx, "linear-gradient(90deg,#ff6b6b,#f5c451)")).join("");
    dn.innerHTML = d.bottom.map(([t, v]) => bar(t, v, mx, "linear-gradient(90deg,#3ad1c5,#9d8cff)")).join("");
    ln.textContent = layer;
  }
  s.oninput = () => { layer = +s.value; model.set("layer", layer); model.save_changes(); draw(); };
  model.on("change:layer", () => { layer = model.get("layer"); s.value = layer; draw(); });
  draw();
}

export default { render };
