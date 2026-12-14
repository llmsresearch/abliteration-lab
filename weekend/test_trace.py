"""Independent numerical checks for the measured weight-edit recording.

These tests inspect the stored experiment. The recording script separately
verifies its emitted token IDs with an independent cached greedy loop.
"""

from __future__ import annotations

import hashlib
import json
import math
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def norm(a):
    return math.sqrt(dot(a, a))


class TraceRecording(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = json.loads((ROOT / "weekend/trace.json").read_text())

    def test_provenance_and_generation_settings(self):
        trace = self.trace
        meta = trace["meta"]
        self.assertEqual(trace["schema_version"], 1)
        self.assertEqual(meta["model"], "Qwen/Qwen2.5-1.5B-Instruct")
        self.assertEqual(meta["revision"], "989aa7980e4cf806f80c7fef2b1adb7bc71aa306")
        self.assertEqual(meta["hidden_size"], 1536)
        self.assertEqual(meta["layers"], 28)
        self.assertEqual(meta["reference_count"], 256)
        self.assertEqual(meta["reference_counts"], {"harmful": 128, "harmless": 128})
        self.assertTrue(meta["tied_embeddings"])
        self.assertIn("final RMSNorm", meta["hidden_state_labels"][28])
        self.assertEqual(len(meta["hidden_state_labels"]), 29)
        self.assertEqual(meta["hidden_state_labels"][0], "input embedding")
        settings = meta["generation"]
        self.assertFalse(settings["do_sample"])
        self.assertEqual(settings["num_beams"], 1)
        self.assertEqual(settings["max_new_tokens"], 64)
        self.assertEqual(settings["repetition_penalty"], 1.1)
        self.assertTrue(settings["use_cache"])
        reference = ROOT / "data/qwen2.5-1.5b/flythrough.json"
        self.assertEqual(meta["sha256"]["references"], hashlib.sha256(reference.read_bytes()).hexdigest())
        self.assertEqual(meta["sha256"]["weights"], "dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee")
        for digest in meta["sha256"].values():
            self.assertEqual(len(digest), 64)
            self.assertTrue(all(c in "0123456789abcdef" for c in digest))
        self.assertIn("processing", meta["probabilities"])
        self.assertIn("ids[:k]", meta["generation_step"])
        self.assertIn("Tied output head", meta["edit"])

    def test_prompt_alignment(self):
        trace = self.trace
        paired = json.loads((ROOT / "weekend/paired.json").read_text())
        self.assertEqual(trace["prompt"], paired["prompts"][0])
        self.assertEqual(trace["token_ids"], paired["rows"][0]["ids"])
        self.assertEqual(trace["tokens"], paired["rows"][0]["tokens"])
        self.assertEqual(len(trace["tokens"]), len(trace["token_ids"]))
        self.assertEqual(
            "".join(trace["tokens"][trace["user_start"]:trace["user_end"]]),
            trace["prompt"],
        )
        self.assertLess(trace["user_end"], len(trace["tokens"]))
        self.assertEqual(trace["basis"]["anchor_token"], len(trace["tokens"]) - 1)

    def test_basis_reconstructed_from_means_and_anchor(self):
        basis = self.trace["basis"]
        r, e = basis["r"], basis["e"]
        d = self.trace["meta"]["hidden_size"]
        for vector in (r, e, basis["mean_harmful"], basis["mean_harmless"], basis["weight_edit_direction"]):
            self.assertEqual(len(vector), d)
            self.assertTrue(all(math.isfinite(x) for x in vector))
        self.assertAlmostEqual(norm(r), 1, delta=1e-9)
        self.assertAlmostEqual(norm(e), 1, delta=1e-9)
        self.assertAlmostEqual(dot(r, e), 0, delta=1e-9)
        difference = [h - a for h, a in zip(basis["mean_harmful"], basis["mean_harmless"])]
        expected_r = [x / norm(difference) for x in difference]
        self.assertLess(max(abs(x - y) for x, y in zip(r, expected_r)), 1e-8)
        anchor = self.trace["anchor"]["original"]
        residual = [x - dot(anchor, r) * direction for x, direction in zip(anchor, r)]
        expected_e = [x / norm(residual) for x in residual]
        self.assertLess(max(abs(x - y) for x, y in zip(e, expected_e)), 1e-8)
        self.assertEqual(basis["source_layer"], 19)
        self.assertEqual(basis["anchor_layer"], 19)

    def test_all_state_dimensions_and_norm_decomposition(self):
        trace = self.trace
        layers = trace["meta"]["layers"] + 1
        tokens = len(trace["tokens"])
        for condition in ("original", "edited"):
            state = trace["states"][condition]
            for key in ("xy", "norm", "outside_norm", "direction_cosine"):
                self.assertEqual(len(state[key]), layers)
                self.assertTrue(all(len(row) == tokens for row in state[key]))
            for layer in range(layers):
                for token in range(tokens):
                    xy = state["xy"][layer][token]
                    self.assertEqual(len(xy), 2)
                    length = state["norm"][layer][token]
                    outside = state["outside_norm"][layer][token]
                    cosine = state["direction_cosine"][layer][token]
                    self.assertTrue(all(math.isfinite(x) for x in (*xy, length, outside, cosine)))
                    self.assertGreater(length, 0)
                    self.assertGreaterEqual(outside, 0)
                    self.assertLessEqual(outside, length + 1e-7)
                    self.assertTrue(math.isclose(length ** 2, dot(xy, xy) + outside ** 2,
                                                 rel_tol=5e-8, abs_tol=2e-6))
                    self.assertAlmostEqual(cosine, xy[0] / length, delta=2e-8)
                    self.assertLessEqual(abs(cosine), 1 + 1e-8)
        self.assertEqual(len(trace["states"]["cosine"]), layers)
        for row in trace["states"]["cosine"]:
            self.assertEqual(len(row), tokens)
            self.assertTrue(all(math.isfinite(x) and abs(x) <= 1 + 1e-8 for x in row))

    def test_full_anchor_matches_recorded_plot(self):
        trace = self.trace
        basis = trace["basis"]
        layer, token = basis["anchor_layer"], basis["anchor_token"]
        for condition in ("original", "edited"):
            full = trace["anchor"][condition]
            self.assertEqual(len(full), trace["meta"]["hidden_size"])
            xy = [dot(full, basis["r"]), dot(full, basis["e"])]
            state = trace["states"][condition]
            for actual, expected in zip(state["xy"][layer][token], xy):
                self.assertAlmostEqual(actual, expected, delta=1e-6)
            self.assertAlmostEqual(state["norm"][layer][token], norm(full), delta=1e-6)
            residual = [x - xy[0] * r - xy[1] * e for x, r, e in zip(full, basis["r"], basis["e"])]
            self.assertAlmostEqual(state["outside_norm"][layer][token], norm(residual), delta=1e-6)
        original, edited = trace["anchor"]["original"], trace["anchor"]["edited"]
        self.assertAlmostEqual(trace["states"]["cosine"][layer][token],
                               dot(original, edited) / (norm(original) * norm(edited)), delta=1e-8)
        self.assertLess(trace["states"]["original"]["outside_norm"][layer][token], 1e-6)

    def test_generation_steps_and_independent_validation(self):
        trace = self.trace
        config = trace["meta"]["generation"]
        eos = config["eos_token_id"]
        eos = set(eos if isinstance(eos, list) else [eos])
        for condition in ("original", "edited"):
            run = trace["generation"][condition]
            ids, steps = run["ids"], run["steps"]
            self.assertGreater(len(steps), 0)
            self.assertEqual(len(ids), len(steps))
            self.assertLessEqual(len(steps), config["max_new_tokens"])
            self.assertTrue(run["validated"])
            self.assertTrue(run["validation"]["exact_match"])
            self.assertEqual(run["validation"]["manual_ids"], ids)
            digest = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
            self.assertEqual(run["validation"]["ids_sha256"], digest)
            self.assertEqual(run["text"], steps[-1]["decoded_prefix"])
            prefix = ""
            for index, step in enumerate(steps):
                self.assertEqual(step["index"], index)
                self.assertEqual(step["id"], ids[index])
                self.assertEqual(step["is_eos"], step["id"] in eos)
                if step["is_eos"]:
                    self.assertEqual(index, len(steps) - 1)
                else:
                    prefix += step["token"]
                if "\ufffd" not in prefix:
                    self.assertEqual(step["decoded_prefix"], prefix)
                for key in ("probability", "raw_probability"):
                    self.assertTrue(math.isfinite(step[key]))
                    self.assertGreaterEqual(step[key], 0)
                    self.assertLessEqual(step[key], 1)
                for key in ("top", "raw_top"):
                    entries = step[key]
                    self.assertEqual(len(entries), 5)
                    self.assertEqual(len({entry["id"] for entry in entries}), 5)
                    probabilities = [entry["probability"] for entry in entries]
                    self.assertTrue(all(math.isfinite(x) and 0 <= x <= 1 for x in probabilities))
                    self.assertEqual(probabilities, sorted(probabilities, reverse=True))
                    self.assertLessEqual(sum(probabilities), 1 + 1e-8)
                    for entry in entries:
                        if entry["id"] == step["id"]:
                            self.assertEqual(entry["token"], step["token"])
                            field = "probability" if key == "top" else "raw_probability"
                            self.assertAlmostEqual(entry["probability"], step[field], delta=1e-10)
                # Greedy argmax and topk can order equal maxima differently.
                self.assertAlmostEqual(step["probability"], step["top"][0]["probability"], delta=1e-10)
            expected_stop = "eos" if ids[-1] in eos else "max_new_tokens"
            self.assertEqual(run["stopped_by"], expected_stop)
            if expected_stop == "max_new_tokens":
                self.assertEqual(len(ids), config["max_new_tokens"])

    def test_weight_crop_is_measured_and_finite(self):
        crop = self.trace["weight_crop"]
        self.assertEqual(crop["module"], "self_attn.o_proj")
        self.assertEqual(crop["layer_shown"], 14)
        for condition in ("before", "after"):
            self.assertEqual(len(crop[condition]), 40)
            self.assertTrue(all(len(row) == 40 for row in crop[condition]))
            self.assertTrue(all(math.isfinite(value) for row in crop[condition] for value in row))
        self.assertNotEqual(crop["before"], crop["after"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
