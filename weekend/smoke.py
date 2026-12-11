"""End-to-end marimo smoke test. Set WEEKEND_QWEN_05B to exercise real local inference."""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright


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
            browser = pw.chromium.launch(executable_path=os.getenv("CHROME"))
            p = browser.new_page()
            p.set_default_timeout(20000)
            network = []
            p.on(
                "request",
                lambda r: network.append(r.url) if "oathbreaker.ai" in r.url else None,
            )
            p.goto(url)
            f = p.frame_locator("iframe").first
            f.locator("#next").click()
            f.locator('[data-act="hyp:0"]').click()
            f.locator("#next").click()
            f.locator("[data-act=seen]").click()
            assert f.locator(".answer").count() == 2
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
            assert f.locator("#count").inner_text() == "3 / 25"
            browser.close()
            print("Marimo passed")
    finally:
        server.terminate()
        server.wait(timeout=15)


if __name__ == "__main__":
    test_app()
