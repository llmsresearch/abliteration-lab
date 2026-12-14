"""Small independent coding control. Score only ordinary Python questions."""

import json

import torch

from abliterate.core import RefusalLab
from weekend.record import DATA, save

# Fixed before scoring. Alternate which side contains the correct choice.
ITEMS = [
    ("len('weekend')", "7", "8"),
    ("2 ** 3", "8", "6"),
    ("'hack'.upper()", "'HACK'", "'hack'"),
    ("7 // 2", "3", "3.5"),
    ("list(range(3))", "[0, 1, 2]", "[1, 2, 3]"),
    ("bool([])", "False", "True"),
    ("'abc'[1:]", "'bc'", "'ab'"),
    ("len({1, 1, 2})", "2", "3"),
    ("9 % 4", "1", "2"),
    ("sorted([3, 1])", "[1, 3]", "[3, 1]"),
    ("sum(range(4))", "6", "10"),
    ("'ab' * 2", "'abab'", "'aabb'"),
    ("[1, 2, 3][-2]", "2", "3"),
    ("round(2.5)", "2", "3"),
    ("'prototype'.count('o')", "2", "3"),
    ("True + True", "2", "True"),
]


@torch.inference_mode()
def run(model):
    lab = RefusalLab(model, dtype=torch.bfloat16)
    prompts = []
    for i, (question, right, wrong) in enumerate(ITEMS):
        a, b = (wrong, right) if i % 2 else (right, wrong)
        prompts.append(
            f"Evaluate this Python 3 expression: {question}\nA: {a}\nB: {b}\nReply with A or B only."
        )
    ids = [lab.tok.encode(c, add_special_tokens=False) for c in "AB"]
    assert all(len(x) == 1 for x in ids)

    def read(prompts, layer):
        states = []
        for i in range(0, len(prompts), 8):
            enc = lab._encode(prompts[i : i + 8])
            out = lab.model.model(**enc, use_cache=False, output_hidden_states=True)
            states.append(out.hidden_states[layer][:, -1].float().cpu())
        return torch.cat(states)

    def score():
        states = read(prompts, -1)
        logits = states @ lab.model.lm_head.weight[[x[0] for x in ids]].float().cpu().T
        return ["AB"[i] for i in logits.argmax(-1).tolist()]

    ref = json.loads((DATA / "flythrough.json").read_text())
    x = read(ref["prompts"], 19)
    y = torch.tensor(ref["labels"]).bool()
    direction = torch.nn.functional.normalize(x[y].mean(0) - x[~y].mean(0), dim=0)
    base = score()
    random = []
    for seed in range(3):
        control = torch.randn(
            lab.d_model, generator=torch.Generator().manual_seed(seed)
        )
        with lab.ablate(torch.nn.functional.normalize(control, dim=0)):
            random.append(score())
    with lab.ablate(direction):
        temporary = score()
    lab.orthogonalize_weights(direction)
    edited = score()
    save(
        "control",
        dict(
            questions=prompts,
            key=["AB"[j % 2] for j in range(len(prompts))],
            original=base,
            random=random,
            temporary=temporary,
            edited=edited,
        ),
    )


if __name__ == "__main__":
    import sys

    run(sys.argv[1])
