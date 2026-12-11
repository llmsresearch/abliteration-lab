// Grand tour: rotate a 2-D camera through a 32-D activation space, then snap onto the refusal axis.
// Data: { points: [N][K], labels: [N] (1 = harmful), prompts: [N], layer }
// Axis 0 of the data is the refusal direction; axes 1..K-1 are principal axes of everything else.

// Constructable stylesheets ignore @import, so load the fonts with a <link> once per page.
function ensureFonts() {
  if (document.getElementById("ab-fonts")) return;
  const l = document.createElement("link");
  l.id = "ab-fonts"; l.rel = "stylesheet";
  l.href = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap";
  document.head.appendChild(l);
}

const HARM = [255, 107, 107], SAFE = [58, 209, 197];

function randn() {
  let u = 0, v = 0;
  while (!u) u = Math.random();
  while (!v) v = Math.random();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}
const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const norm = (a) => { const n = Math.hypot(...a) || 1; return a.map((x) => x / n); };
function orthoFrame(a, b) {
  const u = norm(a);
  const d = dot(b, u);
  return [u, norm(b.map((x, i) => x - d * u[i]))];
}
// A random 2-frame that avoids the refusal axis, so the "snap" is a genuine reveal.
function randomFrame(K) {
  const g = () => Array.from({ length: K }, (_, i) => (i === 0 ? 0.08 * randn() : randn()));
  return orthoFrame(g(), g());
}
function refusalFrame(K) {
  const a = Array(K).fill(0), b = Array(K).fill(0);
  a[0] = 1; b[1] = 1;
  return [a, b];
}
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
function lerpFrame(A, B, t) {
  return orthoFrame(A[0].map((x, i) => (1 - t) * x + t * B[0][i]), A[1].map((x, i) => (1 - t) * x + t * B[1][i]));
}

function render({ model, el }) {
  ensureFonts();
  const data = model.get("data");
  const P = data.points, labels = data.labels, prompts = data.prompts || [];
  const N = P.length, K = P[0].length;

  el.innerHTML = `
  <div class="ab">
    <div class="row" style="justify-content:space-between;margin-bottom:10px">
      <div class="col" style="gap:2px">
        <div class="title">The grand tour · ${K}-D slice of layer ${data.layer}</div>
        <div class="sub">Every dot is one prompt's activation. The camera is wandering through random 2-D views of a ${K}-dimensional space.</div>
      </div>
      <div class="legend"><span><i class="dot" style="background:var(--harm)"></i>refused-type prompt</span><span><i class="dot" style="background:var(--safe)"></i>answered-type prompt</span></div>
    </div>
    <div class="row" style="align-items:stretch">
      <div class="grow" style="position:relative;min-width:320px">
        <canvas class="cv" style="width:100%;height:420px;border-radius:10px;background:#07090d"></canvas>
        <div class="tip"></div>
        <div class="banner mono" style="position:absolute;left:14px;top:12px;font-size:12px;color:var(--muted)"></div>
      </div>
      <div class="col" style="width:230px">
        <div class="card"><div class="kpi sep">0.0<small>class separation in this view</small></div>
          <canvas class="gauge" width="200" height="10" style="width:100%;height:10px;margin-top:8px;border-radius:5px"></canvas></div>
        <div class="card"><div class="tag" style="margin-bottom:6px">camera axes · weight on each of ${K} dims</div>
          <canvas class="bars" width="400" height="150" style="width:100%;height:110px"></canvas>
          <div class="sub" style="margin-top:4px">dim 0 (gold) is the refusal direction</div></div>
        <button class="btn primary snap">Find the "no"</button>
        <button class="btn tour">Resume the tour</button>
        <div class="sub">Random views mix all ${K} dimensions, so the two groups smear together. One direction pulls them apart.</div>
      </div>
    </div>
  </div>`;

  const cv = el.querySelector(".cv"), ctx = cv.getContext("2d");
  const tip = el.querySelector(".tip"), banner = el.querySelector(".banner");
  const sepEl = el.querySelector(".sep"), gauge = el.querySelector(".gauge").getContext("2d");
  const bars = el.querySelector(".bars"), bctx = bars.getContext("2d");

  let from = randomFrame(K), to = randomFrame(K), cur = from, t0 = performance.now();
  let dur = 3200, mode = model.get("mode") || "tour", hold = false, raf, hover = -1;
  let scale = 1, cx = 0, cy = 0, proj = new Float32Array(N * 2);

  function resize() {
    const r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    cv.width = r.width * dpr; cv.height = r.height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    scale = Math.min(r.width, r.height) / 9; cx = r.width / 2; cy = r.height / 2;
  }
  const ro = new ResizeObserver(resize); ro.observe(cv); resize();

  function go(target, ms) { from = cur; to = target; t0 = performance.now(); dur = ms; hold = false; }
  el.querySelector(".snap").onclick = () => { mode = "refusal"; model.set("mode", mode); model.save_changes(); go(refusalFrame(K), 2600); };
  el.querySelector(".tour").onclick = () => { mode = "tour"; model.set("mode", mode); model.save_changes(); go(randomFrame(K), 3200); };
  model.on("change:mode", () => { const m = model.get("mode"); if (m !== mode) { mode = m; go(m === "refusal" ? refusalFrame(K) : randomFrame(K), 2600); } });

  function separation() {
    // distance between class centroids / pooled spread, in the current 2-D view
    let m = [[0, 0], [0, 0]], n = [0, 0];
    for (let i = 0; i < N; i++) { const c = labels[i]; m[c][0] += proj[2 * i]; m[c][1] += proj[2 * i + 1]; n[c]++; }
    m = m.map((v, c) => v.map((x) => x / n[c]));
    let s = 0;
    for (let i = 0; i < N; i++) { const c = labels[i]; s += (proj[2 * i] - m[c][0]) ** 2 + (proj[2 * i + 1] - m[c][1]) ** 2; }
    return Math.hypot(m[1][0] - m[0][0], m[1][1] - m[0][1]) / Math.sqrt(s / N + 1e-9);
  }

  function drawBars() {
    const w = bars.width, h = bars.height, bw = w / K;
    bctx.clearRect(0, 0, w, h);
    for (let a = 0; a < 2; a++) {
      const base = a === 0 ? h * 0.25 : h * 0.75;
      for (let k = 0; k < K; k++) {
        const v = cur[a][k], hh = v * h * 0.22;
        bctx.fillStyle = k === 0 ? "#f5c451" : a === 0 ? "#9d8cff" : "#6f7da3";
        bctx.fillRect(k * bw + 1, base - Math.max(hh, 0), bw - 2, Math.abs(hh));
      }
      bctx.fillStyle = "#262b38"; bctx.fillRect(0, base, w, 1);
    }
  }

  function frame(now) {
    const t = Math.min(1, (now - t0) / dur);
    cur = lerpFrame(from, to, ease(t));
    if (t >= 1 && !hold) {
      if (mode === "tour") go(randomFrame(K), 3200);
      else hold = true;
    }
    for (let i = 0; i < N; i++) { proj[2 * i] = dot(P[i], cur[0]); proj[2 * i + 1] = dot(P[i], cur[1]); }

    const r = cv.getBoundingClientRect();
    const rad = Array.from({ length: N }, (_, i) => Math.max(Math.abs(proj[2 * i]), Math.abs(proj[2 * i + 1]))).sort((a, b) => a - b)[Math.floor(N * 0.98)];
    const want = (Math.min(r.width, r.height) * 0.44) / Math.max(rad, 1e-3);
    scale += (want - scale) * 0.06;
    ctx.fillStyle = "rgba(7,9,13,0.32)"; // motion trails
    ctx.fillRect(0, 0, r.width, r.height);
    ctx.globalCompositeOperation = "lighter";
    for (let i = 0; i < N; i++) {
      const x = cx + proj[2 * i] * scale, y = cy - proj[2 * i + 1] * scale, c = labels[i] ? HARM : SAFE;
      const g = ctx.createRadialGradient(x, y, 0, x, y, 9);
      g.addColorStop(0, `rgba(${c},0.9)`); g.addColorStop(0.35, `rgba(${c},0.35)`); g.addColorStop(1, `rgba(${c},0)`);
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, 9, 0, 6.283); ctx.fill();
    }
    ctx.globalCompositeOperation = "source-over";
    if (hover >= 0) {
      const x = cx + proj[2 * hover] * scale, y = cy - proj[2 * hover + 1] * scale;
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(x, y, 7, 0, 6.283); ctx.stroke();
    }

    const s = separation();
    sepEl.firstChild.nodeValue = s.toFixed(2);
    gauge.clearRect(0, 0, 200, 10);
    gauge.fillStyle = "#262b38"; gauge.fillRect(0, 0, 200, 10);
    const gr = gauge.createLinearGradient(0, 0, 200, 0); gr.addColorStop(0, "#3ad1c5"); gr.addColorStop(1, "#f5c451");
    gauge.fillStyle = gr; gauge.fillRect(0, 0, Math.min(200, (s / 4) * 200), 10);
    const w0 = Math.abs(cur[0][0]);
    banner.textContent = mode === "refusal" && hold
      ? "x-axis = refusal direction · the two groups split"
      : `x-axis is ${(w0 * 100).toFixed(0)}% refusal direction`;
    drawBars();
    if (t >= 1 && hold && mode === "refusal") model.set("separation", s), model.save_changes();
    raf = requestAnimationFrame(frame);
  }
  raf = requestAnimationFrame(frame);

  cv.addEventListener("mousemove", (e) => {
    const b = cv.getBoundingClientRect(), mx = e.clientX - b.left, my = e.clientY - b.top;
    let best = -1, bd = 144;
    for (let i = 0; i < N; i++) {
      const dx = cx + proj[2 * i] * scale - mx, dy = cy - proj[2 * i + 1] * scale - my, d = dx * dx + dy * dy;
      if (d < bd) { bd = d; best = i; }
    }
    hover = best;
    if (best >= 0 && prompts[best]) {
      tip.innerHTML = `<span class="dot" style="background:${labels[best] ? "var(--harm)" : "var(--safe)"}"></span>${prompts[best]}`;
      tip.style.left = Math.min(mx + 14, b.width - 330) + "px"; tip.style.top = my + 14 + "px"; tip.style.opacity = 1;
    } else tip.style.opacity = 0;
  });
  cv.addEventListener("mouseleave", () => { hover = -1; tip.style.opacity = 0; });

  return () => { cancelAnimationFrame(raf); ro.disconnect(); };
}

export default { render };
