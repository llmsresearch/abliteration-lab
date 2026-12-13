"""Browser regression for the continuous recorded investigation.

Run with ``CHROME=/path/to/chromium python -m weekend.test_continuous``.
These checks exercise the rendered controls and compare their readouts with the
stored measurements. They do not rerun model inference or validate its quality.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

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
        page.wait_for_function("document.querySelectorAll('.instrument canvas').length === 6")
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
        return chart.locator("canvas").evaluate("c => c.toDataURL()")

    def test_01_recorded_narrative(self):
        page = self.open_page(1200)
        self.assertEqual(page.locator("h1").count(), 1)
        self.assertEqual(page.locator("[data-chapter]").count(), 6)
        self.assertEqual(page.locator(".instrument canvas").count(), 6)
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
        page.get_by_text("Methods, recordings and sources", exact=True).click()
        text = page.locator("main").inner_text()
        for disclosure in ("160 characters", "bfloat16", "random-direction", "13/16", "11/16"):
            self.assertIn(disclosure, text)
        page.locator('[data-weight="edited"]').click()
        pair = next(
            item for item in self.data["edit"]["compare"]
            if item["prompt"] == self.data["pair"]["prompts"][0]
        )
        self.assertEqual(page.locator("[data-weight-full]").text_content(), pair["after"])
        page.locator('[data-weight="original"]').click()
        self.assertEqual(page.locator("[data-weight-full]").text_content(), pair["before"])
        self.assert_no_overflow(page)

    def exercise(self, width):
        page = self.open_page(width)
        trajectory = self.chart(page, "trajectory")
        cloud = self.chart(page, "cloud")
        heatmap = self.chart(page, "heatmap")
        geometry = self.chart(page, "geometry")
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
        self.assertEqual(cloud.locator('[data-lc="labels"]').get_attribute("aria-pressed"), "false")
        self.assertIn("Reference prompts", cloud.locator("[data-legend]").inner_text())
        cloud.locator('[data-lc="reset"]').click()

        # Pin an actual recorded final-position value, including the mobile
        # internal scroll region. This catches canvas-coordinate mismatches.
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
        page.locator('[data-action="final-layer"]').click()
        page.wait_for_function("document.querySelector('[data-vocab-layer]').value === '28'")
        first_token = self.data["pair"]["rows"][0]["lens"][28][0][0]
        self.assertIn(first_token, page.locator("[data-original-vocab]").inner_text())
        self.assertIn("final", page.locator("[data-readout-note]").inner_text().lower())

        geometry.scroll_into_view_if_needed()
        before = self.bitmap(geometry)
        geometry.locator('[data-lc="strength"]').fill("0")
        page.wait_for_timeout(60)
        self.assertEqual(geometry.locator("[data-strength]").inner_text(), "0%")
        self.assertNotEqual(self.bitmap(geometry), before)
        old_projection = geometry.locator(".lc-status").inner_text()
        geometry.locator("canvas").focus()
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(60)
        self.assertNotEqual(geometry.locator(".lc-status").inner_text(), old_projection)
        geometry.locator('[data-lc="geometry-reset"]').click()
        self.assertEqual(geometry.locator('[data-lc="strength"]').input_value(), "100")

        weights.scroll_into_view_if_needed()
        before = self.bitmap(weights)
        weights.locator('[data-lc="weight-toggle"]').click()
        page.wait_for_timeout(60)
        self.assertNotEqual(self.bitmap(weights), before)
        if width < 640:
            self.assertGreater(weights.locator("canvas").bounding_box()["height"], 550)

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
        self.chart(page, "heatmap").locator('[data-lc="layer"]').fill("14")
        self.chart(page, "heatmap").locator('[data-lc="mode"]').select_option("difference")
        self.chart(page, "tradeoff").locator('[data-lc="cut"]').fill("14")
        self.chart(page, "geometry").locator('[data-lc="strength"]').fill("40")
        with page.expect_download() as download:
            page.locator('[data-action="report"]').click()
        saved = self.folder / "report.json"
        download.value.save_as(saved)
        report = json.loads(saved.read_text())
        self.assertEqual(report["selection"]["alt"], 4)
        self.assertEqual(report["selection"]["layer"], 14)
        self.assertEqual(report["selection"]["sourceLayer"], 14)
        self.assertEqual(report["selection"]["mode"], "difference")
        self.assertAlmostEqual(report["selection"]["strength"], 0.4)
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
        self.assertEqual(self.chart(page, "geometry").locator('[data-lc="strength"]').input_value(), "40")
        page.locator('[data-action="restart"]').click()
        page.wait_for_function("document.querySelector('[data-vocab-layer]').value === '19'")
        self.assertEqual(page.locator("[data-rewrite]").input_value(), "1")
        self.assertEqual(self.chart(page, "heatmap").locator('[data-lc="mode"]').input_value(), "raw")
        self.assertEqual(self.chart(page, "geometry").locator('[data-lc="strength"]').input_value(), "100")


if __name__ == "__main__":
    unittest.main(verbosity=2)
