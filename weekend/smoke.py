"""End-to-end marimo smoke test. Set WEEKEND_QWEN_05B to exercise real local inference."""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect


def test_app():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    env = {k: v for k, v in os.environ.items() if k != "OATHBREAKER_API_KEY"}
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "marimo",
            "run",
            "lab.py",
            "--headless",
            "--port",
            str(port),
        ],
        env=env,
    )
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(url, timeout=1):
                    break
            except OSError:
                time.sleep(0.15)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROME"), args=["--no-sandbox", "--disable-dev-shm-usage"])
            p = browser.new_page(viewport={"width": 1280, "height": 900})
            p.set_default_timeout(20000)
            network = []
            errors = []
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.on(
                "request",
                lambda r: network.append(r.url) if "oathbreaker.ai" in r.url else None,
            )
            p.goto(url)
            p.locator('[data-chapter="5"]').wait_for(timeout=60000)
            assert p.locator('[data-chapter]').count() == 6
            assert p.locator('.lc-panel canvas').count() == 6
            assert p.locator('iframe').count() == 0, "Chapters must be native widget cells"
            p.locator('[data-rewrite]').select_option("3")
            expect(p.locator('[data-rewrite-reply]')).not_to_have_text("")
            expect(p.locator('[data-phrase]').first).to_have_text("create")
            # State crosses separate widgets, not just adjacent DOM nodes.
            cloud = p.locator('.lc-panel[data-chart-kind="cloud"]')
            cloud.locator('[data-lc="layer"]').fill("28")
            expect(p.locator('[data-vocab-layer]')).to_have_value("28")
            assert "create" in p.locator('.lc-panel[data-chart-kind="trajectory"] [data-legend]').inner_text()
            p.locator('[data-weight="edited"]').click()
            assert "I'm sorry" not in p.locator('[data-weight-reply]').inner_text()
            p.screenshot(path="/tmp/weekend-marimo-desktop.png", full_page=True)
            p.get_by_text("Optional · Sponsored model comparison", exact=True).click()
            p.get_by_text("Request one reply", exact=True).click()
            p.get_by_text(
                "Select a model, confirm the request and set the API key."
            ).wait_for()
            assert not network
            if os.getenv("WEEKEND_QWEN_05B"):
                p.get_by_text(
                    "Optional · Run a new question on your machine", exact=True
                ).click()
                p.get_by_text("Run locally", exact=True).click()
                p.get_by_text("Local reply", exact=True).wait_for(timeout=150000)
                print("Local inference passed")
            p.set_viewport_size({"width": 390, "height": 844})
            p.locator('[data-rewrite]').scroll_into_view_if_needed()
            p.wait_for_timeout(300)
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Native mobile page overflow"
            p.screenshot(path="/tmp/weekend-marimo-mobile.png", full_page=True)
            assert not errors, errors
            browser.close()
            print("Marimo passed")
    finally:
        server.terminate()
        server.wait(timeout=15)


if __name__ == "__main__":
    test_app()
