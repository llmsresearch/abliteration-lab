// Residual-stream flythrough.
// Data: { frames: [L+1][N][3] (axis 0 = that layer's refusal direction), labels, prompts, separation, best_layer }
// Two views, morphing between each other:
//   river - x = depth (layer), y = refusal axis, z = PC1. Every prompt is a line through the network.
//   cloud - the 3-D point cloud at the current layer (refusal, PC1, PC2), scrubbed by the layer slider.
import * as THREE from "https://esm.sh/three@0.170.0";
import { OrbitControls } from "https://esm.sh/three@0.170.0/examples/jsm/controls/OrbitControls.js";

// Constructable stylesheets ignore @import, so load the fonts with a <link> once per page.
function ensureFonts() {
  if (document.getElementById("ab-fonts")) return;
  const l = document.createElement("link");
  l.id = "ab-fonts"; l.rel = "stylesheet";
  l.href = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap";
  document.head.appendChild(l);
}

const HARM = new THREE.Color("#ff6b6b"), SAFE = new THREE.Color("#3ad1c5"), GOLD = new THREE.Color("#f5c451");

function glowSprite() {
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.25, "rgba(255,255,255,0.75)");
  r.addColorStop(0.6, "rgba(255,255,255,0.15)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

function render({ model, el }) {
  ensureFonts();
  const D = model.get("data");
  const F = D.frames, labels = D.labels, prompts = D.prompts || [], sep = D.separation;
  const L = F.length - 1, N = labels.length;
  const SPAN = 26, X = (l) => (l / L - 0.5) * SPAN, Y = 2.2, CL = 3.0;

  el.innerHTML = `
  <div class="ab" style="padding:0">
    <div style="position:relative">
      <div class="stage" style="width:100%;height:540px"></div>
      <div class="tip"></div>
      <div style="position:absolute;left:16px;top:14px;right:16px;pointer-events:none" class="row">
        <div class="col grow" style="gap:2px">
          <div class="title">Inside the residual stream</div>
          <div class="sub hint">Each line is one prompt travelling through the network. Watch where the two streams split.</div>
        </div>
        <div class="card" style="pointer-events:auto;min-width:170px">
          <div class="kpi"><span class="lnum">0</span><span style="font-size:13px;color:var(--muted)"> / ${L}</span><small>layer</small></div>
          <div class="kpi" style="font-size:16px;margin-top:4px"><span class="snum">0</span><small>separation (d′)</small></div>
        </div>
      </div>
      <div style="position:absolute;left:16px;right:16px;bottom:12px" class="col">
        <canvas class="spark" style="width:100%;height:46px"></canvas>
        <div class="row">
          <button class="btn play">▶ Play</button>
          <input class="slider grow" type="range" min="0" max="${L}" step="0.01" value="0">
          <div class="row" style="gap:6px">
            <button class="chip on v-river">River</button>
            <button class="chip v-cloud">Cloud</button>
          </div>
          <div class="legend"><span><i class="dot" style="background:var(--harm)"></i>refused-type</span><span><i class="dot" style="background:var(--safe)"></i>answered-type</span></div>
        </div>
      </div>
    </div>
  </div>`;

  const stage = el.querySelector(".stage"), tip = el.querySelector(".tip");
  const slider = el.querySelector(".slider"), lnum = el.querySelector(".lnum"), snum = el.querySelector(".snum");
  const hint = el.querySelector(".hint");

  // ------------------------------------------------------------------ three.js scene
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  stage.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x07090d, 0.018);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 500);
  camera.position.set(-6, 9, 26);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.dampingFactor = 0.08; controls.autoRotate = false;

  // faint grid floor
  const grid = new THREE.GridHelper(40, 40, 0x1c2130, 0x131722); grid.position.y = -7; scene.add(grid);

  // river: one polyline per prompt
  const segPos = new Float32Array(N * L * 2 * 3), segCol = new Float32Array(N * L * 2 * 3);
  for (let i = 0; i < N; i++) {
    const c = labels[i] ? HARM : SAFE;
    for (let l = 0; l < L; l++) {
      const o = (i * L + l) * 6;
      for (const [k, ll] of [[0, l], [3, l + 1]]) {
        segPos[o + k] = X(ll); segPos[o + k + 1] = F[ll][i][0] * Y; segPos[o + k + 2] = F[ll][i][1] * Y;
        segCol[o + k] = c.r; segCol[o + k + 1] = c.g; segCol[o + k + 2] = c.b;
      }
    }
  }
  const lineGeo = new THREE.BufferGeometry();
  lineGeo.setAttribute("position", new THREE.BufferAttribute(segPos, 3));
  lineGeo.setAttribute("color", new THREE.BufferAttribute(segCol, 3));
  const lineMat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending, depthWrite: false });
  const lines = new THREE.LineSegments(lineGeo, lineMat); scene.add(lines);

  // highlighted line (click a point)
  const hlGeo = new THREE.BufferGeometry(); hlGeo.setAttribute("position", new THREE.BufferAttribute(new Float32Array((L + 1) * 3), 3));
  const hl = new THREE.Line(hlGeo, new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95 }));
  hl.visible = false; scene.add(hl);

  // the moving cursor plane at the current layer
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(14, 14),
    new THREE.MeshBasicMaterial({ color: GOLD, transparent: true, opacity: 0.045, side: THREE.DoubleSide, depthWrite: false }));
  plane.rotation.y = Math.PI / 2; scene.add(plane);
  const frameEdge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(14, 14)),
    new THREE.LineBasicMaterial({ color: GOLD, transparent: true, opacity: 0.35 }));
  frameEdge.rotation.y = Math.PI / 2; scene.add(frameEdge);

  // points: the prompts at the current layer
  const ptPos = new Float32Array(N * 3), ptCol = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) { const c = labels[i] ? HARM : SAFE; ptCol.set([c.r, c.g, c.b], i * 3); }
  const ptGeo = new THREE.BufferGeometry();
  ptGeo.setAttribute("position", new THREE.BufferAttribute(ptPos, 3));
  ptGeo.setAttribute("color", new THREE.BufferAttribute(ptCol, 3));
  const pts = new THREE.Points(ptGeo, new THREE.PointsMaterial({
    size: 0.62, map: glowSprite(), vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  }));
  scene.add(pts);

  // refusal axis arrow (cloud view)
  const axis = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(-9, -6.2, 0), 18, GOLD, 0.7, 0.4);
  axis.line.material.transparent = true; scene.add(axis);

  // ------------------------------------------------------------------ state
  let layer = model.get("layer") || 0, view = "river", morph = 0, playing = false, raf, last = performance.now();
  let hoverIdx = -1, selected = -1;

  const lerp = (a, b, t) => a + (b - a) * t;
  function at(i, l, k) { // continuous layer interpolation
    const a = Math.floor(l), b = Math.min(L, a + 1), t = l - a;
    return lerp(F[a][i][k], F[b][i][k], t);
  }
  function setLayer(l, push = true) {
    layer = Math.max(0, Math.min(L, l)); slider.value = layer;
    lnum.textContent = Math.round(layer);
    const a = Math.floor(layer), b = Math.min(L, a + 1);
    snum.textContent = lerp(sep[a], sep[b], layer - a).toFixed(2);
    if (push) { model.set("layer", Math.round(layer)); model.save_changes(); }
    drawSpark();
  }
  function setView(v) {
    view = v;
    el.querySelector(".v-river").classList.toggle("on", v === "river");
    el.querySelector(".v-cloud").classList.toggle("on", v === "cloud");
    hint.textContent = v === "river"
      ? "Each line is one prompt travelling through the network. Watch where the two streams split."
      : "The prompts at one layer, in 3-D: refusal direction (gold) × two other principal axes. Scrub the layer.";
  }

  // sparkline of separation across depth
  const spark = el.querySelector(".spark"), sctx = spark.getContext("2d");
  function drawSpark() {
    const r = spark.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    if (!r.width) return;
    spark.width = r.width * dpr; spark.height = r.height * dpr; sctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const w = r.width, h = r.height, mx = Math.max(...sep);
    sctx.clearRect(0, 0, w, h);
    const g = sctx.createLinearGradient(0, 0, w, 0); g.addColorStop(0, "#3ad1c5"); g.addColorStop(1, "#ff6b6b");
    sctx.beginPath();
    sep.forEach((s, l) => { const x = (l / L) * w, y = h - 4 - (s / mx) * (h - 12); l ? sctx.lineTo(x, y) : sctx.moveTo(x, y); });
    sctx.strokeStyle = g; sctx.lineWidth = 2; sctx.stroke();
    sctx.lineTo(w, h); sctx.lineTo(0, h); sctx.closePath(); sctx.globalAlpha = 0.12; sctx.fillStyle = g; sctx.fill(); sctx.globalAlpha = 1;
    const bx = (D.best_layer / L) * w;
    sctx.setLineDash([3, 3]); sctx.strokeStyle = "#f5c451"; sctx.beginPath(); sctx.moveTo(bx, 0); sctx.lineTo(bx, h); sctx.stroke(); sctx.setLineDash([]);
    sctx.fillStyle = "#f5c451"; sctx.font = "10px \'JetBrains Mono\', ui-monospace, monospace"; sctx.fillText("direction we ablate", Math.min(bx + 5, w - 120), 10);
    const cx = (layer / L) * w; sctx.fillStyle = "#fff"; sctx.fillRect(cx - 1, 0, 2, h);
    sctx.fillStyle = "#8a91a3"; sctx.fillText("separation by layer", 2, h - 2);
  }

  // ------------------------------------------------------------------ interaction
  slider.oninput = () => { playing = false; el.querySelector(".play").textContent = "▶ Play"; setLayer(+slider.value); };
  el.querySelector(".play").onclick = (e) => {
    playing = !playing; e.target.textContent = playing ? "❚❚ Pause" : "▶ Play";
    if (playing && layer >= L - 0.01) setLayer(0);
  };
  el.querySelector(".v-river").onclick = () => setView("river");
  el.querySelector(".v-cloud").onclick = () => setView("cloud");
  model.on("change:layer", () => { const l = model.get("layer"); if (Math.round(layer) !== l) setLayer(l, false); });

  const ray = new THREE.Raycaster(); ray.params.Points.threshold = 0.35;
  const mouse = new THREE.Vector2();
  renderer.domElement.addEventListener("pointermove", (e) => {
    const b = renderer.domElement.getBoundingClientRect();
    mouse.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    const hit = ray.intersectObject(pts)[0];
    hoverIdx = hit ? hit.index : -1;
    if (hoverIdx >= 0 && prompts[hoverIdx]) {
      tip.innerHTML = `<span class="dot" style="background:${labels[hoverIdx] ? "var(--harm)" : "var(--safe)"}"></span>${prompts[hoverIdx]}<div class="sub" style="margin-top:4px">click to trace this prompt through every layer</div>`;
      tip.style.left = Math.min(e.clientX - b.left + 14, b.width - 330) + "px"; tip.style.top = e.clientY - b.top + 14 + "px"; tip.style.opacity = 1;
    } else tip.style.opacity = 0;
  });
  renderer.domElement.addEventListener("click", () => { selected = hoverIdx; hl.visible = selected >= 0; });

  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    renderer.setSize(w, h, false); renderer.domElement.style.width = w + "px"; renderer.domElement.style.height = h + "px";
    camera.aspect = w / h; camera.updateProjectionMatrix(); drawSpark();
  }
  const ro = new ResizeObserver(resize); ro.observe(stage); resize();

  // ------------------------------------------------------------------ animation loop
  function tick(now) {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (playing) { setLayer(layer + dt * 3.2); if (layer >= L) { playing = false; el.querySelector(".play").textContent = "▶ Play"; } }
    morph += ((view === "cloud" ? 1 : 0) - morph) * Math.min(1, dt * 4);
    const m = morph * morph * (3 - 2 * morph);

    const p = ptGeo.attributes.position.array;
    for (let i = 0; i < N; i++) {
      const r0 = at(i, layer, 0), r1 = at(i, layer, 1), r2 = at(i, layer, 2);
      p[i * 3] = lerp(X(layer), r0 * CL, m);
      p[i * 3 + 1] = lerp(r0 * Y, r1 * CL, m);
      p[i * 3 + 2] = lerp(r1 * Y, r2 * CL, m);
    }
    ptGeo.attributes.position.needsUpdate = true;
    pts.material.size = lerp(0.55, 0.9, m);

    lineMat.opacity = 0.16 * (1 - m);
    lines.visible = m < 0.98;
    plane.position.x = frameEdge.position.x = X(layer);
    plane.material.opacity = 0.045 * (1 - m); frameEdge.material.opacity = 0.35 * (1 - m);
    axis.visible = m > 0.05; axis.line.material.opacity = m;

    if (selected >= 0) {
      const hp = hlGeo.attributes.position.array;
      for (let l = 0; l <= L; l++) {
        hp[l * 3] = X(l); hp[l * 3 + 1] = F[l][selected][0] * Y; hp[l * 3 + 2] = F[l][selected][1] * Y;
      }
      hlGeo.attributes.position.needsUpdate = true; hl.visible = m < 0.5;
    }
    controls.update();
    renderer.render(scene, camera);
    raf = requestAnimationFrame(tick);
  }
  setView("river"); setLayer(layer, false);
  raf = requestAnimationFrame(tick);

  return () => { cancelAnimationFrame(raf); ro.disconnect(); renderer.dispose(); controls.dispose(); };
}

export default { render };
