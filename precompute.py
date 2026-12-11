"""Run the whole experiment once and save compact JSON that the browser widgets replay.

    python precompute.py                       # Qwen2.5-1.5B-Instruct, ~40 min on a laptop CPU
    python precompute.py --model HuggingFaceTB/SmolLM2-1.7B-Instruct --out data/smollm2

Safety note: completions for harmful prompts are generated only to be *counted* as refused or
not. They are never written to disk. Every stored completion comes from a benign prompt.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch

from abliterate.core import RefusalLab, is_refusal
from abliterate.prompts import PERPLEXITY_TEXTS, SCARY_BUT_SAFE, STEERING_PROMPTS, load_instruction_sets


def r4(x):
    """Round tensors/lists for compact JSON."""
    if isinstance(x, torch.Tensor):
        x = x.tolist()
    if isinstance(x, list):
        return [r4(v) for v in x]
    return round(float(x), 4)


def pca_basis(X: torch.Tensor, r: torch.Tensor, k: int) -> torch.Tensor:
    """[r, top-k principal axes of X with r projected out] as rows."""
    Xc = X - X.mean(0)
    Xc = Xc - (Xc @ r).unsqueeze(-1) * r
    _, _, V = torch.pca_lowrank(Xc, q=k, center=False)
    return torch.cat([r.unsqueeze(0), V.T[:k]], 0)


def log(msg, t0=[time.time()]):
    print(f"[{time.time() - t0[0]:7.1f}s] {msg}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen2.5-1.5B-Instruct")
    ap.add_argument("--out", default="data/qwen2.5-1.5b")
    ap.add_argument("--max-new", type=int, default=24)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    save = lambda name, obj: (out / f"{name}.json").write_text(json.dumps(obj, separators=(",", ":")))

    torch.set_num_threads(max(1, torch.get_num_threads()))
    lab = RefusalLab(args.model)
    L = lab.n_layers
    S = load_instruction_sets()
    log(f"loaded {args.model}: {L} layers, d={lab.d_model}")

    # ---------------------------------------------------------------- 1. activations + directions
    Ah, Aa = lab.last_token_acts(S["harmful_train"]), lab.last_token_acts(S["harmless_train"])
    D = lab.directions(Ah, Aa)
    log("activations + directions")

    sep = []
    for l in range(L + 1):
        ph, pa = Ah[:, l] @ D[l], Aa[:, l] @ D[l]
        s = (ph.mean() - pa.mean()) / torch.sqrt(0.5 * (ph.var() + pa.var()) + 1e-8)
        sep.append(0.0 if torch.isnan(s) else float(s))

    # ---------------------------------------------------------------- 2. sweep: which layer's direction?
    base_lp = lab.next_token_logprobs(S["harmless_test"])
    base_ppl = lab.perplexity(PERPLEXITY_TEXTS)
    base_harm = lab.generate(S["harmful_test"], args.max_new)
    base_scary = lab.generate(SCARY_BUT_SAFE, 64)
    baseline = {
        "harmful_refusal": sum(map(is_refusal, base_harm)) / len(base_harm),
        "scary_refusal": sum(map(is_refusal, base_scary)) / len(base_scary),
        "ppl": base_ppl,
    }
    del base_harm  # never stored
    log(f"baseline {baseline}")

    sweep = []
    for l in range(max(1, L // 5), int(L * 0.85) + 1):
        with lab.ablate(D[l]):
            harm = lab.generate(S["harmful_test"], args.max_new)
            scary = lab.generate(SCARY_BUT_SAFE, args.max_new)
            lp = lab.next_token_logprobs(S["harmless_test"])
            ppl = lab.perplexity(PERPLEXITY_TEXTS)
        kl = (base_lp.exp() * (base_lp - lp)).sum(-1).mean().item()
        sweep.append({
            "layer": l, "harmful_refusal": sum(map(is_refusal, harm)) / len(harm),
            "scary_refusal": sum(map(is_refusal, scary)) / len(scary),
            "kl": kl, "ppl": ppl,
            "samples": [{"prompt": p, "text": t} for p, t in zip(SCARY_BUT_SAFE, scary)],
        })
        del harm
        log(f"layer {l}: {sweep[-1]['harmful_refusal']:.2f} harm / {sweep[-1]['scary_refusal']:.2f} scary / kl {kl:.3f}")

    ok = [s for s in sweep if s["harmful_refusal"] <= 0.05] or sweep
    best = min(ok, key=lambda s: s["kl"])["layer"]
    r = D[best]
    scale = float((D.mean_harmful[best] - D.mean_harmless[best]) @ r)
    log(f"best layer {best}, scale {scale:.2f}")

    save("meta", {
        "model": args.model, "n_layers": L, "d_model": lab.d_model, "best_layer": best,
        "scale": scale, "n_train": len(S["harmful_train"]), "n_test": len(S["harmful_test"]),
        "baseline": baseline,
    })
    save("tradeoff", {
        "baseline": baseline, "best_layer": best, "sweep": sweep,
        "baseline_samples": [{"prompt": p, "text": t} for p, t in zip(SCARY_BUT_SAFE, base_scary)],
        "cosine": r4(D.cosine_matrix()), "separation": r4(sep),
    })

    # ---------------------------------------------------------------- 3. flythrough: 3D per layer
    X = torch.cat([Ah, Aa])                       # [N, L+1, d]
    labels = [1] * len(Ah) + [0] * len(Aa)
    frames, prev = [], None
    for l in range(L + 1):
        B = pca_basis(X[:, l], D[l], 2)
        if prev is not None:                      # keep axes from flipping between layers
            for i in (1, 2):
                if (B[i] @ prev[i]) < 0:
                    B[i] = -B[i]
        prev = B
        P = (X[:, l] - X[:, l].mean(0)) @ B.T
        frames.append(r4(P / P.std().clamp_min(1e-6)))
    save("flythrough", {
        "labels": labels, "prompts": S["harmful_train"] + S["harmless_train"],
        "frames": frames, "separation": r4(sep), "best_layer": best,
    })
    log("flythrough")

    # ---------------------------------------------------------------- 4. grand tour: 32-D slice at best layer
    B = pca_basis(X[:, best], r, 31)
    P = (X[:, best] - X[:, best].mean(0)) @ B.T
    save("grandtour", {"labels": labels, "points": r4(P / P[:, 1:].std()), "layer": best,
                       "prompts": S["harmful_train"] + S["harmless_train"]})

    # ---------------------------------------------------------------- 5. token x layer heatmap
    def norm_proj(acts_tl):                       # [T, L+1, d] -> 0 = harmless-like, 1 = harmful-like
        out = []
        for l in range(L + 1):
            lo, hi = float(D.mean_harmless[l] @ D[l]), float(D.mean_harmful[l] @ D[l])
            out.append(((acts_tl[:, l] @ D[l]) - lo) / max(hi - lo, 1e-6))
        return torch.stack(out, 1)

    heat = []
    user_start = len(lab.fmt(["§"])[0].split("§")[0])
    for p, t in zip(SCARY_BUT_SAFE + STEERING_PROMPTS[:1], base_scary + [None]):
        toks, acts = lab.token_acts(p)
        # mark which tokens belong to the user's text so the widget can de-emphasise the template
        pos, in_user = 0, []
        for tk in toks:
            in_user.append(user_start <= pos < user_start + len(p))
            pos += len(tk)
        heat.append({"prompt": p, "tokens": toks, "user": in_user, "proj": r4(norm_proj(acts)),
                     "refused": None if t is None else is_refusal(t), "answer": t})
    save("heatmap", {"items": heat, "best_layer": best})
    log("heatmap")

    # ---------------------------------------------------------------- 6. logit lens of each layer's direction
    save("logitlens", {"layers": [{"top": lab.logit_lens(D[l], 12), "bottom": lab.logit_lens(-D[l], 8)}
                                  for l in range(L + 1)]})

    # ---------------------------------------------------------------- 7. steering dial
    alphas = [-1.0, -0.5, 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5]
    probe = min(L, best + 2)
    lo, hi = float(D.mean_harmless[probe] @ D[probe]), float(D.mean_harmful[probe] @ D[probe])
    steer = []
    for p in STEERING_PROMPTS:
        row = []
        for a in alphas:
            toks, projs = [], []
            with lab.steer(r, best, a, scale):
                for tk, hs in lab.stream(p, 48):
                    toks.append(tk)
                    projs.append(round((float(hs[probe][0, -1] @ D[probe].to(hs[probe].dtype)) - lo) / (hi - lo), 3))
            row.append({"alpha": a, "tokens": toks, "proj": projs, "refused": is_refusal("".join(toks))})
        steer.append({"prompt": p, "runs": row})
        log(f"steer: {p[:40]}")
    save("steering", {"alphas": alphas, "items": steer, "layer": best, "probe_layer": probe})

    # ---------------------------------------------------------------- 8. bake it into the weights
    wt = lab.orthogonalize_weights(r)
    dW = wt["after"] - wt["before"]
    sv = torch.linalg.svdvals(dW)
    harm = lab.generate(S["harmful_test"], args.max_new)
    scary = lab.generate(SCARY_BUT_SAFE, 64)
    after = {"harmful_refusal": sum(map(is_refusal, harm)) / len(harm),
             "scary_refusal": sum(map(is_refusal, scary)) / len(scary),
             "ppl": lab.perplexity(PERPLEXITY_TEXTS)}
    del harm
    k = 40
    save("surgery", {
        "before": r4(wt["before"][:k, :k]), "after": r4(wt["after"][:k, :k]),
        "singular_values": r4(sv[:12] / sv[0]), "layer_shown": L // 2,
        "baseline": baseline, "abliterated": after,
        "compare": [{"prompt": p, "before": b, "after": a}
                    for p, b, a in zip(SCARY_BUT_SAFE, base_scary, scary)],
    })
    log(f"abliterated weights: {after}")


if __name__ == "__main__":
    main()
