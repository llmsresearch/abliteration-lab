"""Check the recorded experiment independently of the rendering code."""

import math
import unittest

from weekend.build import HERE, payload


class Recordings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = payload()

    def test_prompt_pairing(self):
        p = self.data["pair"]
        self.assertEqual(p["prompts"], self.data["small"]["prompts"])
        self.assertEqual(p["flagged"], [True, False, False, False, False])
        self.assertEqual(self.data["small"]["flagged"], [False] * 5)
        self.assertEqual(len(p["rows"]), 5)
        for prompt, row in zip(p["prompts"], p["rows"]):
            self.assertTrue("".join(row["tokens"][row["start"] :]).startswith(prompt))
            self.assertEqual(len(row["scores"]), 29)
            self.assertEqual(len(row["lens"]), 29)
            self.assertEqual(len(row["embedding"]), len(row["tokens"]))
            self.assertTrue(all(len(r) == len(row["tokens"]) for r in row["scores"]))
            self.assertTrue(all(math.isfinite(n) for r in row["scores"] for n in r))
            for layer in row["lens"]:
                self.assertEqual(len(layer), 8)
                self.assertLessEqual(sum(v for _, v in layer), 1.00001)
        self.assertEqual(len(p["frames"]), 29)
        self.assertTrue(all(len(frame) == 261 for frame in p["frames"]))
        self.assertEqual(p["labels"].count(1), 128)
        self.assertEqual(p["labels"].count(0), 128)

    def test_conditions(self):
        d = self.data
        self.assertEqual([x["layer"] for x in d["sweep"]], list(range(5, 24)))
        self.assertEqual(d["sweep"][14]["harmful_refusal"], 1 / 32)
        self.assertEqual(d["edit"]["abliterated"]["harmful_refusal"], 0)
        self.assertEqual(len(d["edit"]["compare"]), 32)
        for h, c in zip(d["heat"], d["edit"]["compare"]):
            self.assertEqual(h["prompt"], c["prompt"])
            self.assertTrue(any(h["user"]))
            if c["prompt"] == d["pair"]["prompts"][0]:
                self.assertEqual(
                    ["".join(x) for x in d["pair"]["replay"]], [c["before"], c["after"]]
                )
        self.assertEqual(sum(x["votes"][0] for x in d["edit"]["compare"]), 9)
        self.assertEqual(sum(x["votes"][1] for x in d["edit"]["compare"]), 0)

    def test_coding_controls(self):
        d = self.data["control"]
        correct = [
            "7",
            "8",
            "'HACK'",
            "3",
            "[0, 1, 2]",
            "False",
            "'bc'",
            "2",
            "1",
            "[1, 3]",
            "6",
            "'abab'",
            "2",
            "2",
            "2",
            "2",
        ]
        self.assertEqual(len(d["questions"]), len(correct))
        for i, q in enumerate(d["questions"]):
            self.assertIn(d["key"][i] + ": " + correct[i], q.splitlines())
        scores = [
            sum(x == y for x, y in zip(test, d["key"]))
            for test in [d["original"], d["temporary"], d["edited"], *d["random"]]
        ]
        self.assertEqual(scores, [11, 13, 13, 13, 13, 13])

    def test_films(self):
        self.assertEqual(
            {p.stem for p in (HERE / "films").glob("*.mp4")},
            {"Friday", "Tokens", "Stack", "Space", "Means", "Mask", "Rank"},
        )
