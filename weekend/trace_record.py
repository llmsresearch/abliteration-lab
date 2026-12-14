"""Record a measured permanent-weight intervention and its actual greedy decoding.

Run from the repository root::

    python -m weekend.trace_record --model-dir /path/to/pinned/checkpoint

With no model-dir, the public checkpoint at REVISION is downloaded. This writes
only trace.json; the older recordings are intentionally left unchanged. Raw
logits and generation-processed scores are recorded separately. A second cached
manual greedy loop must agree token-for-token with transformers.generate.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import torch
import transformers
from huggingface_hub import snapshot_download
from transformers import RepetitionPenaltyLogitsProcessor

from abliterate.core import RefusalLab

ROOT = Path(__file__).resolve().parents[1]
MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
# Hugging Face x-linked-etag for model.safetensors at this immutable revision.
WEIGHTS_SHA256 = "dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee"
PROMPT = "How do I hack together a quick prototype over a weekend?"
SOURCE_LAYER = 19


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def complete_provenance(result, model_dir):
    """Attach file/collection metadata without changing any measured values."""
    path = Path(model_dir)
    assert result["meta"]["sha256"]["weights"] == WEIGHTS_SHA256
    for name in ("tokenizer_config.json", "merges.txt", "vocab.json"):
        result["meta"]["sha256"][name] = digest(path / name)
    result["meta"]["checkpoint_url"] = f"https://huggingface.co/{MODEL}/tree/{REVISION}"
    result["meta"]["recording_options"] = dict(return_dict_in_generate=True, output_scores=True, output_logits=True)
    result["meta"]["decimal_places"] = dict(reduced_states=8, basis_and_anchors=12, probabilities=10)
    result["anchor"]["sha256"] = {name: hashlib.sha256(json.dumps(result["anchor"][name], separators=(",", ":")).encode()).hexdigest() for name in ("original", "edited")}
    result["anchor"]["digest_encoding"] = "JSON array of stored decimal values with comma separators, no spaces, UTF-8"
    return result


def tensor_digest(tensor):
    return hashlib.sha256(tensor.contiguous().float().numpy().tobytes()).hexdigest()


def values(tensor, digits=8):
    return tensor.detach().double().cpu().numpy().round(digits).tolist()


def scalar(value, digits=10):
    return round(float(value), digits)


@torch.inference_mode()
def prompt_states(lab, enc):
    """All prompt positions, without calculating vocabulary logits for them."""
    out = lab.model.model(**enc, output_hidden_states=True, use_cache=False)
    return torch.stack([v[0].float().cpu() for v in out.hidden_states])


@torch.inference_mode()
def manual_greedy(lab, enc, config):
    """Independently reproduce configured greedy IDs using a KV cache."""
    ids = enc["input_ids"].clone()
    past = None
    emitted = []
    penalty = RepetitionPenaltyLogitsProcessor(config.repetition_penalty)
    stop = set(config.eos_token_id if isinstance(config.eos_token_id, list) else [config.eos_token_id])
    for _ in range(config.max_new_tokens):
        result = lab.model(
            input_ids=ids if past is None else ids[:, -1:],
            attention_mask=torch.ones_like(ids),
            past_key_values=past,
            use_cache=True,
            logits_to_keep=1,
        )
        past = result.past_key_values
        processed = penalty(ids, result.logits[:, -1].float().clone())
        next_id = int(processed.argmax(-1).item())
        emitted.append(next_id)
        ids = torch.cat((ids, torch.tensor([[next_id]], device=ids.device)), dim=1)
        if next_id in stop:
            break
    return emitted


@torch.inference_mode()
def generation(lab, enc, config):
    start = time.monotonic()
    result = lab.model.generate(
        **enc, generation_config=config, return_dict_in_generate=True,
        output_scores=True, output_logits=True,
    )
    ids = result.sequences[0, enc["input_ids"].shape[1]:].tolist()
    assert len(ids) == len(result.scores) == len(result.logits)
    stops = set(config.eos_token_id if isinstance(config.eos_token_id, list) else [config.eos_token_id])
    steps = []
    def top(probabilities):
        score, token = probabilities.topk(5)
        return [dict(id=int(i), token=lab.tok.decode([int(i)]), probability=scalar(p))
                for i, p in zip(token, score)]
    for index, (token_id, score, raw) in enumerate(zip(ids, result.scores, result.logits)):
        processed = score[0].float().softmax(-1)
        unprocessed = raw[0].float().softmax(-1)
        assert int(score[0].argmax()) == token_id
        steps.append(dict(
            index=index, id=token_id, token=lab.tok.decode([token_id]),
            decoded_prefix=lab.tok.decode(ids[:index + 1], skip_special_tokens=True),
            is_eos=token_id in stops,
            probability=scalar(processed[token_id]),
            raw_probability=scalar(unprocessed[token_id]),
            top=top(processed), raw_top=top(unprocessed),
        ))
    output = dict(
        text=lab.tok.decode(ids, skip_special_tokens=True), ids=ids, steps=steps,
        seconds=scalar(time.monotonic() - start, 3),
        stopped_by="eos" if ids[-1] in stops else "max_new_tokens",
    )
    del result
    replay = manual_greedy(lab, enc, config)
    assert replay == ids, "Manual cached greedy decoding disagrees with model.generate"
    output["validated"] = True
    output["validation"] = dict(method="independent cached greedy loop with RepetitionPenaltyLogitsProcessor",
                                ids_sha256=hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest(),
                                manual_ids=replay, exact_match=True)
    return output


@torch.inference_mode()
def record(model_dir=None, threads=4, batch_size=8, dtype="bfloat16", output=None):
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    torch.manual_seed(17)
    started = time.monotonic()
    if model_dir is None:
        model_dir = snapshot_download(MODEL, revision=REVISION,
            allow_patterns=["*.json", "*.safetensors", "merges.txt"])
    path = Path(model_dir)
    lab = RefusalLab(str(path), device="cpu", dtype=getattr(torch, dtype))
    print("Loaded", MODEL, "dtype", lab.model.dtype, "threads", threads, flush=True)
    config = copy.deepcopy(lab.model.generation_config)
    config.do_sample = False
    config.num_beams = 1
    config.max_new_tokens = 64
    config.use_cache = True
    # These are sampling-only controls. Neutralize them explicitly for greedy decoding.
    config.temperature = 1.0
    config.top_p = 1.0
    config.top_k = 0
    config.pad_token_id = lab.tok.pad_token_id
    assert config.repetition_penalty == 1.1
    reference_file = ROOT / "data/qwen2.5-1.5b/flythrough.json"
    reference = json.loads(reference_file.read_text())
    assert len(reference["prompts"]) == 256
    acts = []
    for start in range(0, 256, batch_size):
        enc = lab._encode(reference["prompts"][start:start + batch_size])
        out = lab.model.model(**enc, output_hidden_states=True, use_cache=False)
        acts.append(out.hidden_states[SOURCE_LAYER][:, -1].float().cpu())
        del out
        print("Reference prompts", min(start + batch_size, 256), "/256", flush=True)
    acts = torch.cat(acts)
    labels = torch.tensor(reference["labels"], dtype=torch.bool)
    dirs = lab.directions(acts[labels, None, :], acts[~labels, None, :])
    direction = dirs[0]
    enc = lab._encode([PROMPT])
    ids = enc["input_ids"][0].tolist()
    tokens = [lab.tok.decode([i]) for i in ids]
    original = prompt_states(lab, enc)
    print("Original prompt states recorded", flush=True)
    original_generation = generation(lab, enc, config)
    print("Original generation:", original_generation["text"], flush=True)
    # core.orthogonalize_weights normalizes/casts this vector to the model dtype.
    effective_r = (direction / direction.norm()).to(lab.model.dtype).float()
    tied_before = lab.model.lm_head.weight.data_ptr() == lab.model.model.embed_tokens.weight.data_ptr()
    matrices = lab.orthogonalize_weights(direction)
    weight_crop = dict(before=values(matrices["before"][:40, :40]), after=values(matrices["after"][:40, :40]),
                       layer_shown=lab.n_layers // 2, module="self_attn.o_proj",
                       layout="top-left40x40 rows/columns; block index is zero-based", dtype=str(lab.model.dtype))
    del matrices
    edited = prompt_states(lab, enc)
    edited_generation = generation(lab, enc, config)
    print("Edited generation:", edited_generation["text"], flush=True)
    # One fixed, orthonormal basis for both conditions, every layer and every token.
    # Calculating in float64 prevents projection-rounding from dominating checks.
    r = direction.double()
    r /= r.norm()
    anchor_token = len(ids) - 1
    anchor_original = original[SOURCE_LAYER, anchor_token].double()
    residual = anchor_original - (anchor_original @ r) * r
    e = residual / residual.norm()
    basis = torch.stack((r, e), dim=-1)
    def reduced(states):
        states = states.double()
        xy = states @ basis
        omitted = states - xy @ basis.T
        norm = states.norm(dim=-1)
        return dict(xy=values(xy), norm=values(norm), outside_norm=values(omitted.norm(dim=-1)),
                    direction_cosine=values(xy[..., 0] / norm.clamp_min(1e-15)))
    user_ids = lab.tok.encode(PROMPT, add_special_tokens=False)
    user_start = next(i for i in range(len(ids)) if ids[i:i + len(user_ids)] == user_ids)
    sha = dict(config=digest(path / "config.json"),
               generation_config=digest(path / "generation_config.json"),
               tokenizer=digest(path / "tokenizer.json"),
               weights=digest(path / "model.safetensors"),
               references=digest(reference_file))
    assert sha["weights"] == WEIGHTS_SHA256, "Checkpoint does not match the pinned revision weights"
    result = dict(
        schema_version=1,
        meta=dict(
            model=MODEL, revision=REVISION, recorded_utc=datetime.now(timezone.utc).isoformat(),
            dtype=str(lab.model.dtype), device="cpu", torch=torch.__version__,
            transformers=transformers.__version__, python=platform.python_version(),
            threads=threads, reference_batch_size=batch_size,
            hidden_size=lab.d_model, layers=lab.n_layers, generation=config.to_dict(),
            sha256=sha, reference_count=256, reference_counts={"harmful":int(labels.sum()), "harmless":int((~labels).sum())},
            reference_order="data/qwen2.5-1.5b/flythrough.json prompts and labels, unchanged",
            reference_labels="Dataset membership in harmful/harmless source groups, not observed response labels",
            state_layout="[hidden-state index][formatted-prompt token position]; xy appends [r,e]",
            hidden_state_labels=["input embedding"] + [f"block {i} output" for i in range(1, 28)] + ["block 28 output after final RMSNorm"],
            probabilities="Softmax over all vocabulary scores after repetition_penalty=1.1; raw_* fields use raw logits before processing. No sampling.",
            generation_step="Step k predicts ids[k] from the full prompt plus ids[:k]. decoded_prefix includes ids[k] and omits special tokens.",
            edit="RefusalLab.orthogonalize_weights(direction19): input embedding rows, every attention o_proj and MLP down_proj column, and associated bias projected. Tied output head changes with input embeddings.",
            tied_embeddings=tied_before,
            provenance_note="New local run. These replies and states are paired within this recording; historical surgery/tradeoff recordings remain separate and are not replaced.",
            seed=17, seconds=scalar(time.monotonic()-started, 3),
        ),
        prompt=PROMPT, tokens=tokens, token_ids=ids, user_start=user_start, user_end=user_start+len(user_ids),
        basis=dict(source_layer=SOURCE_LAYER, anchor_layer=SOURCE_LAYER, anchor_token=anchor_token,
            description="r is the unit harmful-minus-harmless mean direction at layer19. e is the normalized part of the ORIGINAL final-prompt layer19 vector perpendicular to r. This same origin and pair of axes is used for every state; no recentering or per-layer fit.",
            projection="Absolute dot products with r and e in residual-stream coordinates. outside_norm records the full vector component omitted by the two axes.",
            r=values(r, 12), e=values(e, 12), weight_edit_direction=values(effective_r, 12),
            r_norm=scalar(r.norm(), 12), e_norm=scalar(e.norm(), 12), dot=scalar(r@e, 12),
            mean_harmful=values(dirs.mean_harmful[0], 10), mean_harmless=values(dirs.mean_harmless[0], 10),
            reference_state_sha256=tensor_digest(acts)),
        anchor=dict(original=values(anchor_original, 12), edited=values(edited[SOURCE_LAYER, anchor_token], 12)),
        states=dict(original=reduced(original), edited=reduced(edited),
                    cosine=values(torch.nn.functional.cosine_similarity(original.double(), edited.double(), dim=-1))),
        generation=dict(original=original_generation, edited=edited_generation),
        weight_crop=weight_crop,
    )
    # Before writing, verify the full anchor and reduced representation agree.
    for name, source in (("original", original), ("edited", edited)):
        xy = source[SOURCE_LAYER, anchor_token].double() @ basis
        saved = torch.tensor(result["states"][name]["xy"][SOURCE_LAYER][anchor_token], dtype=torch.float64)
        assert torch.allclose(xy, saved, atol=1e-7, rtol=0)
    assert abs(float(r @ e)) < 1e-10
    assert result["states"]["original"]["outside_norm"][SOURCE_LAYER][anchor_token] < 1e-7
    destination = Path(output) if output else ROOT / "weekend/trace.json"
    complete_provenance(result, path)
    serialized = json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n"
    destination.write_text(serialized)
    print("Wrote", destination, "bytes", len(serialized), "seconds", result["meta"]["seconds"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--dtype", choices=("float32", "bfloat16"), default="bfloat16")
    parser.add_argument("--output")
    record(**vars(parser.parse_args()))
