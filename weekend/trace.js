/* Recorded original-versus-edited states and generation for one unchanged prompt. */
(() => {
  "use strict";
  const C = {
    bg: "#101e2b",
    ink: "#eef1eb",
    muted: "#a4b5ba",
    grid: "#30434f",
    original: "#efbd68",
    edited: "#6ce1cc",
  };
  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
  const escape = (value) =>
    String(value ?? "").replace(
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
  const tokenLabel = (token) =>
    ({
      "\n": "↵",
      "<|im_start|>": "[turn start]",
      "<|im_end|>": "[turn end]",
      "<|endoftext|>": "[end of text]",
    })[token] || token;
  const layerLabel = (layer) =>
    layer === 28 ? "28 · final RMSNorm" : String(layer);
  const number = (value, digits = 3) =>
    Number.isFinite(value) ? value.toFixed(digits) : "unavailable";
  const percent = (value) =>
    Number.isFinite(value)
      ? `${(value * 100).toFixed(value < 0.01 ? 3 : 1)}%`
      : "unavailable";
  const css = `
  .lt-panel{background:#101e2b;color:#eef1eb;border:1px solid #30434f;border-radius:8px;overflow:hidden;font:13px/1.55 system-ui,sans-serif;min-width:0}
  .lt-panel *{box-sizing:border-box}.lt-controls{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:16px 22px;border-bottom:1px solid #30434f;background:#12212a}.lt-panel label{display:flex;align-items:center;gap:8px;color:#d6e0df;font-size:12px}.lt-panel input{accent-color:#efbd68;width:150px}.lt-panel select,.lt-panel button{background:transparent;color:#d9e2e1;font:12px/1.4 system-ui,sans-serif;min-height:34px;border:1px solid #486069;border-radius:4px;padding:7px 10px;cursor:pointer}.lt-panel select{max-width:210px}.lt-panel select option{background:#12212a;color:#eef1eb}.lt-panel button:hover,.lt-panel button[aria-pressed=true]{border-color:#efbd68;color:#efbd68}.lt-panel :focus-visible{outline:2px solid #efbd68;outline-offset:3px}.lt-panel output{font:12px ui-monospace,monospace;color:#efbd68}.lt-prompt{margin:0;padding:17px 22px 5px;color:#dbe3e2;font:16px/1.5 Georgia,serif}.lt-selection{padding:5px 22px 0;color:#a4b5ba;font:12px/1.6 ui-monospace,monospace}.lt-two{display:grid;grid-template-columns:1.05fr 1fr;min-width:0}.lt-plot{min-width:0}.lt-panel canvas{width:100%;display:block;outline:none}.lt-panel canvas:focus-visible{outline:2px solid #efbd68;outline-offset:-3px}.lt-plot+.lt-plot{border-left:1px solid #30434f}.lt-metrics{padding:4px 22px 18px;overflow-x:auto}.lt-metrics table{width:100%;border-collapse:collapse;font:12px/1.7 ui-monospace,monospace;white-space:nowrap}.lt-metrics th,.lt-metrics td{text-align:right;padding:7px 10px;border-bottom:1px solid #30434f}.lt-metrics th{font-weight:400;color:#a4b5ba}.lt-metrics td:first-child,.lt-metrics th:first-child{text-align:left;padding-left:0}.lt-metrics tr:last-child td{border-bottom:0}.lt-metrics .lt-original{color:#efbd68}.lt-metrics .lt-edited{color:#6ce1cc}.lt-cosine{margin:10px 0 0;color:#c6d0d0;font:12px/1.6 ui-monospace,monospace}.lt-caption{border-top:1px solid #30434f;padding:15px 22px;color:#a4b5ba;font-size:12px;line-height:1.65}.lt-caption p{margin:0 0 8px}.lt-caption p:last-child{margin:0}.lt-caption details{margin-top:8px}.lt-caption summary{cursor:pointer;color:#d1dbdc}.lt-prefix{white-space:pre-wrap;overflow-wrap:anywhere;margin:10px 0 0;color:#c3cdce;font:12px/1.7 ui-monospace,monospace}.lt-legend{display:flex;gap:16px;flex-wrap:wrap;margin-left:auto;font-size:12px;color:#c3cdce}.lt-legend i{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:5px}.lt-runs{display:grid;grid-template-columns:1fr 1fr;min-width:0}.lt-run{min-width:0;padding:20px 22px}.lt-run+.lt-run{border-left:1px solid #30434f}.lt-panel .lt-run h3{font:15px/1.4 system-ui,sans-serif;font-weight:500;margin:0 0 12px;color:var(--lt-color)}.lt-output{white-space:pre-wrap;overflow-wrap:anywhere;margin:0 0 13px;font:19px/1.55 Georgia,serif;min-height:145px;max-height:230px;overflow-y:auto;scrollbar-color:#486069 #101e2b}.lt-output mark{background:transparent;color:var(--lt-color);border-bottom:2px solid var(--lt-color);padding:0}.lt-output .lt-before{color:#e6ece7}.lt-output .lt-wait{font:13px/1.7 system-ui,sans-serif;color:#a4b5ba}.lt-next{padding:12px 0;border-top:1px solid #30434f;color:#d7dfdf;font-size:12px}.lt-next code{white-space:pre-wrap;color:var(--lt-color);background:#20313c;padding:2px 4px;font-size:13px}.lt-prob-title{font-size:12px;color:#a4b5ba;margin:10px 0 8px}.lt-probs{display:flex;flex-direction:column;gap:7px;min-height:150px}.lt-prob{display:grid;grid-template-columns:minmax(65px,1fr) minmax(45px,1.3fr) 56px;align-items:center;gap:10px;font:12px/1.5 ui-monospace,monospace}.lt-prob-token{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#c6d0d1}.lt-prob-token.lt-emitted{color:var(--lt-color)}.lt-prob-track{display:block;height:6px;border-radius:2px;background:#263b47;overflow:hidden}.lt-prob-fill{display:block;height:100%;background:var(--lt-color);opacity:.8}.lt-prob-number{text-align:right;color:#becbce}.lt-token-rail{display:flex;gap:4px;overflow-x:auto;padding:10px 0 6px;margin-top:8px;scrollbar-color:#486069 #101e2b}.lt-token-rail button{flex:0 0 auto;font:11px ui-monospace,monospace;white-space:pre;min-width:27px;padding:5px 6px;min-height:30px;color:#99adb4;border-color:#30434f}.lt-token-rail button[aria-current=step]{border-color:var(--lt-color);color:var(--lt-color)}.lt-token-rail button[data-past=true]{color:#d0dcda}.lt-run details{font-size:12px;color:#a4b5ba;margin-top:10px}.lt-panel details>summary{cursor:pointer;color:#c3d1d3;text-decoration:none}.lt-table-hint{display:none;margin:0 0 8px;color:#a4b5ba;font-size:11px}.lt-raw{margin:8px 0 0;font:12px/1.6 ui-monospace,monospace}.lt-empty{padding:22px;color:#a4b5ba}.lt-step-note{padding:2px 22px 15px;color:#a4b5ba;font-size:12px}.lt-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap}
  @media(max-width:700px){.lt-table-hint{display:block}.lt-two,.lt-runs{grid-template-columns:1fr}.lt-plot+.lt-plot,.lt-run+.lt-run{border-left:0;border-top:1px solid #30434f}.lt-controls{padding:13px 12px;gap:10px}.lt-panel input{width:115px}.lt-panel select{max-width:170px}.lt-prompt{padding:14px 12px 5px;font-size:15px}.lt-selection,.lt-step-note{padding-left:12px;padding-right:12px}.lt-legend{margin-left:0}.lt-caption,.lt-run{padding:14px 12px}.lt-metrics{padding:2px 12px 14px}.lt-metrics th,.lt-metrics td{padding:6px 8px}.lt-output{min-height:80px;max-height:180px;font-size:18px}.lt-probs{min-height:0}.lt-prob{grid-template-columns:minmax(75px,1fr) minmax(70px,1.5fr) 60px}.lt-token-rail{margin-top:10px}}
  `;
  function mount(kind, el, D, bus) {
    const T = D.trace;
    if (!T?.states || !T?.generation) {
      el.innerHTML = `<style>${css}</style><div class="lt-panel"><p class="lt-empty">The recorded state and generation trace is unavailable.</p></div>`;
      return () => {
        el.innerHTML = "";
      };
    }
    if (!["intervention", "generation"].includes(kind))
      throw Error(`Unknown trace view: ${kind}`);
    const maxLayer = T.states.original.xy.length - 1;
    const runs = ["original", "edited"];
    const maxStep =
      Math.max(...runs.map((run) => T.generation[run].steps.length)) - 1;
    const options = T.tokens
      .slice(T.user_start)
      .map(
        (t, i) =>
          `<option value="${T.user_start + i}">${T.user_start + i + 1} · ${escape(tokenLabel(t))}</option>`,
      )
      .join("");
    const legend = `<div class="lt-legend"><span><i style="background:${C.original}"></i>Original weights</span><span><i style="background:${C.edited}"></i>Edited weights</span></div>`;
    const prompt = `<p class="lt-prompt">Same prompt: “${escape(T.prompt)}”</p>`;
    const intervention = `<div class="lt-controls"><label>Token <select data-trace-control="token" aria-label="Measured token position">${options}</select></label><label>Layer <input data-trace-control="layer" aria-label="Measured transformer layer" type="range" min="1" max="${maxLayer}" value="19"><output data-trace-layer></output></label><button type="button" data-trace-control="layers-play" aria-pressed="false">Play layers</button>${legend}</div>${prompt}<div class="lt-selection" data-trace-selection aria-live="polite"></div><div class="lt-two"><div class="lt-plot"><canvas tabindex="0" role="img" aria-label="Measured original and edited vectors in the fixed two-dimensional basis" data-trace-canvas="plane"></canvas></div><div class="lt-plot"><canvas tabindex="0" role="img" aria-label="Projection onto the fixed direction across recorded layers for the selected token" data-trace-canvas="layers"></canvas></div></div><div class="lt-metrics"><p class="lt-table-hint">Scroll the table to see all measurements.</p><table><thead><tr><th>Measured state</th><th>Along r</th><th>Along e</th><th>Outside plane</th><th>Full norm</th></tr></thead><tbody data-trace-metrics></tbody></table><p class="lt-cosine" data-trace-cosine></p></div><div class="lt-caption"><p>Both arrows are measured states from complete forward passes of the unchanged prompt. The edited state is not the result of projecting just this one state. The weight edit changes computations throughout the model.</p><p>The fixed orthonormal basis uses the direction r measured at layer ${T.basis.source_layer} and a perpendicular axis e from the original final-prompt state at layer ${T.basis.anchor_layer}. The coordinate scale is fixed across all layers for the selected token and is shared by both runs. Selecting another token can change the scale. The table retains the norm outside the two displayed dimensions. Layer 28 includes final RMS normalization.</p><details><summary>Context available at the selected token</summary><pre class="lt-prefix" data-trace-prefix></pre></details></div>`;
    const generation = `<div class="lt-controls"><label>Generated token <input data-trace-control="step" aria-label="Generation replay step" type="range" min="0" max="${Math.max(0, maxStep)}" value="0"><output data-trace-step></output></label><button type="button" data-trace-control="play" aria-pressed="false">Play generation</button><button type="button" data-trace-control="restart">Restart</button></div>${prompt}<div class="lt-selection" data-trace-generation-note aria-live="polite"></div><div class="lt-runs">${runs.map((run) => `<section class="lt-run" data-trace-run="${run}" style="--lt-color:${C[run]}"><h3>${run === "original" ? "Original weights" : "Edited weights"}</h3><div class="lt-output" data-trace-output="${run}"></div><div class="lt-next" data-trace-next="${run}"></div><div class="lt-prob-title">Next-token probabilities at this run’s prefix</div><div class="lt-probs" data-trace-probabilities="${run}"></div><div class="lt-token-rail" data-trace-rail="${run}" aria-label="Recorded ${run} output tokens">${T.generation[run].steps.map((s, i) => `<button type="button" data-trace-step-index="${i}" title="Token ${i + 1}: ${escape(tokenLabel(s.token))}" aria-label="Replay token ${i + 1}: ${escape(tokenLabel(s.token))}">${escape(tokenLabel(s.token))}</button>`).join("")}</div><details><summary>Raw probability and exact prefix</summary><p class="lt-raw" data-trace-raw="${run}"></p><pre class="lt-prefix" data-trace-run-prefix="${run}"></pre></details></section>`).join("")}</div><div class="lt-caption"><p>This replays stored generation. It does not run the model in the browser. The first step uses the same full prompt in both conditions. After their outputs diverge, the two distributions are conditioned on different generated prefixes.</p><p>Bars show full-vocabulary softmax probabilities after the recorded generation-time processing. They are not renormalized over the displayed candidates. Raw probabilities before processing are available above. Moving a layer or token in the state views does not change these recorded replies. Playback advances every 650 milliseconds; this is a reading aid, not measured model speed.</p></div>`;
    el.innerHTML = `<style>${css}</style><div class="lt-panel" data-trace-kind="${kind}">${kind === "intervention" ? intervention : generation}</div>`;
    const events = new AbortController();
    const listen = (target, type, handler) =>
      target.addEventListener(type, handler, { signal: events.signal });
    const $ = (selector) => el.querySelector(selector);
    const all = (selector) => Array.from(el.querySelectorAll(selector));
    const state = () => {
      const s = bus.get();
      return {
        token: clamp(
          Number(s.token) || T.user_start,
          T.user_start,
          T.tokens.length - 1,
        ),
        layer: clamp(Number(s.layer) || 19, 1, maxLayer),
        step: clamp(Number(s.traceStep) || 0, 0, Math.max(0, maxStep)),
      };
    };
    let frame = 0,
      timer = 0,
      layerTimer = 0,
      destroyed = false,
      layerHits = [],
      active = true,
      lastSelection = "";
    const set = (patch) => bus.set(patch);
    const text = (ctx, x, y, s, col = C.muted, size = 12, align = "left") => {
      ctx.fillStyle = col;
      ctx.font = `${size}px system-ui,sans-serif`;
      ctx.textAlign = align;
      ctx.textBaseline = "middle";
      ctx.fillText(s, x, y);
    };
    const line = (ctx, x, y, X, Y, color = C.grid, width = 1, dash = []) => {
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(X, Y);
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.setLineDash(dash);
      ctx.stroke();
      ctx.setLineDash([]);
    };
    const dot = (ctx, x, y, r, color) => {
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
    };
    const arrow = (ctx, a, b, color) => {
      line(ctx, ...a, ...b, color, 2.2);
      const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
      ctx.beginPath();
      ctx.moveTo(...b);
      ctx.lineTo(
        b[0] - 9 * Math.cos(angle - 0.35),
        b[1] - 9 * Math.sin(angle - 0.35),
      );
      ctx.lineTo(
        b[0] - 9 * Math.cos(angle + 0.35),
        b[1] - 9 * Math.sin(angle + 0.35),
      );
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.fill();
    };
    const prepare = (canvas, height) => {
      const width = Math.max(280, canvas.parentElement.clientWidth),
        dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      canvas.style.height = `${height}px`;
      const ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);
      return { ctx, width, height };
    };
    function plane(s) {
      const { ctx, width, height } = prepare(
        $('[data-trace-canvas="plane"]'),
        350,
      );
      const a = T.states.original.xy[s.layer][s.token],
        b = T.states.edited.xy[s.layer][s.token];
      const left = 48,
        right = 25,
        top = 53,
        bottom = 43,
        plotWidth = width - left - right,
        plotHeight = height - top - bottom;
      const points = runs.flatMap((run) =>
        T.states[run].xy.slice(1).map((layer) => layer[s.token]),
      );
      const minX = Math.min(0, ...points.map((p) => p[0])),
        maxX = Math.max(0, ...points.map((p) => p[0])),
        minY = Math.min(0, ...points.map((p) => p[1])),
        maxY = Math.max(0, ...points.map((p) => p[1]));
      const unit =
        Math.max((maxX - minX) / plotWidth, (maxY - minY) / plotHeight, 1e-6) *
        1.26;
      const middleX = (minX + maxX) / 2,
        middleY = (minY + maxY) / 2;
      const p = ([x, y]) => [
        left + plotWidth / 2 + (x - middleX) / unit,
        top + plotHeight / 2 - (y - middleY) / unit,
      ];
      const origin = p([0, 0]),
        pa = p(a),
        pb = p(b);
      text(ctx, 18, 24, "Measured state coordinates", C.ink, 12);
      const step = niceStep(Math.max(maxX - minX, maxY - minY, 1e-5) / 4);
      const xmin = middleX - (plotWidth * unit) / 2,
        xmax = middleX + (plotWidth * unit) / 2,
        ymin = middleY - (plotHeight * unit) / 2,
        ymax = middleY + (plotHeight * unit) / 2;
      for (let v = Math.ceil(xmin / step) * step; v <= xmax; v += step) {
        const [x] = p([v, 0]);
        line(ctx, x, top, x, height - bottom, C.grid, 0.6);
        text(
          ctx,
          x,
          height - bottom + 18,
          number(v, step < 1 ? 2 : 0),
          C.muted,
          10,
          "center",
        );
      }
      for (let v = Math.ceil(ymin / step) * step; v <= ymax; v += step) {
        const [, y] = p([0, v]);
        line(ctx, left, y, width - right, y, C.grid, 0.6);
        text(
          ctx,
          left - 8,
          y,
          number(v, step < 1 ? 2 : 0),
          C.muted,
          10,
          "right",
        );
      }
      line(ctx, left, origin[1], width - right, origin[1], "#68808a", 1);
      line(ctx, origin[0], top, origin[0], height - bottom, "#68808a", 1);
      arrow(ctx, origin, pa, C.original);
      arrow(ctx, origin, pb, C.edited);
      line(ctx, ...pa, ...pb, "#c5d2cf", 1, [3, 4]);
      dot(ctx, ...pa, 5, C.original);
      dot(ctx, ...pb, 4, C.edited);
      text(ctx, width - right, height - 12, "Along r", C.muted, 11, "right");
      text(ctx, left, top - 15, "Along e", C.muted, 11);
      text(
        ctx,
        18,
        height - 12,
        "Equal units · scale fixed across layers",
        C.muted,
        10,
      );
    }
    function niceStep(x) {
      const scale = 10 ** Math.floor(Math.log10(Math.max(x, 1e-12)));
      const part = x / scale;
      return (part <= 1 ? 1 : part <= 2 ? 2 : part <= 5 ? 5 : 10) * scale;
    }
    function layerPlot(s) {
      const { ctx, width, height } = prepare(
          $('[data-trace-canvas="layers"]'),
          350,
        ),
        left = 49,
        right = 22,
        top = 54,
        bottom = 53;
      const values = runs.map((run) =>
        T.states[run].xy.slice(1).map((layer) => layer[s.token][0]),
      );
      let low = Math.min(0, ...values.flat()),
        high = Math.max(0, ...values.flat());
      if (high - low < 1e-8) {
        low -= 1;
        high += 1;
      }
      const pad = (high - low) * 0.1;
      low -= pad;
      high += pad;
      const X = (l) =>
          left + ((l - 1) / (maxLayer - 1)) * (width - left - right),
        Y = (v) =>
          height -
          bottom -
          ((v - low) / (high - low)) * (height - top - bottom);
      text(ctx, 18, 24, "Same token through the layers", C.ink, 12);
      text(ctx, left, top - 15, "Coordinate along r", C.muted, 11);
      for (let j = 0; j < 5; j++) {
        const v = low + ((high - low) * j) / 4;
        line(ctx, left, Y(v), width - right, Y(v), C.grid, 0.7);
        text(ctx, left - 8, Y(v), number(v, 2), C.muted, 10, "right");
      }
      layerHits = [];
      runs.forEach((run, k) =>
        values[k].forEach((v, i) => {
          if (i)
            line(ctx, X(i), Y(values[k][i - 1]), X(i + 1), Y(v), C[run], 2);
          dot(ctx, X(i + 1), Y(v), i + 1 === s.layer ? 5 : 2, C[run]);
          layerHits.push({ x: X(i + 1), layer: i + 1 });
        }),
      );
      line(
        ctx,
        X(s.layer),
        top,
        X(s.layer),
        height - bottom,
        "#c7d1cd",
        1,
        [3, 4],
      );
      for (const layer of [1, 7, 14, 21, 28])
        if (layer <= maxLayer)
          text(
            ctx,
            X(layer),
            height - bottom + 20,
            String(layer),
            C.muted,
            10,
            "center",
          );
      text(
        ctx,
        width / 2,
        height - 13,
        "Recorded layer · 28 includes final norm",
        C.muted,
        10,
        "center",
      );
    }
    function renderIntervention(s) {
      $('[data-trace-control="layer"]').value = s.layer;
      $('[data-trace-control="token"]').value = s.token;
      $("[data-trace-layer]").textContent = layerLabel(s.layer);
      $("[data-trace-selection]").textContent =
        `Prompt token ${s.token + 1}: ${JSON.stringify(tokenLabel(T.tokens[s.token]))} · layer ${layerLabel(s.layer)}`;
      plane(s);
      layerPlot(s);
      $("[data-trace-metrics]").innerHTML = runs
        .map((run) => {
          const r = T.states[run],
            xy = r.xy[s.layer][s.token];
          return `<tr><td class="lt-${run}">${run === "original" ? "Original" : "Edited"}</td><td data-trace-value="${run}-x">${number(xy[0])}</td><td data-trace-value="${run}-y">${number(xy[1])}</td><td data-trace-value="${run}-outside">${number(r.outside_norm[s.layer][s.token])}</td><td data-trace-value="${run}-norm">${number(r.norm[s.layer][s.token])}</td></tr>`;
        })
        .join("");
      $("[data-trace-cosine]").textContent =
        `Full-state cosine similarity: ${number(T.states.cosine[s.layer][s.token], 6)}. This uses every hidden dimension.`;
      $("[data-trace-prefix]").textContent = T.tokens
        .slice(0, s.token + 1)
        .join("");
      for (const canvas of all("canvas"))
        canvas.setAttribute(
          "aria-label",
          `${canvas.dataset.traceCanvas === "plane" ? "Measured original and edited vectors" : "Measured projections through all layers"}. Token ${s.token + 1} ${tokenLabel(T.tokens[s.token])}, selected layer ${layerLabel(s.layer)}. Original coordinate ${number(T.states.original.xy[s.layer][s.token][0])}, edited ${number(T.states.edited.xy[s.layer][s.token][0])}.`,
        );
    }
    function renderGeneration(s) {
      $('[data-trace-control="step"]').value = s.step;
      $("[data-trace-step]").textContent = `${s.step + 1} / ${maxStep + 1}`;
      const shared =
        s.step === 0 ||
        T.generation.original.steps[s.step - 1]?.decoded_prefix ===
          T.generation.edited.steps[s.step - 1]?.decoded_prefix;
      $("[data-trace-generation-note]").textContent = shared
        ? `Step ${s.step + 1}: both models are predicting from the same prefix.`
        : `Step ${s.step + 1}: each model is predicting from its own generated prefix.`;
      runs.forEach((run) => {
        const g = T.generation[run],
          item = g.steps[s.step],
          prior = s.step
            ? g.steps[Math.min(s.step - 1, g.steps.length - 1)]
                ?.decoded_prefix || ""
            : "";
        const output = $(`[data-trace-output="${run}"]`);
        if (!item) {
          output.textContent = g.text;
          $(`[data-trace-next="${run}"]`).textContent =
            `${g.steps.at(-1)?.is_eos ? "This run emitted its end-of-sequence token after" : "This recording stops after"} ${g.steps.length} tokens.`;
          $(`[data-trace-probabilities="${run}"]`).innerHTML = "";
          $(`[data-trace-raw="${run}"]`).textContent =
            "No next-token measurement at this replay step.";
          $(`[data-trace-run-prefix="${run}"]`).textContent =
            T.prompt + "\n\n" + g.text;
        } else {
          const current = item.decoded_prefix ?? "",
            compatible = current.startsWith(prior),
            suffix = compatible ? current.slice(prior.length) : current;
          output.innerHTML = compatible
            ? `<span class="lt-before">${escape(prior)}</span><mark>${escape(suffix) || escape(tokenLabel(item.token))}</mark>`
            : `<mark>${escape(current)}</mark>`;
          $(`[data-trace-next="${run}"]`).innerHTML =
            `Emitted <code>${escape(tokenLabel(item.token))}</code> · ${percent(item.probability)}${item.is_eos ? " · end-of-sequence token" : ""}`;
          const top = item.top.slice(0, 6);
          $(`[data-trace-probabilities="${run}"]`).innerHTML = top
            .map(
              (t) =>
                `<div class="lt-prob" data-trace-candidate="${t.id}"><span class="lt-prob-token ${t.id === item.id ? "lt-emitted" : ""}" title="${escape(t.token)}${t.id === item.id ? " (emitted)" : ""}">${escape(tokenLabel(t.token))}</span><span class="lt-prob-track" role="img" aria-label="${escape(tokenLabel(t.token))}: ${percent(t.probability)}"><span class="lt-prob-fill" style="width:${clamp(t.probability * 100, 0, 100)}%"></span></span><span class="lt-prob-number">${percent(t.probability)}</span></div>`,
            )
            .join("");
          $(`[data-trace-raw="${run}"]`).textContent =
            `Emitted token raw probability: ${percent(item.raw_probability)}. After generation-time processing: ${percent(item.probability)}.`;
          $(`[data-trace-run-prefix="${run}"]`).textContent =
            `Full input prompt:\n${T.tokens.join("")}\n\nGenerated prefix before step ${s.step + 1}:\n${prior || "(none)"}`;
        }
        const rail = $(`[data-trace-rail="${run}"]`);
        rail.querySelectorAll("button").forEach((button, i) => {
          button.setAttribute("aria-current", i === s.step ? "step" : "false");
          button.dataset.past = i < s.step ? "true" : "false";
        });
        const selected = rail.querySelector('[aria-current="step"]');
        if (selected) {
          const left = selected.offsetLeft - rail.offsetLeft;
          if (
            left < rail.scrollLeft ||
            left + selected.offsetWidth > rail.scrollLeft + rail.clientWidth
          )
            rail.scrollLeft = Math.max(0, left - rail.clientWidth * 0.45);
        }
        output.scrollTop = output.scrollHeight;
      });
    }
    function render() {
      if (destroyed) return;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        if (destroyed) return;
        const s = state();
        if (kind === "intervention") renderIntervention(s);
        else renderGeneration(s);
      });
    }
    function stop() {
      clearInterval(timer);
      timer = 0;
      const b = $('[data-trace-control="play"]');
      if (b) {
        b.textContent = "Play generation";
        b.setAttribute("aria-pressed", "false");
      }
    }
    function stopLayers() {
      clearInterval(layerTimer);
      layerTimer = 0;
      const b = $('[data-trace-control="layers-play"]');
      if (b) {
        b.textContent = "Play layers";
        b.setAttribute("aria-pressed", "false");
      }
    }
    listen(el, "input", (e) => {
      const control = e.target.dataset.traceControl;
      if (control === "token") set({ token: +e.target.value });
      if (control === "layer") set({ layer: +e.target.value });
      if (control === "step") {
        stop();
        set({ traceStep: +e.target.value });
      }
    });
    listen(el, "change", (e) => {
      if (e.target.dataset.traceControl === "token")
        set({ token: +e.target.value });
    });
    listen(el, "click", (e) => {
      const token = e.target.closest("[data-trace-step-index]");
      if (token) {
        stop();
        set({ traceStep: +token.dataset.traceStepIndex });
        return;
      }
      const button = e.target.closest("[data-trace-control]");
      if (!button) return;
      if (button.dataset.traceControl === "restart") {
        stop();
        set({ traceStep: 0 });
      }
      if (button.dataset.traceControl === "play") {
        if (timer) {
          stop();
          return;
        }
        if (state().step === maxStep) set({ traceStep: 0 });
        button.textContent = "Pause generation";
        button.setAttribute("aria-pressed", "true");
        timer = setInterval(() => {
          if (!active) return;
          const s = state();
          if (s.step >= maxStep) {
            stop();
            return;
          }
          set({ traceStep: s.step + 1 });
        }, 650);
      }
      if (button.dataset.traceControl === "layers-play") {
        if (layerTimer) {
          stopLayers();
          return;
        }
        button.textContent = "Pause layers";
        button.setAttribute("aria-pressed", "true");
        layerTimer = setInterval(() => {
          if (active) set({ layer: (state().layer % maxLayer) + 1 });
        }, 500);
      }
    });
    for (const canvas of all("canvas")) {
      listen(canvas, "keydown", (e) => {
        if (
          ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)
        ) {
          e.preventDefault();
          const delta = e.key === "ArrowRight" || e.key === "ArrowUp" ? 1 : -1;
          set({ layer: clamp(state().layer + delta, 1, maxLayer) });
        }
      });
      if (canvas.dataset.traceCanvas === "layers")
        listen(canvas, "pointerdown", (e) => {
          if (!layerHits.length) return;
          const r = canvas.getBoundingClientRect(),
            x = e.clientX - r.left,
            hit = layerHits.reduce((a, b) =>
              Math.abs(a.x - x) < Math.abs(b.x - x) ? a : b,
            );
          set({ layer: hit.layer });
        });
    }
    const onState = () => {
      const s = state(),
        key =
          kind === "intervention" ? `${s.layer}:${s.token}` : String(s.step);
      if (key !== lastSelection) {
        lastSelection = key;
        render();
      }
    };
    const unsubscribe = bus.subscribe(onState),
      resize = new ResizeObserver(render),
      observer = new IntersectionObserver(
        ([entry]) => (active = entry.isIntersecting),
      );
    resize.observe(el);
    observer.observe(el);
    onState();
    return () => {
      destroyed = true;
      events.abort();
      cancelAnimationFrame(frame);
      stop();
      stopLayers();
      resize.disconnect();
      observer.disconnect();
      unsubscribe?.();
      el.innerHTML = "";
    };
  }
  window.LabTrace = { mount };
})();
