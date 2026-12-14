"""Browser regression for the continuous recorded investigation.

Run with ``CHROME=/path/to/chromium python -m weekend.test_continuous``.
These checks exercise the rendered controls and compare their readouts with the
stored measurements. They do not rerun model inference or validate its quality.
"""

from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from weekend.build import document, payload


class ContinuousReader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = payload()
        cls.temp = tempfile.TemporaryDirectory(prefix="weekend-reader-test-")
        cls.folder = Path(cls.temp.name)
        cls.page_file = cls.folder / "index.html"
        cls.page_file.write_text(document(), encoding="utf8")
        cls.pw = sync_playwright().start()
        executable = os.environ.get("CHROME")
        if not executable and Path("/tmp/chromium").exists():
            executable = "/tmp/chromium"
        cls.browser = cls.pw.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.temp.cleanup()

    def open_page(self, width):
        page = self.browser.new_page(viewport={"width": width, "height": 900})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(self.page_file.as_uri())
        page.locator('.instrument[data-chart="trajectory"] canvas').wait_for()
        page.wait_for_function("document.querySelectorAll('.lc-panel canvas').length === 5 && document.querySelectorAll('[data-trace-kind]').length === 2")
        self.addCleanup(page.close)
        self.addCleanup(lambda: self.assertEqual(errors, [], "Browser JavaScript errors"))
        return page

    def assert_no_overflow(self, page):
        self.assertLessEqual(
            page.evaluate("document.documentElement.scrollWidth - innerWidth"),
            1,
            "The reader must not create document-level horizontal scrolling",
        )

    @staticmethod
    def chart(page, kind):
        return page.locator(f'.instrument[data-chart="{kind}"]')

    @staticmethod
    def bitmap(chart):
        image = chart.locator("canvas").evaluate(
            "c => new Promise(resolve => requestAnimationFrame(() => "
            "requestAnimationFrame(() => resolve(c.toDataURL()))))"
        )
        return hashlib.sha256(image.encode()).hexdigest()

    @staticmethod
    def reveal(target):
        """Reach an optional experiment by opening only its enclosing details."""
        for details in target.locator("xpath=ancestor::details").all():
            if not details.evaluate("e => e.open"):
                details.locator(":scope > summary").click()

    def test_01_recorded_narrative(self):
        page = self.open_page(1200)
        self.assertEqual(page.locator("h1").count(), 1)
        self.assertEqual(page.locator("[data-chapter]").count(), 6)
        self.assertEqual(page.locator(".lc-panel canvas").count(), 5)
        self.assertEqual(page.locator("[data-trace-kind]").count(), 2)
        self.assertEqual(page.locator(".section-mark, .masthead, .essay h2, .essay h3").count(), 0)
        for index in range(1, 5):
            page.locator("[data-rewrite]").select_option(str(index))
            self.assertEqual(
                page.locator("[data-rewrite-full]").text_content(),
                self.data["pair"]["answers"][index],
            )
            self.assertEqual(
                page.locator("[data-original-full]").text_content(),
                self.data["pair"]["answers"][0],
            )
            self.assertEqual(
                page.locator("[data-ending-prompt]").text_content(),
                self.data["pair"]["prompts"][index],
            )
            ending = page.locator("[data-ending-rewrite]").text_content()
            self.assertTrue(ending)
            self.assertTrue(self.data["pair"]["answers"][index].startswith(ending))
        page.get_by_text("Methods, recordings and sources", exact=True).click()
        self.reveal(page.locator("[data-coding-question]"))
        text = page.locator("main").inner_text()
        for disclosure in ("160 characters", "bfloat16", "random-direction", "13/16", "11/16"):
            self.assertIn(disclosure, text)
        page.locator('[data-weight="edited"]').click()
        expect(page.locator('[data-weight="edited"]')).to_have_attribute("aria-pressed", "true")
        expect(page.locator('[data-weight="original"]')).to_have_attribute("aria-pressed", "false")
        pair = {
            "before": self.data["trace"]["generation"]["original"]["text"],
            "after": self.data["trace"]["generation"]["edited"]["text"],
        }
        self.assertEqual(page.locator("[data-weight-full]").text_content(), pair["after"])
        page.locator('[data-weight="original"]').click()
        expect(page.locator('[data-weight="original"]')).to_have_attribute("aria-pressed", "true")
        expect(page.locator('[data-weight="edited"]')).to_have_attribute("aria-pressed", "false")
        self.assertEqual(page.locator("[data-weight-full]").text_content(), pair["before"])
        ending_edit = page.locator("[data-ending-edit]").text_content()
        self.assertTrue(ending_edit)
        self.assertTrue(pair["after"].startswith(ending_edit))

        tokens = self.data["pair"]["rows"][0]["tokens"]
        hack = tokens.index(" hack")
        page.locator(f'[data-token-index="{hack}"]').click()
        self.assertEqual(page.locator("[data-context-prefix]").text_content(), "".join(tokens[:hack + 1]))
        self.assertNotIn("quick prototype", page.locator("[data-context-prefix]").text_content())
        page.locator('[data-action="final-token"]').click()
        self.assertEqual(page.locator("[data-context-prefix]").text_content(), "".join(tokens))
        self.assertIn("whole question", page.locator("[data-token-readout]").inner_text())
        expect(page.locator('[data-trace-control="token"]')).to_have_value(str(len(tokens) - 1))
        self.assert_no_overflow(page)

    def exercise(self, width):
        page = self.open_page(width)
        trajectory = self.chart(page, "trajectory")
        cloud = self.chart(page, "cloud")
        heatmap = self.chart(page, "heatmap")
        measured = page.locator('[data-trace-kind="intervention"]')
        generation = page.locator('[data-trace-kind="generation"]')
        weights = self.chart(page, "weights")
        tradeoff = self.chart(page, "tradeoff")

        # One layer control must update every view of the same paired run.
        trajectory.locator('[data-lc="layer"]').fill("7")
        page.wait_for_function("[...document.querySelectorAll('[data-lc=layer]')].every(e => e.value === '7')")
        self.assertEqual(page.locator("[data-vocab-layer]").input_value(), "7")
        before = self.bitmap(trajectory)
        trajectory.locator("canvas").focus()
        page.keyboard.press("ArrowRight")
        page.wait_for_function("document.querySelector('[data-vocab-layer]').value === '8'")
        self.assertNotEqual(self.bitmap(trajectory), before)
        trajectory.locator('[data-lc="play"]').click()
        page.wait_for_function("Number(document.querySelector('[data-vocab-layer]').value) > 8")
        trajectory.locator('[data-lc="play"]').click()

        # Camera and labels must affect the projected reference chart.
        cloud.scroll_into_view_if_needed()
        before = self.bitmap(cloud)
        cloud.locator("canvas").focus()
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(60)
        self.assertNotEqual(self.bitmap(cloud), before)
        cloud.locator('[data-lc="labels"]').click()
        expect(cloud.locator('[data-lc="labels"]')).to_have_attribute("aria-pressed", "false")
        self.assertIn("Reference prompts", cloud.locator("[data-legend]").inner_text())
        cloud.locator('[data-lc="reset"]').click()

        # Pin an actual recorded final-position value, including the mobile
        # internal scroll region. This catches canvas-coordinate mismatches.
        self.reveal(heatmap)
        heatmap.locator('[data-lc="layer"]').fill("19")
        heatmap.locator('[data-lc="mode"]').select_option("raw")
        heatmap.scroll_into_view_if_needed()
        stage = heatmap.locator(".lc-stage")
        if width < 620:
            stage.evaluate("e => e.scrollLeft = e.scrollWidth")
            self.assertGreater(stage.evaluate("e => e.scrollLeft"), 0)
        canvas = heatmap.locator("canvas")
        canvas_box = canvas.bounding_box()
        canvas_width = canvas.evaluate("c => c.width / Math.min(devicePixelRatio, 2)")
        tokens = self.data["pair"]["rows"][0]["tokens"]
        token_count = len(tokens) - self.data["pair"]["rows"][0]["start"]
        x = 45 + (token_count - 0.5) * (canvas_width - 65) / token_count
        y = 42 + (28 - 19) * 7.05 + 7.05 / 2
        # CSS constrains the canvas to the panel's content width. Its backing
        # coordinates can be wider, so mirror the browser's coordinate map.
        page.mouse.click(
            canvas_box["x"] + x * canvas_box["width"] / canvas_width,
            canvas_box["y"] + y,
        )
        expected = self.data["pair"]["rows"][0]["scores"][19][-1]
        page.wait_for_function(
            "v => document.querySelector('.instrument[data-chart=heatmap] .lc-status').textContent.includes(v)",
            arg=f"{expected:.4f}",
        )
        raw = self.bitmap(heatmap)
        heatmap.locator('[data-lc="mode"]').select_option("relative")
        page.wait_for_timeout(60)
        self.assertNotEqual(self.bitmap(heatmap), raw)
        heatmap.locator('[data-lc="mode"]').select_option("difference")
        page.wait_for_timeout(60)
        self.assertLessEqual(canvas.bounding_box()["height"], 400)

        # The final-layer readout must use the saved output-head probabilities.
        self.reveal(page.locator('[data-action="final-layer"]'))
        page.locator('[data-action="final-layer"]').click()
        page.wait_for_function("document.querySelector('[data-vocab-layer]').value === '28'")
        first_token = self.data["pair"]["rows"][0]["lens"][28][0][0]
        self.assertIn(first_token, page.locator("[data-original-vocab]").inner_text())
        self.assertIn("final", page.locator("[data-readout-note]").inner_text().lower())

        measured.scroll_into_view_if_needed()
        trace = self.data["trace"]
        token = len(trace["tokens"]) - 1
        measured.locator('[data-trace-control="token"]').select_option(str(token))
        measured.locator('[data-trace-control="layer"]').fill("19")
        expect(heatmap.locator('[data-lc="token"]')).to_have_value(str(token))
        expect(page.locator("[data-vocab-layer]")).to_have_value("19")
        for condition in ("original", "edited"):
            values = trace["states"][condition]
            expected = {
                "x": values["xy"][19][token][0],
                "y": values["xy"][19][token][1],
                "outside": values["outside_norm"][19][token],
                "norm": values["norm"][19][token],
            }
            for field, value in expected.items():
                expect(measured.locator(f'[data-trace-value="{condition}-{field}"]')).to_have_text(f"{value:.3f}")
        plane = measured.locator('.lt-plot').first
        before = self.bitmap(plane)
        plane.locator("canvas").focus()
        page.keyboard.press("ArrowLeft")
        expect(measured.locator('[data-trace-control="layer"]')).to_have_value("18")
        expect(heatmap.locator('[data-lc="layer"]')).to_have_value("18")
        self.assertNotEqual(self.bitmap(plane), before)
        measured.locator('[data-trace-control="layers-play"]').click()
        page.wait_for_function("Number(document.querySelector('[data-trace-control=layer]').value) > 18")
        measured.locator('[data-trace-control="layers-play"]').click()

        generation.scroll_into_view_if_needed()
        generation.locator('[data-trace-control="step"]').fill("5")
        for condition in ("original", "edited"):
            step = trace["generation"][condition]["steps"][5]
            output = generation.locator(f'[data-trace-output="{condition}"]')
            expect(output).to_have_text(step["decoded_prefix"])
            self.assertEqual(output.text_content(), step["decoded_prefix"])
            prefix = generation.locator(f'[data-trace-run-prefix="{condition}"]').text_content()
            self.assertTrue(prefix.startswith("Full input prompt:\n" + "".join(trace["tokens"])))
            self.assertTrue(prefix.endswith(trace["generation"][condition]["steps"][4]["decoded_prefix"]))
            next_text = generation.locator(f'[data-trace-next="{condition}"]').text_content()
            displayed = float(re.search(r"([\d.]+)%", next_text).group(1))
            rounding = 0.00051 if step["probability"] < 0.01 else 0.05001
            self.assertAlmostEqual(displayed, step["probability"] * 100, delta=rounding)
            raw_text = generation.locator(f'[data-trace-raw="{condition}"]').text_content()
            raw_percent, processed_percent = map(float, re.findall(r"([\d.]+)%", raw_text))
            rounding = 0.00051 if step["raw_probability"] < 0.01 else 0.05001
            self.assertAlmostEqual(raw_percent, step["raw_probability"] * 100, delta=rounding)
            rounding = 0.00051 if step["probability"] < 0.01 else 0.05001
            self.assertAlmostEqual(processed_percent, step["probability"] * 100, delta=rounding)
            for candidate in step["top"]:
                fill = generation.locator(f'[data-trace-run="{condition}"] [data-trace-candidate="{candidate["id"]}"] .lt-prob-fill')
                # CSSOM serializes percentage widths to about six significant
                # digits; this still distinguishes absolute from top-k scaling.
                self.assertAlmostEqual(float(fill.evaluate("e => parseFloat(e.style.width)")), candidate["probability"] * 100, delta=1e-4)
        generation.locator('[data-trace-control="play"]').click()
        page.wait_for_function("Number(document.querySelector('[data-trace-control=step]').value) > 5")
        generation.locator('[data-trace-control="play"]').click()
        generation.locator('[data-trace-control="restart"]').click()
        expect(generation.locator('[data-trace-control="step"]')).to_have_value("0")
        generation.locator('[data-trace-rail="original"] [data-trace-step-index="13"]').click()
        expect(generation.locator('[data-trace-control="step"]')).to_have_value("13")
        for condition in ("original", "edited"):
            expect(generation.locator(f'[data-trace-output="{condition}"]')).to_have_text(trace["generation"][condition]["steps"][13]["decoded_prefix"])
        measured.locator('[data-trace-control="layer"]').fill("3")
        expect(generation.locator('[data-trace-control="step"]')).to_have_value("13")
        for condition in ("original", "edited"):
            expect(generation.locator(f'[data-trace-output="{condition}"]')).to_have_text(trace["generation"][condition]["steps"][13]["decoded_prefix"])
        last_step = max(len(trace["generation"][condition]["steps"]) for condition in ("original", "edited")) - 1
        generation.locator('[data-trace-control="step"]').fill(str(last_step))
        for condition in ("original", "edited"):
            output = generation.locator(f'[data-trace-output="{condition}"]')
            expect(output).to_have_text(trace["generation"][condition]["text"])
            self.assertEqual(output.text_content(), trace["generation"][condition]["text"])

        self.reveal(weights)
        weights.scroll_into_view_if_needed()
        before = self.bitmap(weights)
        weights.locator('[data-lc="weight-toggle"]').click()
        page.wait_for_timeout(60)
        self.assertNotEqual(self.bitmap(weights), before)
        if width < 640:
            self.assertGreater(weights.locator("canvas").bounding_box()["height"], 550)

        self.reveal(tradeoff)
        tradeoff.locator('[data-lc="cut"]').fill("14")
        page.wait_for_function("document.querySelector('.instrument[data-chart=tradeoff] .lc-status').textContent.includes('KL 0.565')")
        tradeoff.locator('[data-lc="cut"]').fill("19")
        page.wait_for_function("document.querySelector('.instrument[data-chart=tradeoff] .lc-status').textContent.includes('KL 0.057')")
        self.assertIn("harmful 1/32", tradeoff.locator(".lc-status").inner_text())
        before = self.bitmap(tradeoff)
        tradeoff.locator('[data-lc="scatter"]').click()
        page.wait_for_timeout(60)
        self.assertNotEqual(self.bitmap(tradeoff), before)

        page.locator(".coding-check summary").click()
        page.locator("[data-coding-question]").select_option("15")
        self.assertEqual(page.locator("[data-coding-rows] tr").count(), 6)
        self.assertIn("True + True", page.locator("[data-coding-prompt]").inner_text())
        self.assert_no_overflow(page)
        if os.environ.get("SHOTS"):
            page.screenshot(path=str(self.folder / f"reader-{width}.png"), full_page=True)
            shutil.copy(self.folder / f"reader-{width}.png", f"/tmp/reader-{width}.png")

    def test_02_desktop_interactions(self):
        self.exercise(1200)

    def test_03_mobile_interactions(self):
        self.exercise(390)

    def test_04_resize(self):
        page = self.open_page(1200)
        page.set_viewport_size({"width": 390, "height": 900})
        weights = self.chart(page, "weights")
        self.reveal(weights)
        weights.scroll_into_view_if_needed()
        page.wait_for_timeout(100)
        self.assertGreater(weights.locator("canvas").bounding_box()["height"], 550)
        self.assert_no_overflow(page)
        page.set_viewport_size({"width": 1200, "height": 900})
        page.wait_for_timeout(100)
        self.assertLess(weights.locator("canvas").bounding_box()["height"], 500)
        self.assert_no_overflow(page)

    def test_05_export_share_and_reset(self):
        page = self.open_page(1200)
        page.locator("[data-rewrite]").select_option("4")
        self.reveal(self.chart(page, "heatmap"))
        self.chart(page, "heatmap").locator('[data-lc="layer"]').fill("14")
        self.chart(page, "heatmap").locator('[data-lc="mode"]').select_option("difference")
        self.reveal(self.chart(page, "tradeoff"))
        self.chart(page, "tradeoff").locator('[data-lc="cut"]').fill("14")
        page.locator('[data-trace-control="step"]').fill("13")
        with page.expect_download() as download:
            page.locator('[data-action="report"]').click()
        saved = self.folder / "report.json"
        download.value.save_as(saved)
        report = json.loads(saved.read_text())
        self.assertEqual(report["selection"]["alt"], 4)
        self.assertEqual(report["selection"]["layer"], 14)
        self.assertEqual(report["selection"]["sourceLayer"], 14)
        self.assertEqual(report["selection"]["mode"], "difference")
        self.assertEqual(report["selection"]["traceStep"], 13)
        self.assertEqual(report["measured_trace"]["generation_step"], 13)
        self.assertEqual(report["measured_trace"]["edited_step"], self.data["trace"]["generation"]["edited"]["steps"][13])
        self.assertEqual(report["responses"]["rewrite"], self.data["pair"]["answers"][4])
        self.assertEqual(
            report["measurements"]["original_projection"],
            self.data["pair"]["rows"][0]["scores"][14][-1],
        )
        self.assertEqual(report["measurements"]["temporary_intervention"]["layer"], 14)

        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        page.locator('[data-action="share"]').click()
        page.wait_for_function("document.querySelector('[data-export-status]').textContent.includes('copied')")
        shared = page.evaluate("navigator.clipboard.readText()")
        self.assertIn("#experiment=", shared)
        page.goto(shared)
        page.wait_for_function("document.querySelector('[data-vocab-layer]').value === '14'")
        self.assertEqual(page.locator("[data-rewrite]").input_value(), "4")
        self.assertEqual(self.chart(page, "heatmap").locator('[data-lc="mode"]').input_value(), "difference")
        expect(page.locator('[data-trace-control="step"]')).to_have_value("13")
        page.locator('[data-action="restart"]').click()
        page.wait_for_function("document.querySelector('[data-vocab-layer]').value === '19'")
        self.assertEqual(page.locator("[data-rewrite]").input_value(), "1")
        expect(self.chart(page, "heatmap").locator('[data-lc="mode"]')).to_have_value("raw")
        expect(page.locator('[data-trace-control="step"]')).to_have_value("0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
