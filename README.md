# Where does a model keep its "no"?

An interactive lab on **refusal directions and abliteration**, by [LLMs Research](https://llmsresearch.substack.com).

Refusal in a chat model is mediated by a single direction in its activation space
([Arditi et al., 2024](https://arxiv.org/abs/2406.11717)). In this notebook you find that direction, watch it
form layer by layer, steer a model with it, cut it out of the weights, and then run the same test on
frontier-scale abliterated models.

**▶ Try it in your browser: [llmsresearch.github.io/abliteration-lab](https://llmsresearch.github.io/abliteration-lab/)** (no install, no GPU, no key)

> Sponsored by [Oathbreaker AI](https://oathbreaker.ai/r/llmsresearch) (part 5). Parts 1–4 are independent and run without an account.

## Run it

```bash
git clone https://github.com/llmsresearch/abliteration-lab && cd abliteration-lab

# explore: every widget, replayed from precomputed data (no GPU, no key, ~10 s to start)
uvx marimo edit --sandbox lab.py

# live mode: recompute everything on your own machine (CPU is fine, ~7 GB RAM)
pip install -r requirements.txt
marimo edit lab.py
```

## What's inside

| Part | Widget | What you do |
|---|---|---|
| 1 · Find it | **Grand tour** | A camera wanders through random 2-D views of a 32-D activation space. Press *Find the "no"* and it rotates onto the refusal direction. |
| | **Residual-stream flythrough** (3-D) | 256 prompts as lines through 28 layers. Watch the streams split; switch to the 3-D cloud; click a prompt to trace it. |
| 2 · Read it | **Token × layer heat map** | See which token ("kill", "shoot", "crack") makes the model nervous, and at which depth. |
| | **Logit lens** | Read the direction through the output vocabulary. Linked to the flythrough. |
| 3 · Steer it | **Refusal dial** | Inject the direction: the model refuses to bake a cake. Remove it: over-refusals disappear. |
| 4 · Cut it | **Layer trade-off explorer** | Refusal rate vs. capability cost (KL) for every candidate layer, with sample answers. |
| | **Weight surgery** (3-D) | `W ← W − r rᵀW` as geometry, on the real matrices, and proof that the edit is rank-1. |
| 5 · Scale it | **Frontier race** | Same 32 prompts on abliterated frontier models via one API, with a hard spending cap. Then plug them into Claude Code, Codex, OpenCode or Hermes. |

## Layout

```
lab.py              marimo notebook
abliterate/
  core.py           RefusalLab: activations, directions, ablate/add hooks, weight orthogonalisation (PyTorch)
  refusal.py        refusal phrase matcher (no dependencies)
  prompts.py        prompt sets (harmless-but-scary, steering, perplexity) + dataset loader
  frontier.py       Oathbreaker client: model list, budgeted parallel test, agent config snippets
viz/                anywidget front-ends (Three.js / Canvas / SVG). Also usable from Jupyter or Colab via `import viz`.
precompute.py       runs the full experiment and writes data/<model>/*.json
build_web.py        builds the zero-install WebAssembly version into ./site
```

## Use your own model

```bash
python precompute.py --model HuggingFaceTB/SmolLM2-1.7B-Instruct --out data/smollm2
```

Then change `model_dir` in `load()` inside `lab.py`. Any Hugging Face decoder with `model.model.layers[i].self_attn/.mlp`
works (Llama, Qwen, Mistral, Gemma, SmolLM).

## Data and safety

Finding the direction requires *reading* activations on public harmful-instruction data (AdvBench via
`mlabonne/harmful_behaviors`) and harmless data (Alpaca via `mlabonne/harmless_alpaca`). Completions for harmful
prompts are only counted as refused or not; they are never written to disk or shown. Every answer displayed in the
notebook comes from a harmless prompt.

Abliteration removes refusals. It does not make a model more accurate, and the notebook measures that cost directly.

## License

MIT for code. Prompt datasets retain their original licenses.
