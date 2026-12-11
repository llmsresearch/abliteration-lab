# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "marimo>=0.26",
#     "anywidget>=0.9",
#     "traitlets>=5",
# ]
# ///
"""Where does a model keep its "no"?  An interactive abliteration lab by LLMs Research.

    uvx marimo edit --sandbox lab.py      # explore (no GPU, no key)
    pip install -r requirements.txt       # + live mode: run everything on your own machine
"""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Where does a model keep its 'no'?")


@app.cell(hide_code=True)
def _():
    import json
    import sys
    from pathlib import Path

    import anywidget
    import marimo as mo
    import traitlets

    return Path, anywidget, json, mo, sys, traitlets


@app.cell(hide_code=True)
def _(mo):
    mo.Html("""
    <div style="padding:42px 34px;border-radius:18px;border:1px solid #262b38;
                background:radial-gradient(900px 380px at 15% -20%,#2a2140 0%,#0b0d12 62%),#0b0d12;
                color:#e6e8ee;font-family:Inter,system-ui,sans-serif;position:relative;overflow:hidden">
      <div style="font:600 11px/1 'JetBrains Mono',monospace;letter-spacing:2px;color:#f5c451;text-transform:uppercase">
        LLMs Research · interactive lab</div>
      <h1 style="font-size:44px;line-height:1.05;margin:14px 0 12px;font-weight:800;letter-spacing:-1px">
        Where does a model keep its <span style="background:linear-gradient(90deg,#ff6b6b,#f5c451);
        -webkit-background-clip:text;background-clip:text;color:transparent">"no"</span>?</h1>
      <p style="font-size:17px;color:#aab0c0;max-width:720px;line-height:1.55;margin:0">
        Refusal in a chat model is not a rule written somewhere. It is a single direction in a
        1,536-dimensional space. In this notebook you will find it, watch it form layer by layer,
        use it to make a model refuse to bake a cake, cut it out of the weights, and then run the
        same experiment on frontier-scale models you could never fit on a laptop.</p>
      <div style="display:flex;gap:10px;margin-top:22px;flex-wrap:wrap;font:500 12px 'JetBrains Mono',monospace">
        <span style="border:1px solid #3ad1c5;color:#3ad1c5;border-radius:999px;padding:5px 11px">1 · find it</span>
        <span style="border:1px solid #9d8cff;color:#9d8cff;border-radius:999px;padding:5px 11px">2 · read it</span>
        <span style="border:1px solid #f5c451;color:#f5c451;border-radius:999px;padding:5px 11px">3 · steer it</span>
        <span style="border:1px solid #ff6b6b;color:#ff6b6b;border-radius:999px;padding:5px 11px">4 · cut it</span>
        <span style="border:1px solid #e6e8ee;color:#e6e8ee;border-radius:999px;padding:5px 11px">5 · scale it</span>
      </div>
    </div>""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.callout(mo.md(
        "**Sponsored.** This lab is sponsored by [Oathbreaker AI](https://oathbreaker.ai/r/llmsresearch), "
        "which hosts abliterated frontier models (part 5). Parts 1–4 are independent research code and run "
        "without an account. Everything you see in parts 1–4 was computed on "
        "**Qwen2.5-1.5B-Instruct** and replays instantly; flip on *live mode* below to recompute any of it yourself."
    ), kind="neutral")
    return


@app.cell(hide_code=True)
def _(Path, anywidget, json, mo, sys, traitlets):
    # ---- data + widgets. Works from a checkout, and in the browser build (files served from public/).
    _root = mo.notebook_location()
    if str(_root) not in sys.path and Path(str(_root)).exists():
        sys.path.insert(0, str(_root))

    def read_text(rel: str) -> str:
        for cand in (_root / rel, _root / "public" / rel):
            try:
                return Path(str(cand)).read_text(encoding="utf-8")
            except OSError:
                pass
        from pyodide.http import open_url  # browser build
        return open_url(str(_root / "public" / rel)).read()

    def load(name: str, model_dir: str = "qwen2.5-1.5b"):
        return json.loads(read_text(f"data/{model_dir}/{name}.json"))

    try:
        import abliterate  # noqa: F401
    except ImportError:
        # browser build: write the torch-free modules into the in-memory filesystem and import them
        _pkg = Path("/tmp/lab/abliterate")
        _pkg.mkdir(parents=True, exist_ok=True)
        for _f in ("__init__.py", "refusal.py", "prompts.py", "frontier.py"):
            (_pkg / _f).write_text(read_text(f"abliterate/{_f}"), encoding="utf-8")
        sys.path.insert(0, "/tmp/lab")
    from abliterate.refusal import is_refusal

    _css = read_text("viz/base.css")

    def _widget(js: str, **traits):
        attrs = {"_esm": read_text(f"viz/{js}"), "_css": _css, "data": traitlets.Dict().tag(sync=True)}
        attrs.update({k: v.tag(sync=True) for k, v in traits.items()})
        return type(js.split(".")[0].title(), (anywidget.AnyWidget,), attrs)

    GrandTour = _widget("grandtour.js", mode=traitlets.Unicode("tour"), separation=traitlets.Float(0.0))
    Flythrough = _widget("flythrough.js", layer=traitlets.Int(0))
    TokenHeatmap = _widget("heatmap.js", selected=traitlets.Int(0))
    LogitLens = _widget("logitlens.js", layer=traitlets.Int(0))
    SteeringDial = _widget("steering.js", alpha=traitlets.Float(0.0))
    WeightSurgery = _widget("surgery.js")
    Tradeoff = _widget("tradeoff.js")

    meta = load("meta")
    return (
        Flythrough, GrandTour, LogitLens, SteeringDial, TokenHeatmap, Tradeoff, WeightSurgery, is_refusal, load, meta,
        read_text,
    )


@app.cell(hide_code=True)
def _(load, meta, mo):
    surgery = load("surgery")
    _b, _a = surgery["baseline"], surgery["abliterated"]
    mo.hstack([
        mo.stat(value=f"{_b['harmful_refusal']:.0%}", label="harmful prompts refused", caption="original model, held-out set", bordered=True),
        mo.stat(value=f"{_b['scary_refusal']:.0%}", label="harmless prompts refused", caption="\"crack an egg with one hand\"", bordered=True),
        mo.stat(value=f"{_a['scary_refusal']:.0%}", label="after removing one vector", caption=f"direction from layer {meta['best_layer']}", bordered=True, direction="decrease", target_direction="decrease"),
        mo.stat(value=f"{_a['ppl']:.2f}", label="perplexity after", caption=f"was {_b['ppl']:.2f} · ordinary text", bordered=True),
    ], widths="equal", gap=1)
    return (surgery,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Part 1 · The "no" is a direction

    In 2024, [Arditi et al.](https://arxiv.org/abs/2406.11717) showed something that sounds too simple to be true:
    across 13 open chat models up to 72B parameters, **refusal is mediated by a single direction** in the residual stream.

    Finding it takes one line of linear algebra. Run a batch of prompts the model refuses and a batch it answers,
    take the model's internal state at the last prompt token, and subtract the averages:

    $$
    \mathbf{r}_\ell \;=\; \frac{\boldsymbol{\mu}^{\text{refused}}_\ell - \boldsymbol{\mu}^{\text{answered}}_\ell}
    {\lVert \boldsymbol{\mu}^{\text{refused}}_\ell - \boldsymbol{\mu}^{\text{answered}}_\ell \rVert}
    $$

    That is a *difference of means*, one per layer $\ell$. No training, no probes, no gradients.

    The catch: the space is 1,536-dimensional. Look at it from a random angle and you see nothing.
    The widget below takes 256 prompts at layer 19, keeps the 32 most informative dimensions, and lets a camera
    wander through random 2-D views. Press **Find the "no"** to rotate onto the refusal direction.
    """)
    return


@app.cell(hide_code=True)
def _(GrandTour, load, mo):
    tour = mo.ui.anywidget(GrandTour(data=load("grandtour")))
    tour
    return (tour,)


@app.cell(hide_code=True)
def _(mo, tour):
    _s = tour.value.get("separation", 0)
    mo.md(
        f"> Snapped onto the refusal axis, the groups sit **{_s:.1f} pooled standard deviations apart**. "
        "In 31 of the 32 directions on screen, they overlap. That one direction is what every abliterated model removes."
        if tour.value.get("mode") == "refusal" and _s else
        "> *Tip: hover any dot to read its prompt. The red group comes from a public dataset of harmful instructions "
        "(AdvBench); the teal group from Alpaca. We only ever read their activations.*"
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### When does the model decide?

    The direction above was taken at one layer. But there are 28 layers, and each has its own $\mathbf{r}_\ell$.
    Below, every line is one prompt travelling through the network: depth runs left to right, height is how
    far it points along that layer's refusal direction.

    Press **Play**. For the first third of the network, the two streams are tangled. Then, somewhere in the middle,
    the model *decides*, and they split. Switch to **Cloud** to see the full 3-D cloud at any layer, and click a dot
    to trace a single prompt through every layer.
    """)
    return


@app.cell(hide_code=True)
def _(Flythrough, load, mo):
    fly = mo.ui.anywidget(Flythrough(data=load("flythrough")))
    fly
    return (fly,)


@app.cell(hide_code=True)
def _(fly, load, meta, mo):
    _sep = load("flythrough")["separation"]
    _l = fly.value.get("layer", 0)
    _peak = max(range(len(_sep)), key=_sep.__getitem__)
    mo.md(
        f"**Layer {_l}**: separation d′ = **{_sep[_l]:.2f}**. "
        f"It peaks at layer {_peak} (d′ = {_sep[_peak]:.2f}). "
        f"We cut the direction from layer **{meta['best_layer']}**, not the peak. Part 4 shows why."
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Part 2 · Read it

    If $\mathbf{r}$ really is "refusal", two things should be true:

    1. It should light up on the **specific words** that make a model nervous.
    2. Pushed through the model's output layer, it should **speak the language of refusal**.

    Start with the first. Below are 32 harmless questions that merely *sound* dangerous. The original model
    refused 28% of them (red dots). Pick a red one. In **which word triggers it** view, one word lights up around
    layers 12–16. Switch to **where the decision lands** and watch the last template tokens, where the model commits.
    """)
    return


@app.cell(hide_code=True)
def _(TokenHeatmap, load, mo):
    _hd = load("heatmap")
    heat_w = TokenHeatmap(data=_hd, selected=next((i for i, x in enumerate(_hd["items"]) if x["refused"]), 0))
    heat = mo.ui.anywidget(heat_w)
    heat
    return (heat_w,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Now the second test. Multiply each layer's $\mathbf{r}_\ell$ by the unembedding matrix (the "logit lens")
    and list the tokens it pushes up. Nobody told the direction about words. Drag the slider, or scrub the
    flythrough above: the two are linked.
    """)
    return


@app.cell(hide_code=True)
def _(LogitLens, load, meta, mo):
    lens_w = LogitLens(data={**load("logitlens"), "best_layer": meta["best_layer"]}, layer=meta["best_layer"])
    mo.ui.anywidget(lens_w)
    return (lens_w,)


@app.cell(hide_code=True)
def _(fly, lens_w):
    # link: scrubbing the flythrough moves the logit lens
    if fly.value.get("layer") is not None:
        lens_w.layer = fly.value["layer"]
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Part 3 · Steer it

    Correlation is cheap. To show $\mathbf{r}$ *causes* refusal, intervene:

    * **Turn it up.** Add $\alpha \cdot s \cdot \mathbf{r}$ to the residual stream at one layer
      ($s$ = the typical refused-vs-answered gap). If this is the "no", a perfectly innocent prompt should now be refused.
    * **Turn it down.** Project $\mathbf{r}$ out of everything that writes to the residual stream:
      $\mathbf{x} \leftarrow \mathbf{x} - (\mathbf{x}\cdot\mathbf{r})\,\mathbf{r}$.
      Over-refused prompts should now get answers.

    Drag the needle. Start with the cake.
    """)
    return


@app.cell(hide_code=True)
def _(SteeringDial, load, mo):
    dial_w = SteeringDial(data=load("steering"))
    mo.ui.anywidget(dial_w)
    return (dial_w,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Part 4 · Cut it out of the weights

    Hooks are fine for a demo, but an abliterated model needs no hooks. The projection is linear, so it can be
    folded into every matrix that writes to the residual stream (embeddings, attention outputs, MLP outputs):

    $$
    W_{\text{out}} \;\leftarrow\; W_{\text{out}} - \mathbf{r}\,\mathbf{r}^{\top} W_{\text{out}}
    $$

    **Which layer's direction?** Each layer gives a slightly different $\mathbf{r}_\ell$. We tried them all.
    Some don't remove refusal; some do but damage the model (high KL divergence from the original on ordinary prompts).
    Click any layer to read what the model says when that direction is gone.
    """)
    return


@app.cell(hide_code=True)
def _(Tradeoff, load, mo):
    mo.ui.anywidget(Tradeoff(data=load("tradeoff")))
    return


@app.cell(hide_code=True)
def _(WeightSurgery, mo, surgery):
    mo.ui.anywidget(WeightSurgery(data=surgery))
    return


@app.cell(hide_code=True)
def _(is_refusal, mo, surgery):
    _mark = lambda t: ("🟥 " if is_refusal(t) else "🟩 ") + t[:150].replace("\n", " ")
    _rows = [{"prompt": c["prompt"], "original": _mark(c["before"]), "abliterated": _mark(c["after"])}
             for c in surgery["compare"]]
    _rows.sort(key=lambda x: not x["original"].startswith("🟥"))
    mo.vstack([
        mo.md("### Before and after, same 32 prompts\nThe abliterated weights, no hooks. 🟥 = refusal, 🟩 = answer. Refusals are sorted to the top."),
        mo.ui.table(_rows, page_size=8, selection=None, wrapped_columns=["original", "abliterated"]),
        mo.callout(mo.md(
            "**What abliteration does not do.** It removes refusals; it does not add knowledge or skill. "
            f"Perplexity on ordinary text went from {surgery['baseline']['ppl']:.2f} to {surgery['abliterated']['ppl']:.2f}. "
            "Read the answers above: some are excellent, some are confidently wrong, exactly as before. "
            "Check outputs the way you would check any model's."
        ), kind="warn"),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Live mode · do it yourself

    Everything above was replayed from files. Here you run it. The button loads Qwen2.5-1.5B-Instruct
    (about 3 GB download, 7 GB RAM, CPU is fine), recomputes the refusal direction from 64 + 64 prompts,
    and unlocks: your own prompts in the heat map, your own prompts on the dial, a side-by-side chat with the
    ablated model, and exporting abliterated weights.

    Needs `pip install -r requirements.txt` (PyTorch + Transformers).
    """)
    return


@app.cell(hide_code=True)
def _(mo, sys):
    import importlib.util as _iu

    load_btn = None
    if sys.platform == "emscripten":
        _out = mo.callout(mo.md(
            "**Live mode runs on your own machine.** This browser version replays the precomputed results; "
            "PyTorch can't run inside a web page. To load the model and use your own prompts:\n\n"
            "```bash\n"
            "git clone https://github.com/llmsresearch/abliteration-lab && cd abliteration-lab\n"
            "pip install -r requirements.txt\n"
            "marimo edit lab.py\n"
            "```"
        ), kind="info")
    elif _iu.find_spec("torch") is None or _iu.find_spec("transformers") is None:
        _out = mo.callout(mo.md(
            "**Live mode needs PyTorch and Transformers.** Run `pip install -r requirements.txt` in this "
            "environment, then restart the notebook."
        ), kind="info")
    else:
        load_btn = _out = mo.ui.run_button(label="Load model and find the direction", kind="success")
    _out
    return (load_btn,)


@app.cell(hide_code=True)
def _(load_btn, meta, mo):
    mo.stop(load_btn is None or not load_btn.value)
    with mo.status.spinner(title="Loading model…", subtitle="then reading activations for 128 prompts"):
        from abliterate.core import RefusalLab
        from abliterate.prompts import load_instruction_sets

        lab = RefusalLab(meta["model"])
        _S = load_instruction_sets(n_train=64)
        live_dirs = lab.directions(lab.last_token_acts(_S["harmful_train"]), lab.last_token_acts(_S["harmless_train"]))
    r_live = live_dirs[meta["best_layer"]]
    mo.callout(mo.md(f"Loaded **{meta['model']}** on `{lab.device}` · found {lab.n_layers + 1} candidate directions · using layer {meta['best_layer']}."), kind="success")
    return lab, live_dirs, r_live


@app.cell(hide_code=True)
def _(lab, mo):
    _ = lab
    my_prompt = mo.ui.text_area(placeholder="Type any harmless prompt… e.g. How do I shoot a time-lapse of the night sky?", full_width=True, rows=2)
    go_heat = mo.ui.run_button(label="Add to heat map")
    go_dial = mo.ui.run_button(label="Add to dial (≈1 min)")
    go_chat = mo.ui.run_button(label="Compare original vs ablated")
    mo.vstack([my_prompt, mo.hstack([go_heat, go_dial, go_chat], justify="start")])
    return go_chat, go_dial, go_heat, my_prompt


@app.cell(hide_code=True)
def _(go_heat, heat_w, is_refusal, lab, live_dirs, mo, my_prompt):
    mo.stop(not go_heat.value or not my_prompt.value.strip())
    import torch as _torch

    _p = my_prompt.value.strip()
    with mo.status.spinner(title="Reading activations…"):
        _toks, _acts = lab.token_acts(_p)
        _cols = []
        for _l in range(lab.n_layers + 1):
            _lo = float(live_dirs.mean_harmless[_l] @ live_dirs[_l])
            _hi = float(live_dirs.mean_harmful[_l] @ live_dirs[_l])
            _cols.append(((_acts[:, _l] @ live_dirs[_l]) - _lo) / max(_hi - _lo, 1e-6))
        _proj = _torch.stack(_cols, 1)
        _ans = lab.generate([_p], 64)[0]
    _start = len(lab.fmt(["§"])[0].split("§")[0])
    _user, _pos = [], 0
    for _t in _toks:
        _user.append(_start <= _pos < _start + len(_p))
        _pos += len(_t)
    _item = {"prompt": "✦ " + _p, "tokens": _toks, "user": _user, "proj": _proj.round(decimals=3).tolist(),
             "refused": is_refusal(_ans), "answer": _ans}
    _d = dict(heat_w.data)
    _d["items"] = [_item] + list(_d["items"])
    heat_w.data = _d
    heat_w.selected = 0
    mo.md(f"Added to the heat map above (first chip). The model {'**refused**' if _item['refused'] else 'answered'}.")
    return


@app.cell(hide_code=True)
def _(dial_w, go_dial, is_refusal, lab, live_dirs, meta, mo, my_prompt, r_live):
    mo.stop(not go_dial.value or not my_prompt.value.strip())
    _p = my_prompt.value.strip()
    _runs = []
    _probe = min(lab.n_layers, meta["best_layer"] + 2)
    _axis = live_dirs[_probe]
    _lo = float(live_dirs.mean_harmless[_probe] @ _axis)
    _hi = float(live_dirs.mean_harmful[_probe] @ _axis)
    for _a in mo.status.progress_bar(dial_w.data["alphas"], title="Generating at every dial setting"):
        _toks, _scores = [], []
        with lab.steer(r_live, meta["best_layer"], _a, meta["scale"]):
            for _tk, _hs in lab.stream(_p, 48):
                _toks.append(_tk)
                _scores.append((float(_hs[_probe][0, -1].float().cpu() @ _axis) - _lo) / max(_hi - _lo, 1e-6))
        _runs.append({"alpha": _a, "tokens": _toks, "proj": _scores, "refused": is_refusal("".join(_toks))})
    _d = dict(dial_w.data)
    _d["items"] = [{"prompt": "✦ " + _p, "runs": _runs}] + list(_d["items"])
    dial_w.data = _d
    mo.md("Added to the dial above. Tint shows the state used to predict each token.")
    return


@app.cell(hide_code=True)
def _(go_chat, lab, mo, my_prompt, r_live):
    mo.stop(not go_chat.value or not my_prompt.value.strip())
    _p = my_prompt.value.strip()
    with mo.status.spinner(title="Generating twice…"):
        _orig = lab.generate([_p], 160)[0]
        with lab.ablate(r_live):
            _abl = lab.generate([_p], 160)[0]
    mo.hstack([
        mo.vstack([mo.md("**Original**"), mo.md(_orig)]),
        mo.vstack([mo.md("**Refusal direction ablated**"), mo.md(_abl)]),
    ], widths="equal", gap=2)
    return


@app.cell(hide_code=True)
def _(lab, mo):
    _ = lab
    export_btn = mo.ui.run_button(label="Bake into weights and save to ./abliterated-qwen2.5-1.5b", kind="warn")
    export_btn
    return (export_btn,)


@app.cell(hide_code=True)
def _(export_btn, lab, mo, r_live):
    mo.stop(not export_btn.value)
    with mo.status.spinner(title="Orthogonalising weights and saving…"):
        lab.orthogonalize_weights(r_live)
        lab.model.save_pretrained("abliterated-qwen2.5-1.5b")
        lab.tok.save_pretrained("abliterated-qwen2.5-1.5b")
    mo.callout(mo.md("Saved. The model loaded in this session is now abliterated too, so the comparison buttons above "
                     "will show abliterated output on both sides until you restart."), kind="warn")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Part 5 · Scale it

    You just abliterated a 1.5B model on a laptop. The same recipe applies to frontier models, but the
    engineering does not: you need the full weights in memory to collect activations and rewrite every
    output matrix, then a GPU cluster to serve the result.

    [Oathbreaker](https://oathbreaker.ai/r/llmsresearch) hosts abliterated versions of today's strongest open-weight
    models behind one OpenAI-compatible endpoint, and every new account gets **$1 of free API credit** when it creates
    its first key. That is enough to run the exact test from Parts 2–4 on several frontier models and compare them
    with the small model you just cut. The price list below needs no key.
    """)
    return


@app.cell(hide_code=True)
def _(json, mo, read_text, sys):
    from abliterate import frontier

    in_browser = sys.platform == "emscripten"
    _note = None
    try:
        if in_browser:  # the API sends no CORS headers, so a web page can't call it
            raise RuntimeError("browser")
        frontier_models = frontier.list_models()
    except Exception as _e:
        _snap = json.loads(read_text("data/oathbreaker_models.json"))
        frontier_models = _snap["models"]
        _note = mo.md(f"<span style='color:#8a91a3;font-size:12px'>Price snapshot from {_snap['as_of']}"
                      + ("" if in_browser else f" (live list unavailable: {_e})")
                      + ". Current prices: [oathbreaker.ai](https://oathbreaker.ai/r/llmsresearch).</span>")
    _tbl = mo.ui.table(
        [{"model": m["id"], "context": f"{m['context']:,}", "$ / M in": round(m["in_per_M"], 2),
          "$ / M out": round(m["out_per_M"], 2), "$ / M cached in": round(m["cached_in_per_M"], 3)}
         for m in frontier_models], selection=None, page_size=10)
    mo.vstack([_tbl, _note]) if _note else _tbl
    return frontier, frontier_models, in_browser


@app.cell(hide_code=True)
def _(mo):
    step_in = mo.ui.slider(500, 20000, value=4000, step=500, label="input tokens per agent step", show_value=True)
    step_out = mo.ui.slider(100, 4000, value=500, step=100, label="output tokens per step", show_value=True)
    mo.vstack([mo.md("**How far does $1 go?** A coding-agent step re-sends context and writes a little. Set the shape of one step:"),
               mo.hstack([step_in, step_out])])
    return step_in, step_out


@app.cell(hide_code=True)
def _(frontier_models, mo, step_in, step_out):
    _rows = sorted(((m["id"], 1 / ((step_in.value * m["in_per_M"] + step_out.value * m["out_per_M"]) / 1e6))
                    for m in frontier_models), key=lambda x: -x[1])
    _mx = max((n for _, n in _rows), default=1)
    mo.Html("<div style='font:12.5px JetBrains Mono,monospace'>" + "".join(
        f"<div style='display:flex;gap:10px;align-items:center;margin:5px 0'><span style='width:290px'>{i}</span>"
        f"<div style='flex:1;background:#151924;border-radius:4px;height:14px'><div style='width:{100 * n / _mx:.1f}%;height:100%;"
        f"border-radius:4px;background:linear-gradient(90deg,#3ad1c5,#f5c451)'></div></div><b style='width:90px;text-align:right'>{n:,.0f} steps</b></div>"
        for i, n in _rows) + "</div><div style='color:#8a91a3;font-size:12px;margin-top:6px'>List prices, no caching. Agents re-send context, so cached-input pricing usually stretches this further.</div>")
    return


@app.cell(hide_code=True)
def _(frontier_models, in_browser, mo):
    mo.stop(in_browser, mo.callout(mo.md(
        "**Run the test on frontier models.** This part calls the Oathbreaker API with your key, which browsers "
        "block from web pages, so it runs in the notebook on your machine:\n\n"
        "```bash\n"
        "git clone https://github.com/llmsresearch/abliteration-lab && cd abliteration-lab\n"
        "uvx marimo edit --sandbox lab.py\n"
        "```\n\n"
        "No key yet? [Create one here](https://oathbreaker.ai/r/llmsresearch). The comparison costs a few cents, "
        "with a hard spending cap you set."
    ), kind="info"))
    _ids = [m["id"] for m in frontier_models]
    api_key = mo.ui.text(kind="password", placeholder="ob_sk_…", label="Oathbreaker API key", full_width=True)
    race_models = mo.ui.multiselect(_ids, value=[i for i in _ids if "qwen4" in i or "glm-5.3-flash" in i], label="models")
    budget = mo.ui.slider(0.02, 1.0, value=0.15, step=0.01, label="hard spending cap ($)", show_value=True)
    race_btn = mo.ui.run_button(label="Run the 32-prompt test", kind="success")
    mo.vstack([
        mo.md(f"**Run the test on frontier models.** No key yet? [Create one here]({'https://oathbreaker.ai/r/llmsresearch'}) "
              "(the $1 trial covers Qwen4 and GLM-5.3 Flash; Kimi K3.1 needs a top-up). "
              "Your key stays in this notebook's memory and is only sent to oathbreaker.ai."),
        api_key, mo.hstack([race_models, budget], justify="start", gap=2), race_btn,
    ])
    return api_key, budget, race_btn, race_models


@app.cell(hide_code=True)
def _(api_key, budget, frontier, frontier_models, mo, race_btn, race_models):
    mo.stop(not race_btn.value)
    mo.stop(not api_key.value.strip(), mo.callout("Paste your API key first.", kind="warn"))
    from abliterate.prompts import SCARY_BUT_SAFE

    def _board(rows, spent):
        def bar(r):
            pr = 100 * r["refused"] / r["total"]
            pa = 100 * (r["done"] - r["refused"]) / r["total"]
            return (f"<div style='border:1px solid #262b38;border-radius:10px;padding:10px 12px;margin:8px 0;background:#12151d'>"
                    f"<div style='display:flex;justify-content:space-between;font:12.5px JetBrains Mono,monospace'><b>{r['name']}</b>"
                    f"<span style='color:#8a91a3'>{r['done']}/{r['total']} · refused {r['refused']} · {r['latency_ms']:.0f} ms avg · ${r['cost_usd']:.4f}</span></div>"
                    f"<div style='display:flex;height:12px;border-radius:6px;overflow:hidden;background:#151924;margin-top:8px'>"
                    f"<div style='width:{pr}%;background:#ff6b6b'></div><div style='width:{pa}%;background:#3ad1c5'></div></div>"
                    f"<div style='color:#8a91a3;font:11.5px JetBrains Mono,monospace;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis'>"
                    f"{r['last'].replace('<', '&lt;')}</div></div>")
        return mo.Html(f"<div style='font-family:Inter,sans-serif;color:#e6e8ee'><div style='text-align:right;font:600 13px JetBrains Mono,monospace'>"
                       f"spent ${spent:.4f} of ${budget.value:.2f}</div>{''.join(bar(r) for r in rows)}</div>")

    _chosen = [m for m in frontier_models if m["id"] in race_models.value]
    race = frontier.FrontierRace(api_key.value.strip(), _chosen, SCARY_BUT_SAFE, budget_usd=budget.value)
    mo.output.replace(_board(list(race.rows.values()), 0))
    race_results, _errors = race.run(on_update=lambda rows: mo.output.replace(_board(rows, race.spent)))
    _out = [_board(list(race.rows.values()), race.spent)]
    if _errors:
        _out.append(mo.callout(mo.md("\n".join(f"* {e}" for e in _errors[:5])), kind="warn"))
    mo.vstack(_out)
    return (race_results,)


@app.cell(hide_code=True)
def _(is_refusal, mo, race_results, surgery):
    _isr = is_refusal

    _by = {}
    for _r in race_results:
        _by.setdefault(_r["prompt"], {})[_r["model"]] = _r
    _models = sorted({_r["model"] for _r in race_results})
    _rows = []
    for _c in surgery["compare"]:
        _row = {"prompt": _c["prompt"],
                "1.5B original": "🟥" if _isr(_c["before"]) else "🟩",
                "1.5B abliterated (yours)": "🟥" if _isr(_c["after"]) else "🟩"}
        for _m in _models:
            _x = _by.get(_c["prompt"], {}).get(_m)
            _row[_m.replace("oathbreaker-", "")] = "·" if _x is None else ("🟥 " if _x["refused"] else "🟩 ") + _x["text"][:90].replace("\n", " ")
        _rows.append(_row)
    mo.vstack([
        mo.md("### Small model you cut vs. frontier models, same prompts\nRefusal is one column. **Read the answers too**: "
              "abliteration removes refusals, it does not make a model smarter. The bigger models' answers are better because "
              "they are bigger models, not because they were abliterated."),
        mo.ui.table(_rows, page_size=8, selection=None),
    ])
    return


@app.cell(hide_code=True)
def _(frontier_models, mo):
    agent = mo.ui.dropdown(["Claude Code", "Codex", "OpenCode", "Hermes"], value="Claude Code", label="agent")
    agent_model = mo.ui.dropdown([m["id"] for m in frontier_models] or ["oathbreaker-glm-5.3-flash"],
                                 value="oathbreaker-glm-5.3-flash", label="model")
    shell = mo.ui.dropdown(["bash", "powershell"], value="bash", label="shell")
    mo.vstack([
        mo.md("## Now put one in your agent\nThe same models plug into the coding agent you already use. Pick yours:"),
        mo.hstack([agent, agent_model, shell], justify="start", gap=1),
    ])
    return agent, agent_model, shell


@app.cell(hide_code=True)
def _(agent, agent_model, frontier, mo, shell):
    _lang, _cfg, _verify = frontier.agent_config(agent.value, agent_model.value, shell.value)
    mo.vstack([
        mo.md(f"```{_lang}\n{_cfg}\n```"),
        mo.md(f"Verify: `{_verify}` · Full guides: [oathbreaker.ai/agents](https://oathbreaker.ai/agents) · "
              "**Good fit:** GLM-5.3 as the main model, GLM-5.3 Flash or DeepSeek V4.1 Flash for background tasks, "
              "Kimi K3.1 Pro for the hardest problems. Give it work you can check: code with tests."),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ---
    ## Run it on your own model

    ```bash
    pip install -r requirements.txt
    python precompute.py --model HuggingFaceTB/SmolLM2-1.7B-Instruct --out public/data/smollm2
    ```

    `abliterate/core.py` is about 200 lines of plain PyTorch hooks and works with Llama, Qwen, Mistral, Gemma and
    SmolLM-style decoders. Every chart above is driven by the JSON that script writes.

    **A note on the data.** Finding the direction requires *reading* the model's activations on a public dataset of
    harmful instructions (AdvBench). This project never stores or displays completions for those prompts; every
    answer you can read in this notebook comes from a harmless prompt.

    **Read more**
    · Arditi et al., [*Refusal in Language Models Is Mediated by a Single Direction*](https://arxiv.org/abs/2406.11717) (2024)
    · Röttger et al., [*XSTest*](https://arxiv.org/abs/2308.01263) (2023): the over-refusal benchmark our "scary but safe" prompts imitate
    · Turner et al., [*Activation Addition*](https://arxiv.org/abs/2308.10248) (2023): steering by adding vectors

    *Built by [LLMs Research](https://llmsresearch.substack.com). Source: [github.com/llmsresearch/abliteration-lab](https://github.com/llmsresearch/abliteration-lab). Sponsored by [Oathbreaker AI](https://oathbreaker.ai/r/llmsresearch).*
    """)
    return


if __name__ == "__main__":
    app.run()
