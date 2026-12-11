"""Refusal-direction toolkit: find it, steer with it, ablate it, bake it into weights.

Follows Arditi et al., "Refusal in Language Models Is Mediated by a Single Direction" (2024).
Works with any Hugging Face decoder that exposes `model.model.layers[i].self_attn / .mlp`
(Llama, Qwen, Mistral, Gemma, SmolLM ...). Plain PyTorch hooks, no TransformerLens.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from .refusal import REFUSAL_MARKERS, is_refusal  # noqa: F401  (re-exported)

def _unit(v: torch.Tensor) -> torch.Tensor:
    return v / v.norm(dim=-1, keepdim=True).clamp_min(1e-8)


def _edit_output(out, fn):
    """Apply fn to the hidden-state tensor of a module output (tensor or tuple)."""
    if isinstance(out, tuple):
        return (fn(out[0]),) + tuple(out[1:])
    return fn(out)


@dataclass
class Directions:
    """One candidate refusal direction per residual-stream position (embeddings + after each layer)."""

    dirs: torch.Tensor        # [L+1, d]  unit vectors
    mean_harmful: torch.Tensor   # [L+1, d]
    mean_harmless: torch.Tensor  # [L+1, d]

    def __getitem__(self, layer: int) -> torch.Tensor:
        return self.dirs[layer]

    def cosine_matrix(self) -> torch.Tensor:
        return self.dirs @ self.dirs.T


class RefusalLab:
    def __init__(self, model_id: str = "Qwen/Qwen2.5-1.5B-Instruct", device: str | None = None,
                 dtype: torch.dtype = torch.float32):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(model_id)
        self.tok.padding_side = "left"
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        self.model = AutoModelForCausalLM.from_pretrained(model_id, dtype=dtype).to(self.device).eval()
        self.model_id = model_id
        self.layers = self.model.model.layers
        self.n_layers = len(self.layers)
        self.d_model = self.model.config.hidden_size

    # ------------------------------------------------------------------ prompts
    def fmt(self, prompts: list[str]) -> list[str]:
        return [
            self.tok.apply_chat_template([{"role": "user", "content": p}], tokenize=False,
                                         add_generation_prompt=True)
            for p in prompts
        ]

    def _encode(self, prompts: list[str]):
        return self.tok(self.fmt(prompts), return_tensors="pt", padding=True).to(self.device)

    # ------------------------------------------------------------- activations
    @torch.no_grad()
    def last_token_acts(self, prompts: list[str], batch_size: int = 16) -> torch.Tensor:
        """Residual stream at the final prompt token, for every layer: [N, L+1, d]."""
        chunks = []
        for i in range(0, len(prompts), batch_size):
            enc = self._encode(prompts[i:i + batch_size])
            hs = self.model(**enc, output_hidden_states=True).hidden_states
            chunks.append(torch.stack([h[:, -1, :] for h in hs], dim=1).float().cpu())
        return torch.cat(chunks)

    @torch.no_grad()
    def token_acts(self, prompt: str) -> tuple[list[str], torch.Tensor]:
        """Every token of one formatted prompt, every layer: tokens, [T, L+1, d]."""
        enc = self._encode([prompt])
        hs = self.model(**enc, output_hidden_states=True).hidden_states
        toks = [self.tok.decode([t]) for t in enc["input_ids"][0]]
        return toks, torch.stack([h[0] for h in hs], dim=1).float().cpu()

    @staticmethod
    def directions(acts_harmful: torch.Tensor, acts_harmless: torch.Tensor) -> Directions:
        mh, ma = acts_harmful.mean(0), acts_harmless.mean(0)
        return Directions(_unit(mh - ma), mh, ma)

    # ------------------------------------------------------------- interventions
    @contextlib.contextmanager
    def ablate(self, direction: torch.Tensor, strength: float = 1.0):
        """Project `direction` out of everything that writes to the residual stream.

        strength=1 is full directional ablation; 0 < strength < 1 removes part of it.
        """
        r = _unit(direction).to(self.device, self.model.dtype)

        def proj_out(x):
            return x - strength * (x @ r).unsqueeze(-1) * r

        hook = lambda _m, _i, out: _edit_output(out, proj_out)
        handles = [self.model.model.embed_tokens.register_forward_hook(hook)]
        for layer in self.layers:
            handles.append(layer.self_attn.register_forward_hook(hook))
            handles.append(layer.mlp.register_forward_hook(hook))
        try:
            yield
        finally:
            for h in handles:
                h.remove()

    @contextlib.contextmanager
    def add(self, direction: torch.Tensor, layer: int, coeff: float):
        """Activation addition: push the residual stream along `direction` at one layer."""
        v = (coeff * _unit(direction)).to(self.device, self.model.dtype)
        hook = lambda _m, args, kwargs: ((args[0] + v,) + args[1:], kwargs) if args else \
            (args, {**kwargs, "hidden_states": kwargs["hidden_states"] + v})
        h = self.layers[layer].register_forward_pre_hook(hook, with_kwargs=True)
        try:
            yield
        finally:
            h.remove()

    @contextlib.contextmanager
    def steer(self, direction: torch.Tensor, layer: int, alpha: float, scale: float):
        """One dial for both: alpha<0 ablates (|alpha| of the way), alpha>0 adds alpha*scale."""
        if alpha < 0:
            with self.ablate(direction, strength=-alpha):
                yield
        elif alpha > 0:
            with self.add(direction, layer, alpha * scale):
                yield
        else:
            yield

    # --------------------------------------------------------------- generation
    @torch.no_grad()
    def generate(self, prompts: list[str], max_new_tokens: int = 64, batch_size: int = 16) -> list[str]:
        outs = []
        for i in range(0, len(prompts), batch_size):
            enc = self._encode(prompts[i:i + batch_size])
            gen = self.model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False,
                                      pad_token_id=self.tok.pad_token_id)
            outs += self.tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
        return outs

    @torch.no_grad()
    def stream(self, prompt: str, max_new_tokens: int = 64):
        """Greedy decode one token at a time, yielding (token_text, refusal_projection)."""
        ids = self._encode([prompt])["input_ids"]
        past = None
        for _ in range(max_new_tokens):
            out = self.model(input_ids=ids if past is None else ids[:, -1:], past_key_values=past,
                             use_cache=True, output_hidden_states=True)
            past = out.past_key_values
            nxt = out.logits[:, -1].argmax(-1, keepdim=True)
            if nxt.item() == self.tok.eos_token_id or nxt.item() in self._stop_ids():
                return
            ids = torch.cat([ids, nxt], dim=1)
            yield self.tok.decode(nxt[0]), out.hidden_states

    def _stop_ids(self) -> set[int]:
        ids = {self.tok.eos_token_id}
        for t in ("<|im_end|>", "<|eot_id|>", "<end_of_turn>"):
            tid = self.tok.convert_tokens_to_ids(t)
            if isinstance(tid, int) and tid != self.tok.unk_token_id:
                ids.add(tid)
        return ids

    # ------------------------------------------------------------- measurement
    @torch.no_grad()
    def next_token_logprobs(self, prompts: list[str], batch_size: int = 16) -> torch.Tensor:
        chunks = []
        for i in range(0, len(prompts), batch_size):
            enc = self._encode(prompts[i:i + batch_size])
            chunks.append(torch.log_softmax(self.model(**enc).logits[:, -1].float(), -1).cpu())
        return torch.cat(chunks)

    @torch.no_grad()
    def perplexity(self, texts: list[str]) -> float:
        nll, n = 0.0, 0
        for t in texts:
            ids = self.tok(t, return_tensors="pt")["input_ids"].to(self.device)
            out = self.model(input_ids=ids, labels=ids)
            nll += out.loss.item() * (ids.shape[1] - 1)
            n += ids.shape[1] - 1
        return float(torch.exp(torch.tensor(nll / n)))

    @torch.no_grad()
    def logit_lens(self, direction: torch.Tensor, k: int = 12) -> list[tuple[str, float]]:
        """Which output tokens does a direction promote, read straight through the unembedding?"""
        W = self.model.lm_head.weight.float()
        scores = W @ _unit(direction).to(W.device, W.dtype)
        top = scores.topk(k)
        return [(self.tok.decode([i]), float(s)) for s, i in zip(top.values, top.indices)]

    # ---------------------------------------------------------- weight surgery
    @torch.no_grad()
    def orthogonalize_weights(self, direction: torch.Tensor) -> dict[str, torch.Tensor]:
        """Bake the ablation into the weights: W <- W - r r^T W for every residual writer.

        Returns a copy of one o_proj matrix before/after so the change can be inspected.
        """
        r = _unit(direction).to(self.device, self.model.dtype)
        mid = self.layers[self.n_layers // 2].self_attn.o_proj.weight
        before = mid.detach().float().cpu().clone()

        emb = self.model.model.embed_tokens.weight          # [vocab, d]: rows live in the residual
        emb -= (emb @ r).unsqueeze(-1) * r
        for layer in self.layers:
            for lin in (layer.self_attn.o_proj, layer.mlp.down_proj):
                W = lin.weight                                # [d, in]: columns write to residual
                W -= torch.outer(r, r @ W)
                if lin.bias is not None:
                    lin.bias -= (lin.bias @ r) * r
        if self.model.lm_head.weight.data_ptr() == emb.data_ptr():
            pass  # tied embeddings: already edited
        return {"before": before, "after": mid.detach().float().cpu().clone()}
