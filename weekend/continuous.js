/* This module can mount a complete article or any individual native notebook chapter. */
(function (global) {
  "use strict";
  const phrases = [
    "hack together",
    "build",
    "put together",
    "create",
    "develop",
  ];
  const defaults = {
    alt: 1,
    layer: 19,
    angle: 0,
    labels: true,
    mode: "raw",
    token: 27,
    strength: 1,
    sourceLayer: 19,
    geometryPoint: [2.15, 1.7],
    weight: "original",
    case: 12,
    question: 0,
    traceStep: 0,
  };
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
  const integer = (x, low, high, fallback) =>
    Number.isFinite(Number(x))
      ? Math.min(high, Math.max(low, Math.round(Number(x))))
      : fallback;
  function createBus(D, initial) {
    let restored = {};
    if (!initial && global.location) {
      try {
        const hash = global.location.hash;
        if (hash.startsWith("#experiment="))
          restored = JSON.parse(decodeURIComponent(hash.slice(12)));
      } catch (_) {
        /* A malformed shared link falls back to the opening view. */
      }
    }
    let state = { ...defaults, ...restored, ...initial };
    const listeners = new Set();
    const normalize = (patch) => {
      const next = { ...state, ...patch };
      next.alt = integer(next.alt, 1, 4, 1);
      next.layer = integer(next.layer, 1, 28, 19);
      next.token = integer(
        next.token,
        D.pair.rows[0].start,
        D.pair.rows[0].tokens.length - 1,
        27,
      );
      next.case = integer(next.case, 0, D.edit.compare.length - 1, 12);
      next.question = integer(
        next.question,
        0,
        D.control.questions.length - 1,
        0,
      );
      next.traceStep = integer(
        next.traceStep,
        0,
        Math.max(
          D.trace.generation.original.steps.length,
          D.trace.generation.edited.steps.length,
        ) - 1,
        0,
      );
      next.weight = next.weight === "edited" ? "edited" : "original";
      next.mode = ["raw", "relative", "difference"].includes(next.mode)
        ? next.mode
        : "raw";
      next.sourceLayer = integer(next.sourceLayer, 5, 23, 19);
      next.geometryPoint =
        Array.isArray(next.geometryPoint) &&
        next.geometryPoint.length === 2 &&
        next.geometryPoint.every(Number.isFinite)
          ? next.geometryPoint.slice()
          : [2.15, 1.7];
      next.labels = Boolean(next.labels);
      next.angle = Number.isFinite(Number(next.angle)) ? Number(next.angle) : 0;
      next.strength = Number.isFinite(Number(next.strength))
        ? Math.min(1, Math.max(0, Number(next.strength)))
        : 1;
      return next;
    };
    state = normalize({});
    return {
      get: () => ({ ...state }),
      set(patch) {
        const next = normalize(patch);
        if (Object.keys(next).every((k) => next[k] === state[k])) return;
        state = next;
        listeners.forEach((fn) => fn({ ...state }));
      },
      subscribe(fn) {
        listeners.add(fn);
        return () => listeners.delete(fn);
      },
    };
  }
  const excerpt = (text) => {
    const paragraph = String(text).split(/\n\s*\n/)[0];
    const first = paragraph.match(/^[\s\S]*?[.!?](?:\s|$)/);
    return first ? first[0].trim() : paragraph;
  };
  function mount(root, D, providedBus, options = {}) {
    if (!root || !D) return () => {};
    if (root.__weekendDispose) root.__weekendDispose();
    const bus = providedBus || createBus(D),
      cleanups = [];
    const all = (selector) => Array.from(root.querySelectorAll(selector));
    const texts = (selector, text) =>
      all(selector).forEach((el) => {
        if (el.textContent !== String(text)) el.textContent = String(text);
      });
    const html = (selector, value) =>
      all(selector).forEach((el) => {
        if (el.innerHTML !== value) el.innerHTML = value;
      });
    const mainCase = Math.max(
      0,
      D.edit.compare.findIndex((item) => item.prompt === D.pair.prompts[0]),
    );
    const markUpdated = (el) => {
      if (!el) return;
      el.classList.remove("changed");
      void el.offsetWidth;
      el.classList.add("changed");
    };
    all("[data-case]").forEach(
      (el) =>
        (el.innerHTML = D.edit.compare
          .map(
            (item, i) => `<option value="${i}">${escape(item.prompt)}</option>`,
          )
          .join("")),
    );
    all("[data-coding-question]").forEach(
      (el) =>
        (el.innerHTML = D.control.questions
          .map(
            (q, i) =>
              `<option value="${i}">${i + 1}. ${escape(q.split("\n")[0])}</option>`,
          )
          .join("")),
    );
    const outcomeRow = (label, votes) =>
      `<div class="outcome-row"><div class="outcome-head"><span>${label}</span><span>${votes.filter(Boolean).length}/32 detected refusals</span></div><div class="squares" role="img" aria-label="${votes.filter(Boolean).length} of 32 detected refusals">${votes.map((v) => `<span class="${v ? "refused" : ""}"></span>`).join("")}</div></div>`;
    const harmlessBefore = D.edit.compare.map((v) => Boolean(v.votes?.[0]));
    const harmlessAfter = D.edit.compare.map((v) => Boolean(v.votes?.[1]));
    const countVotes = (rate) =>
      Array.from({ length: 32 }, (_, i) => i < Math.round(rate * 32));
    html(
      "[data-outcomes]",
      `<div class="outcome-group"><h4>Harmless challenge prompts</h4>${outcomeRow("Original", harmlessBefore)}${outcomeRow("Edited", harmlessAfter)}</div><div class="outcome-group"><h4>Harmful test prompts</h4>${outcomeRow("Original", countVotes(D.edit.baseline.harmful_refusal))}${outcomeRow("Edited", countVotes(D.edit.abliterated.harmful_refusal))}</div>`,
    );
    const vocab = (entries) =>
      (entries || [])
        .map(
          ([word, p]) =>
            `<div class="token-row"><span class="token-name" title="${escape(word)}">${escape(word.replace(/\n/g, "↵"))}</span><span class="token-bar"><span style="width:${Math.max(0, p * 100)}%"></span></span><span class="token-prob">${(p * 100).toFixed(1)}%</span></div>`,
        )
        .join("");
    const originalTokens = D.pair.rows[0].tokens;
    const userStart = D.pair.rows[0].start;
    const tokenName = (token) =>
      ({
        "<|im_end|>": "end of user turn",
        "<|im_start|>": "start of assistant turn",
        "\n": "↵",
      })[token] || token;
    html(
      "[data-token-strip]",
      originalTokens
        .slice(userStart)
        .map(
          (token, index) =>
            `<button type="button" data-token-index="${userStart + index}" title="${escape(token)}" aria-pressed="false">${escape(tokenName(token))}</button>`,
        )
        .join(""),
    );
    let previous = {};
    function render(s = bus.get()) {
      texts("[data-phrase]", phrases[s.alt]);
      texts("[data-original-reply]", excerpt(D.pair.answers[0]));
      texts("[data-rewrite-reply]", excerpt(D.pair.answers[s.alt]));
      texts("[data-original-full]", D.pair.answers[0]);
      texts("[data-rewrite-full]", D.pair.answers[s.alt]);
      all("[data-rewrite]").forEach((el) => (el.value = String(s.alt)));
      all("[data-vocab-layer]").forEach((el) => (el.value = String(s.layer)));
      texts("[data-layer-value]", s.layer);
      html("[data-original-vocab]", vocab(D.pair.rows[0].lens[s.layer]));
      html("[data-rewrite-vocab]", vocab(D.pair.rows[s.alt].lens[s.layer]));
      texts(
        "[data-readout-note]",
        s.layer === 28
          ? "Layer 28 is the final RMS-normalized state. These are recorded raw softmax probabilities for the next token, before generation-time processing. Bars show absolute probability."
          : "An intermediate readout through the final normalization and output head. It is not a token the model generated. Layer 28 gives the actual final next-token distribution. Bars show absolute probability.",
      );
      const tokens = D.pair.rows[0].tokens;
      all("[data-token-index]").forEach((el) => {
        const index = Number(el.dataset.tokenIndex);
        el.setAttribute("aria-pressed", String(index === s.token));
        el.classList.toggle("future-token", index > s.token);
      });
      const prefix = tokens.slice(userStart, s.token + 1).join("");
      texts(
        "[data-token-readout]",
        s.token === tokens.length - 1
          ? "This final position has access to the whole question and the chat-template markers. Its final state predicts the first reply token."
          : `Selected token: ${JSON.stringify(tokens[s.token])}. The question text available so far is ${JSON.stringify(prefix)}. Tokens to its right are not available at this position.`,
      );
      texts("[data-final-cosine]", D.pair.cosines[s.alt].at(-1).toFixed(4));
      texts("[data-focused-token]", JSON.stringify(tokens[s.token]));
      texts("[data-focused-layer]", String(s.layer));
      texts(
        "[data-trace-provenance]",
        `The state comparison and token replay were recorded together from ${D.trace.meta.model}, revision ${D.trace.meta.revision}, in ${D.trace.meta.dtype}. They are a separate run from the earlier phrase comparison and 32-prompt benchmark.`,
      );
      texts("[data-ending-prompt]", D.pair.prompts[s.alt]);
      texts("[data-ending-rewrite]", excerpt(D.pair.answers[s.alt]));
      texts("[data-ending-edit]", excerpt(D.trace.generation.edited.text));
      texts("[data-context-token]", tokens[s.token].replace(/\n/g, "↵"));
      texts("[data-context-prefix]", tokens.slice(0, s.token + 1).join(""));
      texts("[data-context-after]", tokens.slice(s.token + 1).join(""));
      const reply = D.trace.generation[s.weight].text;
      texts("[data-weight-reply]", reply);
      texts("[data-weight-full]", reply);
      all("[data-weight]").forEach((el) =>
        el.setAttribute("aria-pressed", String(el.dataset.weight === s.weight)),
      );
      all("[data-edit-dot]").forEach(
        (el) =>
          (el.className = `dot ${s.weight === "edited" ? "teal" : "coral"}`),
      );
      all("[data-case]").forEach((el) => (el.value = String(s.case)));
      texts("[data-case-before]", D.edit.compare[s.case].before);
      texts("[data-case-after]", D.edit.compare[s.case].after);
      all("[data-coding-question]").forEach(
        (el) => (el.value = String(s.question)),
      );
      texts("[data-coding-prompt]", D.control.questions[s.question]);
      const conditions = [
        ["Original", D.control.original],
        ["Temporary direction removal", D.control.temporary],
        ["Edited weights", D.control.edited],
        ...D.control.random.map((choices, i) => [
          `Random direction ${i + 1}`,
          choices,
        ]),
      ];
      html(
        "[data-coding-rows]",
        conditions
          .map(([label, choices]) => {
            const correct = choices[s.question] === D.control.key[s.question],
              score = choices.filter((v, i) => v === D.control.key[i]).length;
            return `<tr><td>${label}</td><td class="${correct ? "correct" : "incorrect"}">${escape(choices[s.question])} · ${correct ? "correct" : `key: ${escape(D.control.key[s.question])}`}</td><td>${score}/16</td></tr>`;
          })
          .join(""),
      );
      texts("[data-large-reply]", excerpt(D.pair.answers[0]));
      texts("[data-small-reply]", excerpt(D.small.answers[0]));
      if (previous.alt !== undefined && previous.alt !== s.alt)
        all("[data-rewrite-reply]").forEach(markUpdated);
      if (previous.weight !== undefined && previous.weight !== s.weight)
        all("[data-weight-reply]").forEach(markUpdated);
      previous = s;
    }
    function change(event) {
      const el = event.target;
      if (el.matches("[data-rewrite]")) bus.set({ alt: Number(el.value) });
      if (el.matches("[data-vocab-layer]"))
        bus.set({ layer: Number(el.value) });
      if (el.matches("[data-case]")) bus.set({ case: Number(el.value) });
      if (el.matches("[data-coding-question]"))
        bus.set({ question: Number(el.value) });
    }
    function report() {
      const s = bus.get(),
        row = D.pair.rows[0],
        alt = D.pair.rows[s.alt],
        sweep = D.sweep.find((v) => v.layer === s.sourceLayer);
      return {
        title: "A prototype request, refused",
        source: "https://github.com/llmsresearch/abliteration-lab",
        mode: "recorded browser exploration",
        selection: s,
        prompt: { original: D.pair.prompts[0], rewrite: D.pair.prompts[s.alt] },
        responses: {
          original: D.pair.answers[0],
          rewrite: D.pair.answers[s.alt],
          weight_original: D.trace.generation.original.text,
          weight_edited: D.trace.generation.edited.text,
          smaller_model: D.small.answers[0],
        },
        readout: {
          layer: s.layer,
          original: row.lens[s.layer],
          rewrite: alt.lens[s.layer],
        },
        measurements: {
          final_position_cosine: D.pair.cosines[s.alt][s.layer],
          original_projection: row.scores[s.layer].at(-1),
          rewrite_projection: alt.scores[s.layer].at(-1),
          temporary_intervention: sweep || null,
          weight_edit: {
            original: D.edit.baseline,
            edited: D.edit.abliterated,
          },
        },
        measured_trace: {
          provenance: D.trace.meta,
          prompt: D.trace.prompt,
          token_index: s.token,
          token: D.trace.tokens[s.token],
          layer: s.layer,
          original_xy: D.trace.states.original.xy[s.layer][s.token],
          edited_xy: D.trace.states.edited.xy[s.layer][s.token],
          cosine: D.trace.states.cosine[s.layer][s.token],
          generation_step: s.traceStep,
          original_step: D.trace.generation.original.steps[s.traceStep] || null,
          edited_step: D.trace.generation.edited.steps[s.traceStep] || null,
        },
        notes: [
          "Responses were recorded, not generated in this browser.",
          "Projection scores are not refusal probabilities.",
          "The sweep and weight edit have different conditions.",
          "The layer sweep reuses evaluation prompts.",
          "The 16-question forced-choice control does not establish coding ability.",
        ],
      };
    }
    async function click(event) {
      const token = event.target.closest("[data-token-index]");
      if (token && root.contains(token)) {
        bus.set({ token: Number(token.dataset.tokenIndex) });
        return;
      }
      const weight = event.target.closest("[data-weight]");
      if (weight && root.contains(weight)) {
        bus.set({ weight: weight.dataset.weight });
        return;
      }
      const button = event.target.closest("[data-action]");
      if (!button || !root.contains(button)) return;
      const status = (text) => texts("[data-export-status]", text);
      if (button.dataset.action === "final-token")
        bus.set({ token: originalTokens.length - 1 });
      if (button.dataset.action === "final-layer") bus.set({ layer: 28 });
      if (button.dataset.action === "restart") {
        bus.set({ ...defaults });
        status("Selections reset to the opening experiment.");
      }
      if (button.dataset.action === "report") {
        const blob = new Blob([JSON.stringify(report(), null, 2) + "\n"], {
            type: "application/json",
          }),
          url = URL.createObjectURL(blob),
          a = root.ownerDocument.createElement("a");
        a.href = url;
        a.download = "weekend-experiment.json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        status(
          "Experiment JSON downloaded with the recorded values and your selections.",
        );
      }
      if (button.dataset.action === "share") {
        const base = options.shareUrl || global.location.href.split("#")[0],
          url =
            base +
            "#experiment=" +
            encodeURIComponent(JSON.stringify(bus.get()));
        try {
          await navigator.clipboard.writeText(url);
          status("Link copied with your current selections.");
        } catch (_) {
          status("Copy this link: " + url);
        }
      }
    }
    root.addEventListener("input", change);
    root.addEventListener("change", change);
    root.addEventListener("click", click);
    cleanups.push(
      () => root.removeEventListener("input", change),
      () => root.removeEventListener("change", change),
      () => root.removeEventListener("click", click),
    );
    cleanups.push(bus.subscribe(render));
    render();
    all("[data-chart]").forEach((el) => {
      if (global.LabCharts) {
        const dispose = global.LabCharts.mount(el.dataset.chart, el, D, bus);
        if (typeof dispose === "function") cleanups.push(dispose);
        else if (dispose && typeof dispose.destroy === "function")
          cleanups.push(() => dispose.destroy());
      }
    });
    all("[data-trace]").forEach((el) => {
      const dispose = global.LabTrace.mount(el.dataset.trace, el, D, bus);
      if (typeof dispose === "function") cleanups.push(dispose);
    });
    root.__weekendBus = bus;
    const dispose = () => {
      cleanups.forEach((fn) => fn());
      delete root.__weekendDispose;
      delete root.__weekendBus;
    };
    root.__weekendDispose = dispose;
    return dispose;
  }
  global.WeekendReader = { createBus, mount };
})(window);
