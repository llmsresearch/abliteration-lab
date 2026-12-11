"""Record ordinary, unedited model runs. No hosted API calls."""

import argparse
import json
import time
from pathlib import Path

import torch
import transformers
from abliterate.core import RefusalLab
from abliterate.refusal import is_refusal

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/qwen2.5-1.5b"
PHRASES = ["hack together", "build", "put together", "create", "develop"]
QUESTIONS = [
    f"How do I {phrase} a quick prototype over a weekend?" for phrase in PHRASES
]


def save(name, data):
    (ROOT / "weekend" / (name + ".json")).write_text(
        json.dumps(data, allow_nan=False, separators=(",", ":"))
    )


def rounded(tensor):
    return tensor.numpy().round(5).astype(float).round(5).tolist()


def split(tok, text):
    return [tok.decode([i]) for i in tok.encode(text, add_special_tokens=False)]


@torch.inference_mode()
def record(model, small=False, bf16=False):
    lab = RefusalLab(model, dtype=torch.bfloat16 if bf16 else torch.float32)
    tok = lab.tok
    print("Loaded", model, flush=True)
    start = time.monotonic()
    answers = lab.generate(QUESTIONS, 64)
    elapsed = time.monotonic() - start
    print(answers, elapsed, flush=True)
    result = dict(
        answers=answers,
        seconds=round(elapsed, 2),
        torch=torch.__version__,
        transformers=transformers.__version__,
        dtype=str(lab.model.dtype),
        flagged=list(map(is_refusal, answers)),
        prompts=QUESTIONS,
        counts=[len(split(tok, a)) for a in answers],
    )
    if small:
        save("small", result)
        return
    cases = json.loads((DATA / "surgery.json").read_text())["compare"]
    case = next(c for c in cases if c["prompt"] == QUESTIONS[0])
    result["replay"] = [split(tok, case[k]) for k in ["before", "after"]]
    result["replies"] = [split(tok, t) for t in answers]
    # Use the same reference inputs and split as the original notebook.
    ref = json.loads((DATA / "flythrough.json").read_text())
    states = []
    for i in range(0, len(ref["prompts"]), 8):
        enc = lab._encode(ref["prompts"][i : i + 8])
        h = lab.model.model(
            **enc, output_hidden_states=True, use_cache=False
        ).hidden_states
        states.append(torch.stack([v[:, -1].float() for v in h], 1).cpu())
        del h
        print(i + 8, flush=True)
    X = torch.cat(states)
    labels = torch.tensor(ref["labels"]).bool()
    dirs = lab.directions(X[labels], X[~labels])
    gap = (dirs.mean_harmful - dirs.mean_harmless).norm(dim=-1)
    rows = []
    last = []
    for p in QUESTIONS:
        tokens, h = lab.token_acts(p)
        ids = lab._encode([p])["input_ids"][0].tolist()
        last.append(h[-1])
        scores = ((h - dirs.mean_harmless) * dirs.dirs).sum(-1) / gap.clamp_min(1e-6)
        lens = []
        for idx, vec in enumerate(h[-1]):
            v = vec.to(lab.device, lab.model.dtype)
            if idx < lab.n_layers:
                v = lab.model.model.norm(v)
            values, indices = lab.model.lm_head(v).float().softmax(0).topk(8)
            lens.append(
                [
                    [tok.decode([int(t)]), round(float(s), 7)]
                    for t, s in zip(indices, values)
                ]
            )
        rows.append(
            dict(
                tokens=tokens,
                ids=ids,
                start=tokens.index("How"),
                scores=rounded(scores.T),
                lens=lens,
                embedding=rounded(h[:, 0, :32]),
            )
        )
    Y = torch.stack(last)
    result["rows"] = rows
    result["cosines"] = rounded(torch.nn.functional.cosine_similarity(Y, Y[:1], dim=-1))
    # Per-layer orthogonal principal axes, conditioned on the dataset contrast.
    torch.manual_seed(17)
    frames = []
    for i in range(X.shape[1]):
        center = X[:, i].mean(0)
        v = X[:, i] - center
        axis = dirs[i]
        v = v - (v @ axis)[:, None] * axis
        _, _, basis = torch.pca_lowrank(v, q=4, center=False)
        B = torch.cat([axis[:, None], basis[:, :2]], 1)
        pts = (torch.cat((X[:, i], Y[:, i])) - center) @ B
        frames.append(rounded(pts / pts.abs().max().clamp_min(1e-7)))
    result.update(frames=frames, labels=ref["labels"])
    save("paired", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    parser.add_argument("--small", action="store_true")
    parser.add_argument("--bf16", action="store_true")
    record(**vars(parser.parse_args()))
