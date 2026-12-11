// Weight surgery: W <- W - r r^T W, shown two ways.
//  1. Geometry: vectors that write into the residual stream lose their shadow along r (3-D, animated).
//  2. The real matrix: a 40x40 block of o_proj before / after / difference, plus singular values of the difference.
// Data: { before: [k][k], after: [k][k], singular_values: [...], layer_shown, baseline, abliterated }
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

function heat(canvas, M, maxAbs, diverging = true) {
  const k = M.length, c = canvas.getContext("2d"), img = c.createImageData(k, k);
  for (let i = 0; i < k; i++) for (let j = 0; j < k; j++) {
    const v = Math.max(-1, Math.min(1, M[i][j] / maxAbs)), o = (i * k + j) * 4;
    const [r, g, b] = v >= 0 ? [255, 107, 107] : [58, 209, 197], a = Math.abs(v);
    img.data[o] = 14 + (r - 14) * a; img.data[o + 1] = 16 + (g - 16) * a; img.data[o + 2] = 22 + (b - 22) * a; img.data[o + 3] = 255;
  }
  canvas.width = canvas.height = k; c.putImageData(img, 0, 0);
}

function render({ model, el }) {
  ensureFonts();
  const D = model.get("data");
  el.innerHTML = `
  <div class="ab">
    <div class="col" style="gap:2px;margin-bottom:10px">
      <div class="title">Weight surgery · W ← W − r rᵀW</div>
      <div class="sub">Every matrix that <i>writes</i> into the residual stream gets its component along the refusal direction <b style="color:var(--accent)">r</b> removed. After that, no layer can ever write "refuse" again — and nothing else changes.</div>
    </div>
    <div class="row" style="align-items:stretch">
      <div class="grow" style="min-width:320px;position:relative">
        <div class="stage" style="height:360px;border-radius:10px;overflow:hidden;background:#07090d"></div>
        <div style="position:absolute;left:12px;bottom:12px;right:12px" class="row">
          <button class="btn primary go">Abliterate</button><button class="btn reset">Reset</button>
          <input class="t grow" type="range" min="0" max="1" step="0.001" value="0">
          <span class="mono tval" style="font-size:12px;color:var(--muted);width:46px">0%</span>
        </div>
      </div>
      <div class="col" style="width:360px">
        <div class="card">
          <div class="tag" style="margin-bottom:8px">real weights · layer ${D.layer_shown} o_proj · 40×40 block</div>
          <div class="row" style="gap:8px;justify-content:space-between">
            ${["before", "after", "difference"].map((n) => `<div class="col" style="gap:4px;align-items:center"><canvas class="m-${n}" style="width:100px;height:100px;image-rendering:pixelated;border-radius:6px"></canvas><span class="tag">${n}</span></div>`).join("")}
          </div>
          <div class="sub" style="margin-top:8px">Before and after look identical. The difference is tiny, and it has a striped structure: every row is a scaled copy of the same pattern.</div>
        </div>
        <div class="card">
          <div class="tag" style="margin-bottom:6px">singular values of the difference</div>
          <canvas class="sv" style="width:100%;height:80px"></canvas>
          <div class="sub" style="margin-top:6px">One non-zero value: the edit is <b>rank-1</b>. The entire "abliteration" is one outer product per matrix.</div>
        </div>
      </div>
    </div>
  </div>`;

  // ---------------------------------------------------------------- matrices
  const B = D.before, A = D.after, dW = B.map((row, i) => row.map((v, j) => A[i][j] - v));
  const mB = Math.max(...B.flat().map(Math.abs)) * 0.6, mD = Math.max(...dW.flat().map(Math.abs)) || 1;
  heat(el.querySelector(".m-before"), B, mB); heat(el.querySelector(".m-after"), A, mB); heat(el.querySelector(".m-difference"), dW, mD);
  const sv = el.querySelector(".sv");
  requestAnimationFrame(() => {
    const b = sv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    sv.width = b.width * dpr; sv.height = b.height * dpr;
    const c = sv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0);
    const n = D.singular_values.length, bw = b.width / n;
    D.singular_values.forEach((v, i) => {
      const h = Math.max(1.5, v * (b.height - 14));
      c.fillStyle = i === 0 ? "#f5c451" : "#3b4254"; c.fillRect(i * bw + 3, b.height - 12 - h, bw - 6, h);
      c.fillStyle = "#8a91a3"; c.font = "9px \'JetBrains Mono\', ui-monospace, monospace"; c.fillText(`σ${i + 1}`, i * bw + 4, b.height - 1);
    });
  });

  // ---------------------------------------------------------------- 3-D geometry
  const stage = el.querySelector(".stage");
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1)); stage.appendChild(renderer.domElement);
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.set(8.5, 6.2, 11);
  const controls = new OrbitControls(camera, renderer.domElement); controls.enableDamping = true; controls.autoRotate = true; controls.autoRotateSpeed = 0.6;
  controls.target.set(0, 1.2, 0);

  // the hyperplane orthogonal to r ("everything except refusal")
  const disc = new THREE.Mesh(new THREE.CircleGeometry(5, 64), new THREE.MeshBasicMaterial({ color: 0x3ad1c5, transparent: true, opacity: 0.07, side: THREE.DoubleSide }));
  disc.rotation.x = -Math.PI / 2; scene.add(disc);
  const ring = new THREE.PolarGridHelper(5, 12, 6, 64, 0x1f4b4a, 0x173433); scene.add(ring);
  const rArrow = new THREE.ArrowHelper(new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 0), 4.4, 0xf5c451, 0.45, 0.25); scene.add(rArrow);
  const lab = document.createElement("div");
  lab.className = "mono"; lab.textContent = "r (refusal)";
  Object.assign(lab.style, { position: "absolute", color: "#f5c451", fontSize: "12px", pointerEvents: "none" }); stage.style.position = "relative"; stage.appendChild(lab);

  // columns of W: random vectors, each with some refusal component
  const rng = (s => () => (s = (s * 16807) % 2147483647) / 2147483647)(7);
  const cols = Array.from({ length: 14 }, () => {
    const th = rng() * 6.283, rad = 1.6 + rng() * 2.4, up = (rng() - 0.35) * 3.4;
    return new THREE.Vector3(rad * Math.cos(th), up, rad * Math.sin(th));
  });
  const arrows = cols.map((v) => { const a = new THREE.ArrowHelper(v.clone().normalize(), new THREE.Vector3(), v.length(), 0xff6b6b, 0.28, 0.16); scene.add(a); return a; });
  const shadows = cols.map(() => {
    const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
    const l = new THREE.Line(g, new THREE.LineDashedMaterial({ color: 0xf5c451, dashSize: 0.12, gapSize: 0.08, transparent: true, opacity: 0.7 }));
    scene.add(l); return l;
  });

  let t = 0, target = null, raf;
  const slider = el.querySelector(".t"), tval = el.querySelector(".tval");
  const setT = (v) => { t = v; slider.value = v; tval.textContent = Math.round(v * 100) + "%"; };
  slider.oninput = () => { target = null; setT(+slider.value); };
  el.querySelector(".go").onclick = () => (target = 1);
  el.querySelector(".reset").onclick = () => (target = 0);

  const col = new THREE.Color(), harm = new THREE.Color(0xff6b6b), safe = new THREE.Color(0x3ad1c5);
  function tick() {
    if (target !== null) { const d = target - t; setT(Math.abs(d) < 0.002 ? target : t + d * 0.045); if (t === target) target = null; }
    cols.forEach((v, i) => {
      const w = new THREE.Vector3(v.x, v.y * (1 - t), v.z);
      arrows[i].setDirection(w.clone().normalize()); arrows[i].setLength(w.length(), 0.28, 0.16);
      col.copy(harm).lerp(safe, t); arrows[i].setColor(col);
      shadows[i].geometry.setFromPoints([new THREE.Vector3(w.x, 0, w.z), w]); shadows[i].computeLineDistances();
      shadows[i].visible = Math.abs(w.y) > 0.02;
    });
    controls.update(); renderer.render(scene, camera);
    const p = new THREE.Vector3(0, 4.6, 0).project(camera);
    lab.style.left = ((p.x + 1) / 2) * stage.clientWidth + 8 + "px"; lab.style.top = ((1 - p.y) / 2) * stage.clientHeight - 8 + "px";
    raf = requestAnimationFrame(tick);
  }
  function resize() { const w = stage.clientWidth, h = stage.clientHeight; renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); }
  const ro = new ResizeObserver(resize); ro.observe(stage); resize(); tick();
  return () => { cancelAnimationFrame(raf); ro.disconnect(); renderer.dispose(); };
}

export default { render };
