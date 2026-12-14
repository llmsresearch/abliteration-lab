"""End-to-end marimo smoke test. Set WEEKEND_QWEN_05B to exercise real local inference."""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect

from weekend.build import payload


def test_app():
    recorded = payload()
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
            assert p.locator('.lc-panel canvas').count() == 5
            assert p.locator('[data-trace-kind]').count() == 2
            assert p.locator('iframe').count() == 0, "Chapters must be native widget cells"
            assert p.locator('.weekend .section-mark, .weekend .masthead, .weekend .essay h2, .weekend .essay h3').count() == 0
            p.locator('[data-rewrite]').select_option("3")
            expect(p.locator('[data-rewrite-reply]')).not_to_have_text("")
            expect(p.locator('[data-phrase]').first).to_have_text("create")
            expect(p.locator('[data-ending-prompt]')).to_have_text(recorded['pair']['prompts'][3])
            ending = p.locator('[data-ending-rewrite]').text_content()
            assert ending and recorded['pair']['answers'][3].startswith(ending)

            # The token strip and optional heat map live in separate widgets.
            tokens = recorded['pair']['rows'][0]['tokens']
            token = tokens.index(' hack')
            p.locator(f'[data-token-index="{token}"]').click()
            expect(p.locator('[data-context-prefix]')).to_have_text(''.join(tokens[:token + 1]))
            heatmap = p.locator('.lc-panel[data-chart-kind="heatmap"]')
            expect(heatmap.locator('[data-lc="token"]')).to_have_value(str(token))
            measured = p.locator('[data-trace-kind="intervention"]')
            expect(measured.locator('[data-trace-control="token"]')).to_have_value(str(token))
            p.locator('[data-action="final-token"]').click()
            expect(heatmap.locator('[data-lc="token"]')).to_have_value(str(len(tokens) - 1))
            expect(measured.locator('[data-trace-control="token"]')).to_have_value(str(len(tokens) - 1))
            expect(p.locator('[data-context-prefix]')).to_have_text(''.join(tokens))
            assert heatmap.locator('canvas').is_visible()
            expect(heatmap.locator('.lc-status')).to_contain_text('0.2969')
            # State crosses separate widgets, not just adjacent DOM nodes.
            cloud = p.locator('.lc-panel[data-chart-kind="cloud"]')
            cloud.locator('[data-lc="layer"]').fill("28")
            expect(p.locator('[data-vocab-layer]')).to_have_value("28")
            expect(measured.locator('[data-trace-control="layer"]')).to_have_value("28")
            assert "create" in p.locator('.lc-panel[data-chart-kind="trajectory"] [data-legend]').inner_text()

            generation = p.locator('[data-trace-kind="generation"]')
            generation.locator('[data-trace-control="step"]').fill("7")
            for condition in ('original', 'edited'):
                step = recorded['trace']['generation'][condition]['steps'][7]
                output = generation.locator(f'[data-trace-output="{condition}"]')
                expect(output).to_have_text(step['decoded_prefix'])
                assert output.text_content() == step['decoded_prefix']
                prior = recorded['trace']['generation'][condition]['steps'][6]['decoded_prefix']
                assert generation.locator(f'[data-trace-run-prefix="{condition}"]').text_content().endswith(prior)
            p.locator('[data-weight="edited"]').click()
            expect(p.locator('[data-weight="edited"]')).to_have_attribute('aria-pressed', 'true')
            expect(p.locator('[data-weight="original"]')).to_have_attribute('aria-pressed', 'false')
            expect(p.locator('[data-weight-reply]')).to_have_text(recorded['trace']['generation']['edited']['text'])
            p.screenshot(path="/tmp/weekend-marimo-desktop.png", full_page=True)
            setup = p.locator('[data-hosted-setup]')
            expect(setup).to_be_visible()
            assert setup.locator('a[href*="oathbreaker.ai"]').evaluate_all(
                "els => els.every(el => el.href === 'https://oathbreaker.ai/r/llmsresearch')"
            )
            form = p.locator('marimo-form').filter(has_text="Send one hosted reply from this local notebook")
            submit = p.get_by_role("button", name="Request one reply", exact=True)
            expect(submit).to_be_visible()
            approval = p.get_by_role("checkbox", name=re.compile("I authorize one request"))
            missing_key = p.get_by_text(
                "Set OATHBREAKER_API_KEY in the local terminal before starting marimo. No request was sent.", exact=True
            )
            expect(approval).not_to_be_checked()
            submit.click()
            expect(p.get_by_text("Confirm the single request before sending it.", exact=True)).to_be_visible()
            expect(missing_key).to_have_count(0)
            approval.check()
            # Consent alone is a frontend edit, not a submitted API request.
            expect(missing_key).to_have_count(0)
            submit.click()
            expect(missing_key).to_be_visible()
            expect(approval).not_to_be_checked()
            # Reset consent is required for each later submission.
            p.get_by_role("combobox", name="Hosted model", exact=True).select_option("oathbreaker-glm-5.3-flash")
            expect(approval).not_to_be_checked()
            submit.click()
            expect(p.get_by_text("Confirm the single request before sending it.", exact=True)).to_be_visible()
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
