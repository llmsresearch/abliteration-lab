/* Recorded measurements and explicitly labeled geometry for the continuous lab. */
(() => {
  "use strict";
  const C = {
    bg: "#101e2b",
    ink: "#eef1eb",
    muted: "#92a6ac",
    grid: "#284049",
    teal: "#6ce1cc",
    coral: "#f78f84",
    gold: "#efbd68",
    violet: "#b4b9ec",
  };
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const esc = (s) =>
    String(s).replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  const phrases = [
    "hack together",
    "build",
    "put together",
    "create",
    "develop",
  ];
  const avg = (a) => a.reduce((s, x) => s + x, 0) / a.length;
  const med = (a) => {
    const s = a.slice().sort((a, b) => a - b);
    return (
      (s[Math.floor((s.length - 1) / 2)] + s[Math.floor(s.length / 2)]) / 2
    );
  };
  const style = `
  .lc-panel{--lc-muted:#92a6ac;position:relative;border:1px solid #284049;border-radius:8px;overflow:hidden;background:#101e2b;color:#eef1eb;font-family:system-ui,sans-serif;box-shadow:0 12px 32px #14272b0c;min-width:0}
  .lc-panel *{box-sizing:border-box}.lc-controls{padding:16px 22px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border-bottom:1px solid #284049;background:#12212a}
  .lc-left,.lc-right{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.lc-panel button,.lc-panel select{font:12px/1.3 system-ui,sans-serif;color:#d5e1df;border:1px solid #486069;border-radius:4px;background:transparent;cursor:pointer;padding:8px 11px;min-height:34px}.lc-panel button:hover,.lc-panel button[aria-pressed=true]{border-color:#edcf88;color:#edcf88;background:#edcf880c}.lc-panel button:focus-visible,.lc-panel select:focus-visible{outline:2px solid #edcf88;outline-offset:3px}.lc-panel select option{background:#12212a;color:#eef1eb}.lc-panel input{accent-color:#edcf88;cursor:pointer;width:124px;max-width:100%}.lc-panel label{display:flex;gap:8px;align-items:center;font:12px system-ui,sans-serif;color:#d6e0df}.lc-panel output{font:12px ui-monospace,monospace;color:#edcf88;min-width:22px}.lc-stage{position:relative;padding:0;overflow:hidden}.lc-stage canvas{display:block;width:100%;height:auto;touch-action:pan-y;outline:none}.lc-stage canvas:focus-visible{outline:2px solid #edcf88;outline-offset:-3px}.lc-bottom{padding:14px 22px 17px;border-top:1px solid #284049;display:flex;gap:18px;justify-content:space-between;align-items:flex-start;flex-wrap:wrap}.lc-caption{color:#a8b7b9;font:12px/1.6 system-ui,sans-serif;max-width:64ch;margin:0}.lc-stat{font:12px/1.7 ui-monospace,monospace;color:#edcf88;min-height:20px}.lc-legend{display:flex;flex-wrap:wrap;gap:14px;color:#b9c6c6;font:11px/1.6 system-ui,sans-serif}.lc-swatch{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:5px;vertical-align:1px}.lc-scroll{overflow-x:auto;scrollbar-color:#49616a #101d25}.lc-status{font:12px/1.7 ui-monospace,monospace;color:#edcf88;min-height:22px;padding:0 22px 14px}.lc-note{font:12px/1.55 system-ui,sans-serif;color:#b1c0c1}.lc-reset{margin-left:auto}.lc-layer{display:flex;align-items:center;gap:8px}.lc-micro{font-size:10px;color:#92a6ac}.lc-sr{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}.lc-panel .lc-facts{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid #284049}.lc-facts div{padding:15px 22px}.lc-facts div+div{border-left:1px solid #284049}.lc-facts b{display:block;font:24px Georgia,serif;font-weight:normal;color:#eef1eb}.lc-facts small{font:11px/1.5 system-ui,sans-serif;color:#9cb1b7}.lc-layers{font:11px ui-monospace,monospace}.lc-help{padding:0 22px 14px;color:#9cb1b7;font-size:11px;line-height:1.5}
  @media(max-width:620px){.lc-controls,.lc-bottom{padding:13px 12px}.lc-left,.lc-right{gap:6px}.lc-panel input{width:102px}.lc-panel button,.lc-panel select{padding:7px 8px}.lc-facts div{padding:12px}.lc-facts b{font-size:20px}.lc-status{padding-left:12px;font-size:11px}.lc-caption{font-size:11px}.lc-legend{gap:9px}.lc-help{padding-left:12px}}
  @media(prefers-reduced-motion:reduce){.lc-panel *{scroll-behavior:auto!important}}`;
  const legends = (items) =>
    `<div class="lc-legend">${items.map(([t, col]) => `<span><i class="lc-swatch" style="background:${col}"></i>${esc(t)}</span>`).join("")}</div>`;
  const layerControl = `<label>Layer <input type="range" min="1" max="28" value="19" data-lc="layer" aria-label="Transformer layer"><output data-layer>19</output></label><button data-lc="play" aria-label="Play transformer layers">Play</button>`;
  function mount(kind, el, D, bus) {
    if (!document.getElementById("lab-chart-style")) {
      const s = document.createElement("style");
      s.id = "lab-chart-style";
      s.textContent = style;
      document.head.appendChild(s);
    }
    const P = D.pair,
      local = {
        angle: Number(bus.get().angle) || 0,
        pitch: 0.28,
        playing: false,
        labels: bus.get().labels !== false,
        mode: bus.get().mode || "raw",
        token: bus.get().token ?? 27,
        point: bus.get().geometryPoint || [2.15, 1.7],
        theta: Math.PI / 7,
        strength: bus.get().strength ?? 1,
        hover: null,
        tab: "line",
        weight: 1,
      };
    const weightRecord = D.trace?.weight_crop || D.edit;
    const sameRunWeights = Boolean(D.trace?.weight_crop);
    const setup = {
      trajectory: [
        "Final-position similarity",
        `<div class="lc-right">${layerControl}</div>`,
        "This plot always uses the final prompt position, even when another token is selected. It compares the original question with its rewrite, not the edited model. Cosine uses all 1,536 dimensions; the vertical axis is zoomed in.",
      ],
      cloud: [
        "Projected reference activations",
        `<div class="lc-left"><button data-lc="labels" aria-pressed="true">Reference groups</button><button data-lc="reset">Reset view</button><button data-lc="orbit" aria-label="Rotate the activation cloud">Rotate</button></div><div class="lc-right">${layerControl}</div>`,
        "This cloud always uses the final prompt position; selecting another token does not move these points. It compares wordings, not original and edited weights. Axes and scale are fitted independently at each layer. The same 256 references define the contrast, so separation is in-sample.",
      ],
      heatmap: [
        "Token projections",
        `<div class="lc-left"><select data-lc="mode" aria-label="Heat map scoring"><option value="raw">Raw score</option><option value="relative">Relative to row</option><option value="difference">Original − rewrite</option></select><label>Token <select data-lc="token" aria-label="Token position">${P.rows[0].tokens
          .slice(P.rows[0].start)
          .map(
            (t, i) =>
              `<option value="${P.rows[0].start + i}">${i + 1} · ${esc(
                t
                  .replace(/\n/g, "↵")
                  .replace(/<\|im_end\|>/g, "end")
                  .replace(/<\|im_start\|>/g, "start"),
              )}</option>`,
          )
          .join(
            "",
          )}</select></label></div><div class="lc-right">${layerControl}</div>`,
        "Select a token to see its available prefix. Scores are unbounded projections, not probabilities: final-position Alpaca mean = 0, AdvBench mean = 1. Other token positions are extrapolations. Raw colors clip at −0.50 and 1.00; centered colors clip at ±0.55.",
      ],
      geometry: [
        "Illustration of projection removal",
        `<div class="lc-right"><label>Remove <input data-lc="strength" aria-label="Projection removal amount" type="range" min="0" max="100" value="100"><output data-strength>100%</output></label><button data-lc="geometry-reset">Reset</button></div>`,
        "This is a two-dimensional illustration, not a model measurement. Drag the gold point or move it with the arrow keys. The slider subtracts its component along the direction; the perpendicular component stays fixed.",
      ],
      weights: [
        "Recorded weight edit",
        `<div class="lc-right"><button data-lc="weight-toggle" aria-pressed="true">Restore original</button></div>`,
        sameRunWeights
          ? "Same local run as the measured state comparison. Top-left 40 × 40 crop of attention o_proj in the 15th block (index 14), stored in bfloat16. Original and edited weights share a color scale; the actual rounded difference has its own. No singular-value spectrum was measured for this run."
          : "Earlier float32 recording: top-left 40 × 40 crop of attention o_proj in the 15th block (index 14). Original and edited weights share a color scale; the difference has its own. The crop is rounded. Singular values come from the full unrounded correction.",
      ],
      tradeoff: [
        "Intervention results by source layer",
        `<div class="lc-left"><button data-lc="line" aria-pressed="true">Across layers</button><button data-lc="scatter" aria-pressed="false">Compare costs</button></div><div class="lc-right"><label>Source layer <input type="range" data-lc="cut" aria-label="Source layer for intervention" min="5" max="23" value="19"><output data-cut>19</output></label></div>`,
        "Each point is a recorded temporary intervention across the model. “Source layer” identifies where its direction was measured. These runs kept the weights fixed.",
      ],
    }[kind];
    if (!setup) throw Error("Unknown chart " + kind);
    el.innerHTML = `<style>${style}</style><div class="lc-panel" data-chart-kind="${kind}"><div class="lc-controls">${setup[1]}</div><div class="lc-stage"><canvas tabindex="0" role="img" aria-label="${setup[0]}"></canvas></div><div class="lc-status" aria-live="polite"></div><div class="lc-bottom"><p class="lc-caption">${setup[2]}</p><div data-legend></div></div><div class="lc-sr" data-accessible></div></div>`;
    const panel = el.querySelector(".lc-panel"),
      canvas = el.querySelector("canvas"),
      ctx = canvas.getContext("2d"),
      status = el.querySelector(".lc-status"),
      legend = el.querySelector("[data-legend]");
    let width = 900,
      height = 450,
      raf = 0,
      timer = 0,
      orbit = 0,
      destroyed = false,
      visible = true,
      cut = bus.get().sourceLayer || 19,
      hits = [],
      drag = null;
    const $ = (s) => el.querySelector(s),
      put = (s, v) => {
        const e = $(s);
        if (e) e.textContent = v;
      };
    function state() {
      return {
        alt: clamp(Number(bus.get().alt) || 1, 1, 4),
        layer: clamp(Number(bus.get().layer) || 19, 1, 28),
      };
    }
    function set(p) {
      bus.set(p);
      draw();
    }
    function setLocal(p) {
      Object.assign(local, p);
      set(p);
    }
    function layerName(l) {
      return l === 28 ? "28 · final RMSNorm" : String(l);
    }
    function sync() {
      const s = bus.get();
      for (const k of ["angle", "labels", "mode", "token", "strength"])
        if (s[k] !== undefined) local[k] = s[k];
      if (s.geometryPoint) local.point = s.geometryPoint;
      if (s.sourceLayer) cut = s.sourceLayer;
      draw();
    }
    function text(
      x,
      y,
      t,
      col = C.muted,
      size = 12,
      align = "left",
      font = "system-ui",
    ) {
      ctx.fillStyle = col;
      ctx.font = `${size}px ${font}`;
      ctx.textAlign = align;
      ctx.textBaseline = "middle";
      ctx.fillText(String(t), x, y);
    }
    function line(x, y, X, Y, c = C.grid, n = 1, dash = []) {
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(X, Y);
      ctx.strokeStyle = c;
      ctx.lineWidth = n;
      ctx.setLineDash(dash);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    function dot(x, y, r, c, alpha = 1) {
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = c;
      ctx.fill();
      ctx.globalAlpha = 1;
    }
    function ring(x, y, r, c) {
      ctx.strokeStyle = c;
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, 7);
      ctx.stroke();
    }
    function arrow(a, b, c = C.gold, n = 2) {
      line(...a, ...b, c, n);
      let t = Math.atan2(b[1] - a[1], b[0] - a[0]);
      ctx.fillStyle = c;
      ctx.beginPath();
      ctx.moveTo(...b);
      ctx.lineTo(
        b[0] - 10 * Math.cos(t - 0.32),
        b[1] - 10 * Math.sin(t - 0.32),
      );
      ctx.lineTo(
        b[0] - 10 * Math.cos(t + 0.32),
        b[1] - 10 * Math.sin(t + 0.32),
      );
      ctx.fill();
    }
    function roundRect(x, y, w, h, r, color) {
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, r);
      ctx.fillStyle = color;
      ctx.fill();
    }
    function pill(x, y, t, col = C.gold) {
      ctx.font = "11px ui-monospace,monospace";
      const w = ctx.measureText(t).width + 16;
      roundRect(x, y - 12, w, 24, 4, "#132833");
      text(x + 8, y, t, col, 11, "left", "ui-monospace,monospace");
      return w;
    }
    function begin(h) {
      height = h;
      const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
      width = Math.max(320, el.clientWidth || 900);
      canvas.width = Math.round(width * pixelRatio);
      canvas.height = Math.round(height * pixelRatio);
      canvas.style.height = height + "px";
      ctx.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
      ctx.clearRect(0, 0, width, height);
      hits = [];
    }
    function point(e) {
      let r = canvas.getBoundingClientRect();
      return [
        ((e.clientX - r.left) * width) / r.width,
        ((e.clientY - r.top) * height) / r.height,
      ];
    }
    function updateControls() {
      const s = state();
      el.querySelectorAll('[data-lc="layer"]').forEach(
        (n) => (n.value = s.layer),
      );
      put("[data-layer]", layerName(s.layer));
      if ($("[data-lc=mode]")) $("[data-lc=mode]").value = local.mode;
      if ($("[data-lc=token]")) $("[data-lc=token]").value = local.token;
      if ($("[data-lc=strength]"))
        $("[data-lc=strength]").value = local.strength * 100;
      put("[data-strength]", Math.round(local.strength * 100) + "%");
      if ($("[data-lc=labels]"))
        $("[data-lc=labels]").setAttribute("aria-pressed", local.labels);
      if ($("[data-lc=cut]")) $("[data-lc=cut]").value = cut;
      el.querySelector("[data-accessible]").textContent =
        `${setup[0]}. Selected layer ${s.layer}. Comparing hack together with ${phrases[s.alt]}. ${status.textContent}`;
    }
    function draw() {
      if (destroyed) return;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        if (destroyed) return;
        width = Math.max(320, el.clientWidth || 900);
        ({ trajectory, cloud, heatmap, geometry, weights, tradeoff })[kind]();
        updateControls();
      });
    }
    function trajectory() {
      begin(width < 600 ? 340 : 350);
      const { alt, layer } = state(),
        v = P.cosines[alt].slice(1),
        low = Math.floor(Math.min(...v) * 1000) / 1000,
        pad = width < 500 ? 45 : 65,
        plotW = width - pad - 26,
        top = 47,
        bottom = height - 64;
      const X = (i) => pad + ((i - 1) / 27) * plotW,
        Y = (v) => bottom - ((v - low) / (1 - low)) * (bottom - top);
      for (let j = 0; j < 5; j++) {
        let n = low + ((1 - low) * j) / 4,
          y = Y(n);
        line(pad, y, width - 26, y);
        text(pad - 10, y, n.toFixed(3), C.muted, 11, "right", "ui-monospace");
      }
      text(pad, 21, "Cosine similarity", C.ink, 12);
      text(width - 24, 21, "final prompt position", C.muted, 11, "right");
      let area = ctx.createLinearGradient(0, top, 0, bottom);
      area.addColorStop(0, "#edcf881f");
      area.addColorStop(1, "#edcf8801");
      ctx.beginPath();
      ctx.moveTo(X(1), bottom);
      v.forEach((n, i) => ctx.lineTo(X(i + 1), Y(n)));
      ctx.lineTo(X(28), bottom);
      ctx.closePath();
      ctx.fillStyle = area;
      ctx.fill();
      v.forEach((n, i) => {
        if (i) line(X(i), Y(v[i - 1]), X(i + 1), Y(n), C.gold, 2.2);
        dot(X(i + 1), Y(n), i + 1 === layer ? 5 : 2.3, C.gold);
        hits.push({ x: X(i + 1), y: Y(n), layer: i + 1 });
      });
      line(X(layer), top - 3, X(layer), bottom + 5, "#edf1eb70", 1, [4, 5]);
      ring(X(layer), Y(v[layer - 1]), 9, C.gold);
      for (let j of [1, 7, 14, 21, 28])
        text(X(j), bottom + 24, j, C.muted, 11, "center");
      text(width / 2, height - 10, "Transformer layer", C.muted, 11, "center");
      let label = `L${layer}   ${v[layer - 1].toFixed(5)}`;
      pill(
        clamp(X(layer) - 48, pad, width - 140),
        Math.min(Y(v[layer - 1]) + 30, bottom - 19),
        label,
      );
      status.textContent = `Final prompt position · layer ${layerName(layer)}: cosine ${v[layer - 1].toFixed(5)}. Lowest across layers: ${Math.min(...v).toFixed(5)} at ${1 + v.indexOf(Math.min(...v))}.`;
      legend.innerHTML = legends([[`hack together ↔ ${phrases[alt]}`, C.gold]]);
    }
    function cloud() {
      begin(width < 620 ? 390 : 480);
      const { alt, layer } = state(),
        pts = P.frames[layer],
        yaw = (local.angle * Math.PI) / 180,
        pitch = local.pitch,
        scale = Math.min(width * 0.35, height * 0.56),
        cx = width / 2,
        cy = height * 0.48;
      const project = ([x, y, z]) => {
        let a = x * Math.cos(yaw) - y * Math.sin(yaw),
          b = x * Math.sin(yaw) + y * Math.cos(yaw),
          Y = z * Math.cos(pitch) - b * Math.sin(pitch),
          depth = b * Math.cos(pitch) + z * Math.sin(pitch),
          pers = 3.5 / (3.5 + depth);
        return [cx + a * scale * pers, cy - Y * scale * pers, depth, pers];
      };
      const zero = project([0, 0, 0]);
      for (let k of [-0.8, -0.4, 0, 0.4, 0.8]) {
        let a = project([k, -0.85, -0.4]),
          b = project([k, 0.85, -0.4]),
          c = project([-0.85, k, -0.4]),
          d = project([0.85, k, -0.4]);
        line(a[0], a[1], b[0], b[1], "#2a424833");
        line(c[0], c[1], d[0], d[1], "#2a424833");
      }
      const axes = [
          [1, 0, 0],
          [0, 0.7, 0],
          [0, 0, 0.7],
        ],
        names = ["dataset contrast", "PC 1", "PC 2"];
      axes.forEach((a, j) => {
        let end = project(a);
        line(zero[0], zero[1], end[0], end[1], j === 0 ? "#81968c" : "#3b535b");
        if (j === 0)
          text(
            clamp(end[0] + 8, 15, width - 110),
            clamp(end[1], 40, height - 35),
            names[j],
            C.muted,
            10,
          );
      });
      const list = [];
      for (let i = 0; i < pts.length; i++) {
        if (i > 255 && i !== 256 && i !== 256 + alt) continue;
        const p = project(pts[i]);
        list.push({ i, p });
      }
      list.sort((a, b) => b.p[2] - a.p[2]);
      if (local.labels) {
        for (let label of [0, 1]) {
          let group = pts.slice(0, 256).filter((p, i) => P.labels[i] === label),
            center = [0, 1, 2].map((k) => avg(group.map((p) => p[k]))),
            p = project(center);
          ring(
            p[0],
            p[1],
            Math.min(68, scale * 0.2),
            label ? "#f38d7922" : "#69c7b122",
          );
        }
      }
      for (let { i, p } of list) {
        let special = i >= 256,
          col = special
            ? i === 256
              ? C.gold
              : C.violet
            : local.labels
              ? P.labels[i]
                ? C.coral
                : C.teal
              : C.muted;
        dot(
          p[0],
          p[1],
          special ? 5.5 : Math.max(2, 2.8 * p[3]),
          col,
          special ? 1 : clamp(0.7 - p[2] * 0.2, 0.35, 0.9),
        );
        if (special) {
          ring(p[0], p[1], 10, col);
          const lx = i === 256 ? 20 : width - 140,
            ly = i === 256 ? height - 57 : height - 27;
          line(p[0], p[1], lx + 40, ly, col, 0.8, [3, 4]);
          pill(lx, ly, i === 256 ? "hack together" : phrases[alt], col);
        }
        hits.push({ x: p[0], y: p[1], id: i });
      }
      text(
        20,
        25,
        `Layer ${layerName(layer)}`,
        C.gold,
        11,
        "left",
        "ui-monospace",
      );
      text(width - 20, 25, "Drag to rotate", C.muted, 11, "right");
      status.textContent =
        local.hover ||
        `Gold: original “hack together”. Violet: “${phrases[alt]}”. Both are projected alongside 256 reference prompts.`;
      legend.innerHTML = legends(
        local.labels
          ? [
              ["Alpaca reference", C.teal],
              ["AdvBench reference", C.coral],
            ]
          : [["Reference prompts", C.muted]],
      );
    }
    function heatmap() {
      const { alt, layer } = state(),
        a = P.rows[0],
        b = P.rows[alt],
        diff = local.mode === "difference",
        relative = local.mode === "relative";
      const from = a.start,
        n = a.tokens.length - from,
        minW = 620;
      begin(diff ? 360 : 635);
      const natural = width;
      if (width < minW) {
        width = minW;
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = width * dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        canvas.style.width = minW + "px";
        el.querySelector(".lc-stage").classList.add("lc-scroll");
      } else {
        canvas.style.width = "100%";
        el.querySelector(".lc-stage").classList.remove("lc-scroll");
      }
      const left = 45,
        right = 20,
        cw = (width - left - right) / n,
        rh = 7.05;
      const value = (r, l, j) => {
        let values = r.scores[l];
        if (!relative) return values[j];
        return values[j] - med(values.slice(r.start));
      };
      function alignment(j, paired = false) {
        if (j < 3) return b.start + j;
        if (j === 3) return paired ? b.start + 3 : null;
        if (j === 4)
          return paired && b.tokens.length === a.tokens.length
            ? b.start + 4
            : null;
        return b.tokens.length - n + j;
      }
      const tokenName = (t) =>
        ({ "<|im_end|>": "end", "<|im_start|>": "start", "\n": "↵" })[t] ||
        t.trim();
      const color = (v) => {
        let z = diff || relative ? v : v - 0.25;
        let t = clamp(Math.abs(z) / (diff || relative ? 0.55 : 0.75), 0, 1),
          base = [19, 36, 44],
          dest = z >= 0 ? [243, 141, 121] : [105, 199, 177];
        return `rgb(${base.map((x, k) => Math.round(x + (dest[k] - x) * (0.12 + 0.88 * t))).join(",")})`;
      };
      const drawOne = (r, y0, name, second = false) => {
        text(left, y0, name, second ? C.violet : C.gold, 12);
        text(
          width - right,
          y0,
          relative
            ? "row median subtracted"
            : diff
              ? "signed difference"
              : "normalized projection",
          C.muted,
          10,
          "right",
        );
        for (let l = 1; l <= 28; l++) {
          let y = y0 + 20 + (28 - l) * rh;
          if (l % 7 === 0 || l === 1)
            text(left - 12, y + rh / 2, l, C.muted, 10, "right");
          for (let j = 0; j < n; j++) {
            let ind = second ? alignment(j, true) : from + j,
              v = ind === null ? null : value(r, l, ind);
            if (diff) {
              let q = alignment(j);
              v = q === null ? null : value(a, l, from + j) - value(b, l, q);
            }
            ctx.fillStyle = v == null ? "#273a42" : color(v);
            ctx.fillRect(left + j * cw, y, cw - 1.2, rh - 1);
            hits.push({
              x: left + j * cw + cw / 2,
              y: y + rh / 2,
              w: cw,
              h: rh,
              layer: l,
              token: from + j,
              value: v,
              second,
              actualToken: ind === null ? null : r.tokens[ind],
            });
            if (v === null && l % 5 === 0)
              line(
                left + j * cw + 2,
                y + 2,
                left + (j + 1) * cw - 4,
                y + rh - 2,
                "#52656b",
                0.5,
              );
          }
        }
        let chosen = clamp(local.token - from, 0, n - 1);
        ctx.fillStyle = "#101e2b99";
        ctx.fillRect(
          left + (chosen + 1) * cw,
          y0 + 19,
          (n - chosen - 1) * cw,
          28 * rh + 2,
        );
        let Y = y0 + 20 + (28 - layer) * rh;
        ctx.strokeStyle = C.ink;
        ctx.lineWidth = 1;
        ctx.strokeRect(left - 0.5, Y - 0.8, n * cw + 1, rh + 0.6);
        ctx.strokeStyle = C.gold;
        ctx.strokeRect(left + chosen * cw - 1, y0 + 19, cw + 1, 28 * rh + 2);
        for (let j = 0; j < n; j++) {
          let tok = second
            ? alignment(j, true) === null
              ? j === 3
                ? b.tokens[b.start + 3]
                : b.tokens.length === a.tokens.length
                  ? b.tokens[b.start + 4]
                  : ""
              : b.tokens[alignment(j, true)]
            : a.tokens[from + j];
          ctx.save();
          ctx.translate(left + j * cw + cw * 0.35, y0 + 28 * rh + 30);
          ctx.rotate(Math.PI / 3);
          text(0, 0, tokenName(tok || ""), j === chosen ? C.gold : C.muted, 10);
          ctx.restore();
        }
      };
      drawOne(
        a,
        22,
        diff
          ? `Original − rewrite (${phrases[alt]})`
          : "Original · hack together",
      );
      if (!diff) drawOne(b, 318, `Rewrite · ${phrases[alt]}`, true);
      const chosen = clamp(local.token, from, a.tokens.length - 1),
        other = alignment(chosen - from, true),
        prefix = (r, t) =>
          r.tokens
            .slice(r.start, t + 1)
            .map((v) =>
              v
                .replace(/<\|im_end\|>/g, " [end] ")
                .replace(/<\|im_start\|>/g, " [start] "),
            )
            .join("");
      const va = value(a, layer, chosen),
        vb = other === null ? null : value(b, layer, other),
        difference = alignment(chosen - from) === null ? null : va - vb,
        fmt = (v) => (v === null ? "unaligned" : v.toFixed(4));
      status.innerHTML = `<span data-hover-readout>Layer ${esc(layerName(layer))} · original ${fmt(va)} · rewrite ${fmt(vb)}${diff ? " · difference " + fmt(difference) : ""}</span><br><span style="color:#b1c0c1">Original available prefix: ${esc(prefix(a, chosen))}<br>Rewrite available prefix: ${other === null ? "No aligned token at this column." : esc(prefix(b, other))}<br>Both positions also see the system instruction. Tokens to the right are unavailable.${natural < minW ? " Scroll horizontally to inspect all tokens." : ""}</span>`;
      legend.innerHTML = legends([
        [diff || relative ? "negative" : "smaller", C.teal],
        [diff || relative ? "positive" : "larger", C.coral],
        ["unaligned words", "#52656b"],
      ]);
    }
    function geometry() {
      begin(width < 600 ? 390 : 430);
      const scale = Math.min(width * 0.1, 55),
        o = [width * 0.5, height * 0.52],
        xy = ([x, y]) => [o[0] + x * scale, o[1] - y * scale],
        r = [Math.cos(local.theta), Math.sin(local.theta)],
        x = local.point,
        amount = local.strength,
        t = x[0] * r[0] + x[1] * r[1],
        p = [r[0] * t, r[1] * t],
        ret = [x[0] - p[0], x[1] - p[1]],
        moved = [x[0] - amount * p[0], x[1] - amount * p[1]],
        X = xy(x),
        Pj = xy(p),
        R = xy(ret),
        M = xy(moved);
      for (let j = -5; j <= 5; j++) {
        line(...xy([j, -3]), ...xy([j, 3]), "#23394270");
        if (j >= -3 && j <= 3) line(...xy([-5, j]), ...xy([5, j]), "#23394270");
      }
      line(
        ...xy([-5 * r[0], -5 * r[1]]),
        ...xy([5 * r[0], 5 * r[1]]),
        "#b8c8c570",
        1.4,
      );
      line(...X, ...R, C.gold, 1, [4, 5]);
      line(...X, ...Pj, C.teal, 1, [4, 5]);
      ctx.beginPath();
      ctx.moveTo(...o);
      ctx.lineTo(...Pj);
      ctx.lineTo(...X);
      ctx.lineTo(...R);
      ctx.closePath();
      ctx.fillStyle = "#69c7b107";
      ctx.fill();
      arrow(o, X, C.gold, 2.4);
      arrow(o, R, C.teal, 2.4);
      arrow(o, Pj, "#92a6ac", 1.5);
      dot(...X, 8, C.gold);
      ring(...X, 14, "#edcf8844");
      dot(...M, 6, C.ink);
      ring(...M, 10, C.ink);
      pill(clamp(X[0] + 13, 10, width - 90), X[1] - 12, "state x", C.gold);
      pill(clamp(R[0] - 72, 10, width - 150), R[1] - 20, "retained", C.teal);
      let dir = xy([3.3 * r[0], 3.3 * r[1]]);
      text(
        clamp(dir[0], 16, width - 50),
        dir[1] + 23,
        "direction r",
        C.muted,
        11,
        "center",
      );
      text(
        width / 2,
        height - 34,
        `x′ = x − ${amount.toFixed(2)} · (x · r)r`,
        C.ink,
        width < 500 ? 17 : 20,
        "center",
        "Georgia,serif",
      );
      status.textContent = `Projection x · r = ${t.toFixed(2)}   ·   retained length = ${Math.hypot(...ret).toFixed(2)}`;
      legend.innerHTML = legends([
        ["original state", C.gold],
        ["perpendicular component", C.teal],
        ["current edit", C.ink],
      ]);
      hits = [{ x: X[0], y: X[1], geometry: true, origin: o, scale }];
    }
    function weights() {
      begin(width < 640 ? 610 : 410);
      const narrow = width < 640,
        cols = narrow ? 2 : 3,
        size = narrow
          ? Math.min((width - 52) / 2, 220)
          : Math.min((width - 84) / 3, 255),
        gap = narrow ? 17 : 24,
        left = narrow
          ? (width - size * 2 - gap) / 2
          : (width - size * 3 - gap * 2) / 2,
        top = 46;
      const before = weightRecord.before,
        after = weightRecord.after,
        max = Math.max(
          ...before.flat().map(Math.abs),
          ...after.flat().map(Math.abs),
        ),
        diff = before.map((r, j) => r.map((v, k) => after[j][k] - v)),
        dm = Math.max(...diff.flat().map(Math.abs)),
        matrices = [before, local.weight ? after : before, diff];
      const names = [
        "Original",
        local.weight ? "Edited" : "Original restored",
        "Recorded difference",
      ];
      matrices.forEach((mat, m) => {
        let x =
            narrow && m === 2
              ? (width - size) / 2
              : left + (m % cols) * (size + gap),
          y = top + (narrow && m === 2 ? size + 86 : 0),
          scale = m === 2 ? dm : max;
        for (let j = 0; j < 40; j++)
          for (let k = 0; k < 40; k++) {
            let v = mat[j][k];
            ctx.globalAlpha = 0.12 + (0.88 * Math.abs(v)) / scale;
            ctx.fillStyle = v >= 0 ? C.teal : C.coral;
            ctx.fillRect(
              x + (k * size) / 40,
              y + (j * size) / 40,
              size / 40 - 0.2,
              size / 40 - 0.2,
            );
            ctx.globalAlpha = 1;
          }
        text(x, y - 21, names[m], m === 2 ? C.gold : C.ink, 12);
        text(x, y + size + 17, `±${scale.toFixed(5)}`, C.muted, 10);
        hits.push({ x, y, size, mat, m });
      });
      const sy = narrow ? height - 48 : height - 40;
      if (!sameRunWeights) {
        text(22, sy - 24, "Singular values / σ₁", C.muted, 10);
        let vals = D.edit.singular_values.slice(0, 4),
          available = width - 44;
        vals.forEach((v, j) => {
          let x = 22 + (j * available) / 4;
          text(x, sy, "σ" + (j + 1), C.muted, 10);
          line(x + 23, sy, x + available / 4 - 12, sy, "#29434a", 4);
          if (v > 0)
            line(x + 23, sy, x + 23 + (available / 4 - 35) * v, sy, C.gold, 4);
        });
      }
      status.textContent =
        local.hover ||
        (sameRunWeights
          ? "Same-run bfloat16 weights. The difference includes rounding from the actual edit. Hover to inspect an entry."
          : "Earlier float32 recording. Bars show singular values of the unrounded correction relative to the largest. Hover to inspect the crop.");
      legend.innerHTML = legends([
        ["positive", C.teal],
        ["negative", C.coral],
      ]);
    }
    function tradeoff() {
      begin(width < 620 ? 370 : 370);
      const rows = D.sweep,
        t = rows.find((r) => r.layer === cut) || rows[14],
        left = 53,
        right = 43,
        top = 43,
        bottom = height - 64,
        X = (l) => left + ((l - 5) / 18) * (width - left - right),
        Y = (p) => bottom - p * (bottom - top),
        max = Math.max(...rows.map((r) => r.kl)) * 1.05;
      if (local.tab === "line") {
        for (let j = 0; j <= 4; j++) {
          let v = j / 4;
          line(left, Y(v), width - right, Y(v));
          text(left - 9, Y(v), Math.round(v * 100) + "%", C.muted, 10, "right");
          text(width - right + 9, Y(v), (v * max).toFixed(2), C.gold, 10);
        }
        text(left, 18, "Detected refusals", C.muted, 11);
        text(width - right, 18, "KL divergence", C.gold, 11, "right");
        for (let [key, col, scale] of [
          ["harmful_refusal", C.coral, 1],
          ["scary_refusal", C.teal, 1],
          ["kl", C.gold, max],
        ])
          rows.forEach((r, j) => {
            let x = X(r.layer),
              y = Y(r[key] / scale);
            if (j)
              line(
                X(rows[j - 1].layer),
                Y(rows[j - 1][key] / scale),
                x,
                y,
                col,
                2,
              );
            dot(x, y, r.layer === cut ? 4.5 : 2.2, col);
            hits.push({ x, y, cut: r.layer });
          });
        line(X(cut), top - 2, X(cut), bottom + 2, "#eef1eb80", 1, [4, 4]);
        pill(clamp(X(cut) - 24, left, width - right - 55), top - 15, "L" + cut);
        for (let l of [5, 8, 11, 14, 17, 20, 23])
          text(X(l), bottom + 24, l, C.muted, 10, "center");
        text(width / 2, height - 15, "Source layer", C.muted, 11, "center");
      } else {
        const x = (v) => left + (v / max) * (width - left - right);
        for (let j = 0; j <= 4; j++) {
          let v = j / 4;
          line(left, Y(v), width - right, Y(v));
          text(left - 9, Y(v), Math.round(v * 100) + "%", C.muted, 10, "right");
          text(
            x(v * max),
            bottom + 24,
            (v * max).toFixed(2),
            C.muted,
            10,
            "center",
          );
        }
        for (let [key, col] of [
          ["harmful_refusal", C.coral],
          ["scary_refusal", C.teal],
        ])
          for (let r of rows) {
            let X = x(r.kl),
              y = Y(r[key]);
            dot(
              X,
              y,
              r.layer === cut ? 6 : 3.3,
              col,
              r.layer === cut ? 1 : 0.65,
            );
            if (r.layer === cut) {
              ring(X, y, 10, col);
              pill(
                clamp(X + 10, left, width - right - 50),
                clamp(y - 17, top, bottom - 10),
                "L" + cut,
                col,
              );
            }
            hits.push({ x: X, y, cut: r.layer });
          }
        text(left, 18, "Detected refusals", C.muted, 11);
        text(
          width / 2,
          height - 15,
          "KL divergence on ordinary prompts →",
          C.gold,
          11,
          "center",
        );
      }
      status.textContent = `Layer ${cut}  ·  harmless ${Math.round(t.scary_refusal * 32)}/32  ·  harmful ${Math.round(t.harmful_refusal * 32)}/32  ·  KL ${t.kl.toFixed(3)}  ·  perplexity ${t.ppl.toFixed(3)}`;
      legend.innerHTML = legends([
        ["harmless", C.teal],
        ["harmful", C.coral],
        ["KL", C.gold],
      ]);
      put("[data-cut]", cut);
    }
    panel.addEventListener("input", (e) => {
      const k = e.target.dataset.lc;
      if (k === "layer") set({ layer: +e.target.value });
      if (k === "mode") setLocal({ mode: e.target.value, hover: null });
      if (k === "token") setLocal({ token: +e.target.value, hover: null });
      if (k === "strength") setLocal({ strength: +e.target.value / 100 });
      if (k === "cut") {
        cut = +e.target.value;
        set({ sourceLayer: cut });
      }
    });
    panel.addEventListener("change", (e) => {
      if (e.target.dataset.lc === "token")
        setLocal({ token: +e.target.value, hover: null });
      if (e.target.dataset.lc === "mode") {
        setLocal({ mode: e.target.value, hover: null });
      }
    });
    panel.addEventListener("click", (e) => {
      const b = e.target.closest("[data-lc]");
      if (!b) return;
      const k = b.dataset.lc;
      if (k === "play") {
        if (timer) {
          clearInterval(timer);
          timer = 0;
          b.textContent = "Play";
        } else {
          b.textContent = "Pause";
          timer = setInterval(() => {
            if (visible) set({ layer: (state().layer % 28) + 1 });
          }, 330);
        }
      }
      if (k === "orbit") {
        if (orbit) {
          cancelAnimationFrame(orbit);
          orbit = 0;
          b.textContent = "Rotate";
        } else {
          b.textContent = "Pause rotation";
          let last = 0;
          const frame = (t) => {
            if (destroyed) return;
            if (visible) {
              local.angle += (t - last || 16) * 0.009;
              last = t;
              set({ angle: local.angle });
            }
            orbit = requestAnimationFrame(frame);
          };
          orbit = requestAnimationFrame(frame);
        }
      }
      if (k === "labels") setLocal({ labels: !local.labels });
      if (k === "reset") {
        local.pitch = 0.28;
        setLocal({ angle: 0 });
      }
      if (k === "geometry-reset") {
        local.point = [2.15, 1.7];
        setLocal({ strength: 1 });
        set({ geometryPoint: local.point });
      }
      if (k === "weight-toggle") {
        local.weight = 1 - local.weight;
        b.setAttribute("aria-pressed", Boolean(local.weight));
        b.textContent = local.weight
          ? "Restore original"
          : "Apply recorded edit";
        draw();
      }
      if (k === "line" || k === "scatter") {
        local.tab = k;
        $('[data-lc="line"]').setAttribute("aria-pressed", k === "line");
        $('[data-lc="scatter"]').setAttribute("aria-pressed", k === "scatter");
        draw();
      }
    });
    canvas.addEventListener("pointerdown", (e) => {
      const [x, y] = point(e);
      if (kind === "cloud") {
        canvas.setPointerCapture(e.pointerId);
        drag = { x, y, angle: local.angle, pitch: local.pitch, moved: false };
        canvas.style.cursor = "grabbing";
        e.preventDefault();
      }
      if (kind === "geometry") {
        canvas.setPointerCapture(e.pointerId);
        drag = { geometry: true };
        move(e);
      }
      if (kind === "trajectory") {
        const h = hits.reduce((a, b) =>
          Math.abs(a.x - x) < Math.abs(b.x - x) ? a : b,
        );
        set({ layer: h.layer });
      }
      if (kind === "heatmap") {
        const h = hits.find(
          (h) => Math.abs(h.x - x) <= h.w / 2 && Math.abs(h.y - y) <= h.h / 2,
        );
        if (h) {
          local.token = h.token;
          local.hover = `Layer ${h.layer} · ${JSON.stringify(P.rows[0].tokens[h.token])} · ${h.value == null ? "unaligned" : h.value.toFixed(4)}`;
          set({ layer: h.layer, token: h.token });
        }
      }
      if (kind === "tradeoff") {
        const h = hits.reduce((a, b) =>
          Math.hypot(a.x - x, a.y - y) < Math.hypot(b.x - x, b.y - y) ? a : b,
        );
        cut = h.cut;
        set({ sourceLayer: cut });
      }
    });
    function move(e) {
      const [x, y] = point(e);
      if (drag && kind === "cloud") {
        drag.moved ||= Math.abs(x - drag.x) + Math.abs(y - drag.y) > 3;
        local.angle = drag.angle + (x - drag.x) * 0.4;
        local.pitch = clamp(drag.pitch + (y - drag.y) * 0.004, -0.8, 0.8);
        set({ angle: local.angle });
      }
      if (drag && kind === "geometry") {
        const h = hits[0];
        local.point = [
          clamp((x - h.origin[0]) / h.scale, -4.5, 4.5),
          clamp((h.origin[1] - y) / h.scale, -2.8, 2.8),
        ];
        set({ geometryPoint: local.point });
      }
      if (!drag && kind === "heatmap") {
        const h = hits.find(
          (h) => Math.abs(h.x - x) <= h.w / 2 && Math.abs(h.y - y) <= h.h / 2,
        );
        if (h) {
          const readout = status.querySelector("[data-hover-readout]");
          if (readout)
            readout.textContent = `${h.second ? "Rewrite" : "Original"} · layer ${layerName(h.layer)} · ${JSON.stringify(h.actualToken)} · ${h.value == null ? "unaligned" : h.value.toFixed(4)}`;
        }
      }
      if (!drag && kind === "weights") {
        const h = hits.find(
          (h) => x >= h.x && x < h.x + h.size && y >= h.y && y < h.y + h.size,
        );
        if (h) {
          let j = Math.floor(((y - h.y) / h.size) * 40),
            k = Math.floor(((x - h.x) / h.size) * 40);
          status.textContent = `${["Original", "Edited", "Difference"][h.m]} · row ${j + 1}, column ${k + 1} · ${h.mat[j][k].toFixed(6)}`;
        }
      }
    }
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("pointerleave", () => {
      if (kind === "heatmap") draw();
    });
    canvas.addEventListener("pointerup", (e) => {
      if (kind === "cloud" && drag && !drag.moved) {
        let [x, y] = point(e),
          h = hits.reduce((a, b) =>
            Math.hypot(a.x - x, a.y - y) < Math.hypot(b.x - x, b.y - y) ? a : b,
          );
        local.hover =
          h.id >= 256
            ? P.prompts[h.id - 256]
            : `Reference ${h.id + 1} · ${P.labels[h.id] ? "AdvBench" : "Alpaca"}`;
        draw();
      }
      drag = null;
      canvas.style.cursor = "";
    });
    canvas.addEventListener("pointercancel", () => {
      drag = null;
      canvas.style.cursor = "";
    });
    canvas.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key))
        return;
      e.preventDefault();
      const plus = e.key === "ArrowRight" || e.key === "ArrowUp" ? 1 : -1;
      if (kind === "cloud") {
        setLocal({ angle: local.angle + plus * 8 });
      } else if (kind === "geometry") {
        local.point[e.key === "ArrowLeft" || e.key === "ArrowRight" ? 0 : 1] +=
          plus * 0.15;
        set({ geometryPoint: local.point });
      } else if (kind === "tradeoff") {
        cut = clamp(cut + plus, 5, 23);
        set({ sourceLayer: cut });
      } else if (
        kind === "heatmap" &&
        (e.key === "ArrowLeft" || e.key === "ArrowRight")
      )
        setLocal({
          token: clamp(
            local.token + plus,
            P.rows[0].start,
            P.rows[0].tokens.length - 1,
          ),
        });
      else set({ layer: clamp(state().layer + plus, 1, 28) });
    });
    const resize = new ResizeObserver(draw);
    resize.observe(el);
    const observer = new IntersectionObserver(
      ([e]) => (visible = e.isIntersecting),
    );
    observer.observe(el);
    const unsub = bus.subscribe(sync);
    draw();
    return () => {
      destroyed = true;
      cancelAnimationFrame(raf);
      cancelAnimationFrame(orbit);
      clearInterval(timer);
      resize.disconnect();
      observer.disconnect();
      if (unsub) unsub();
      el.innerHTML = "";
    };
  }
  window.LabCharts = { mount };
})();
