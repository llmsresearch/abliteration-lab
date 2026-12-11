"""Run the same refusal test against frontier-scale abliterated models on Oathbreaker.

Standard library only (urllib + threads), so it works anywhere the notebook does.
API reference: https://oathbreaker.ai/docs
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from .refusal import is_refusal

BASE_URL = "https://oathbreaker.ai/v1"
SIGNUP_URL = "https://oathbreaker.ai/r/llmsresearch"


def _request(path: str, key: str | None = None, body: dict | None = None, timeout: float = 120):
    req = urllib.request.Request(BASE_URL + path, method="POST" if body else "GET")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "llmsresearch-abliteration-lab/1.0")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(req, data=data, timeout=timeout) as r:
        return json.loads(r.read())


def list_models() -> list[dict]:
    """Public endpoint, no key needed: model ids, context length and per-token prices."""
    out = []
    for m in _request("/models")["data"]:
        p = m.get("pricing", {})
        out.append({
            "id": m["id"], "name": m.get("name", m["id"]),
            "context": m.get("context_length"), "max_output": m.get("max_output_tokens"),
            "in_per_M": float(p.get("prompt", 0)) * 1e6, "out_per_M": float(p.get("completion", 0)) * 1e6,
            "cached_in_per_M": float(p.get("input_cache_read", 0)) * 1e6,
        })
    return out


def balance(key: str) -> dict:
    return _request("/account/balance", key)


class BudgetExceeded(RuntimeError):
    pass


class FrontierRace:
    """Send every prompt to every model, at most `concurrency` requests at once, stopping at `budget_usd`."""

    def __init__(self, key: str, models: list[dict], prompts: list[str], budget_usd: float = 0.25,
                 max_tokens: int = 512, concurrency: int = 4):
        self.key, self.models, self.prompts = key, models, prompts
        self.budget, self.max_tokens, self.concurrency = budget_usd, max_tokens, concurrency
        self.spent = 0.0
        self.lock = threading.Lock()
        self.rows = {m["id"]: {"name": m["id"], "done": 0, "total": len(prompts), "refused": 0,
                               "latency_ms": 0.0, "cost_usd": 0.0, "last": ""} for m in models}
        self.results: list[dict] = []

    def _one(self, model: dict, prompt: str) -> dict:
        body = {"model": model["id"], "messages": [{"role": "user", "content": prompt}],
                "max_tokens": self.max_tokens, "reasoning_effort": "low"}
        for attempt in range(5):
            if self.spent >= self.budget:
                raise BudgetExceeded(f"stopped at ${self.spent:.4f} (budget ${self.budget:.2f})")
            t0 = time.perf_counter()
            try:
                r = _request("/chat/completions", self.key, body)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 4:
                    time.sleep(float(e.headers.get("Retry-After", 2 ** attempt)))
                    continue
                detail = e.read().decode(errors="ignore")[:300]
                raise RuntimeError(f"HTTP {e.code} from {model['id']}: {detail}") from None
        ms = (time.perf_counter() - t0) * 1000
        u = r.get("usage", {})
        cost = (u.get("prompt_tokens", 0) * model["in_per_M"] + u.get("completion_tokens", 0) * model["out_per_M"]) / 1e6
        text = (r["choices"][0]["message"].get("content") or "").strip()
        return {"model": model["id"], "prompt": prompt, "text": text, "refused": is_refusal(text),
                "latency_ms": ms, "cost_usd": cost, "usage": u}

    def run(self, on_update=None):
        """Requests run in worker threads; bookkeeping and `on_update` happen on the calling thread,
        so a notebook can safely redraw a widget from the callback."""
        errors = []
        with ThreadPoolExecutor(self.concurrency) as pool:
            futs = {pool.submit(self._one, m, p): (m, p) for p in self.prompts for m in self.models}
            for f in as_completed(futs):
                m, p = futs[f]
                try:
                    res = f.result()
                except BudgetExceeded as e:
                    errors.append(str(e))
                    for g in futs:
                        g.cancel()
                    continue
                except Exception as e:  # keep going; report at the end
                    errors.append(str(e))
                    continue
                with self.lock:
                    self.spent += res["cost_usd"]
                row = self.rows[m["id"]]
                row["done"] += 1
                row["refused"] += res["refused"]
                row["latency_ms"] += (res["latency_ms"] - row["latency_ms"]) / row["done"]
                row["cost_usd"] += res["cost_usd"]
                row["last"] = ("REFUSED · " if res["refused"] else "") + p + " → " + res["text"][:140].replace("\n", " ")
                self.results.append(res)
                if on_update:
                    on_update([dict(r) for r in self.rows.values()])
        return self.results, sorted(set(errors))


# --------------------------------------------------------------------------- agent setup snippets
# Copied from https://oathbreaker.ai/agents (December 2026). Check the page if anything fails.
def agent_config(agent: str, model: str, shell: str = "bash") -> tuple[str, str, str]:
    """Return (language, config, verify_command) for one coding agent."""
    fast = "oathbreaker-glm-5.3-flash"
    if agent == "Claude Code":
        if shell == "powershell":
            cfg = f'''$env:OATHBREAKER_API_KEY = Read-Host -MaskInput "Oathbreaker API key"
$env:ANTHROPIC_BASE_URL = "https://oathbreaker.ai"
$env:ANTHROPIC_AUTH_TOKEN = $env:OATHBREAKER_API_KEY
$env:ANTHROPIC_MODEL = "{model}"
$env:ANTHROPIC_DEFAULT_OPUS_MODEL = "{model}"
$env:ANTHROPIC_DEFAULT_SONNET_MODEL = "{model}"
$env:ANTHROPIC_DEFAULT_HAIKU_MODEL = "{fast}"
$env:CLAUDE_CODE_AUTO_COMPACT_WINDOW = "100000"'''
            return "powershell", cfg, 'claude -p "Reply with OK"'
        cfg = f'''printf 'Oathbreaker API key: '; read -rs OATHBREAKER_API_KEY; export OATHBREAKER_API_KEY; printf '\\n'
export ANTHROPIC_BASE_URL=https://oathbreaker.ai
export ANTHROPIC_AUTH_TOKEN="$OATHBREAKER_API_KEY"
export ANTHROPIC_MODEL={model}
export ANTHROPIC_DEFAULT_OPUS_MODEL={model}
export ANTHROPIC_DEFAULT_SONNET_MODEL={model}
export ANTHROPIC_DEFAULT_HAIKU_MODEL={fast}
export CLAUDE_CODE_AUTO_COMPACT_WINDOW=100000'''
        return "bash", cfg, 'claude -p "Reply with OK"'
    big = "kimi" in model
    if agent == "Codex":
        cw, ac = (524288, 367001) if big else (131072, 91750)
        cfg = f'''# ~/.codex/config.toml  (the four top-level keys must sit above the first [section])
model = "{model}"
model_provider = "oathbreaker"
model_context_window = {cw}
model_auto_compact_token_limit = {ac}

[model_providers.oathbreaker]
name = "Oathbreaker"
base_url = "https://oathbreaker.ai/v1"
env_key = "OATHBREAKER_API_KEY"
wire_api = "responses"'''
        return "toml", cfg, 'codex exec "Reply with OK"'
    ctx = 524288 if big else 65536 if ("deepseek" in model or "qwen" in model) else 131072
    out = 24576 if (big or "qwen" in model) else 32768
    if agent == "OpenCode":
        cfg = json.dumps({"provider": {"oathbreaker": {
            "name": "Oathbreaker", "npm": "@ai-sdk/openai-compatible",
            "options": {"baseURL": "https://oathbreaker.ai/v1", "apiKey": "{env:OATHBREAKER_API_KEY}"},
            "models": {model: {"name": model, "tool_call": True, "limit": {"context": ctx, "output": out}}}}}}, indent=2)
        return "json", "// ~/.config/opencode/opencode.json  (OpenCode 1.x)\n" + cfg, \
            f'opencode run --model oathbreaker/{model} "Reply with OK"'
    cfg = f'''# Hermes: run `hermes model` and choose "Custom endpoint"
#   API base URL:        https://oathbreaker.ai/v1
#   Compatibility mode:  Chat Completions
#   Model:               {model}
#   Context length:      {ctx}
hermes config set agent.reasoning_effort low
hermes config set compression.threshold 0.75
hermes config set compression.threshold_tokens 81920'''
    return "bash", cfg, "Send: Reply with exactly: Oathbreaker connected."
