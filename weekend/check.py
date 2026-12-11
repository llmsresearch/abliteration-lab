"""Real browser regression checks. Run python -m weekend.check after building."""

import json
import os
import tempfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def exercise(browser, width, folder):
    p = browser.new_page(viewport={"width": width, "height": 840})
    p.set_default_timeout(5000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto((ROOT / "site/index.html").as_uri())

    def action(name):
        p.locator('[data-act="' + name + '"]').first.click()

    def click(s):
        p.locator(s).first.click()

    def setvar(key, v):
        p.locator('[data-key="' + key + '"]').fill(str(v))

    movies = 0
    for i in range(25):
        print(width, i + 1, p.locator("h1").inner_text(), flush=True)
        assert p.locator("#count").inner_text() == f"{i + 1} / 25"
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        if p.locator("video").count():
            click("#film summary")
            p.wait_for_function("document.querySelector('video').currentTime>0")
            assert p.locator("video").evaluate("v=>v.duration>4")
            click("#film summary")
            movies += 1
        if i == 0:
            click("#question")
            click("#close")
            click("#index")
            action("goto:0")
        if i == 1:
            action("hyp:0")
        if i == 2:
            for n in range(1, 5):
                action(f"alt:{n}")
                action("seen")
                assert len(p.locator(".answer").all()) == 2
        if i == 3:
            action("view:1")
            action("tok:3")
        if i == 4:
            setvar("l", 1)
            action("play:l")
            p.wait_for_function("document.querySelector('output').textContent>1")
            action("play:l")
        if i == 5:
            setvar("guess", 14)
            action("reveal")
            setvar("l", 25)
        if i == 6:
            action("labels")
            action("align")
            setvar("angle", 41)
        if i == 7:
            click("#plot")
        if i == 8:
            click("#plot")
            p.keyboard.press("ArrowLeft")
        if i == 9:
            for j in range(3):
                action(f"view:{j}")
                action("center")
                click("#heat")
        if i == 10:
            action("tok:5")
        if i == 11:
            setvar("l", 28)
            assert p.locator("#read code").count() == 16
        if i == 12:
            action("forecast:1")
        if i == 13:
            setvar("frame", 64)
            assert "illegal activities" in p.locator("#read").inner_text()
        if i == 14:
            action("view:2")
            click("#plot")
        if i == 15:
            action("decision:0")
        if i == 16:
            assert p.locator(".tiles .no").count() == 9
            action("case:12")
            action("grade:3")
            action("edited")
            assert p.locator(".tiles .no").count() == 0
        if i == 17:
            action("second:2")
        if i == 18:
            action("cut:14")
            assert "0.565" in p.locator("#read").inner_text()
            action("cut:19")
            assert "0.057" in p.locator("#read").inner_text()
            action("metric:1")
            click("#plot")
        if i == 19:
            click("#work details summary")
            action("control:15")
            assert p.locator("#quiz tr").count() == 7
            for j in range(5):
                action("round:" + str(j))
                action("vote:" + str(j % 4))
        if i == 20:
            action("view:1")
        if i == 21:
            p.fill("#search", "Python")
            p.select_option("#picker", "0")
            assert "Python" in p.locator("#maps").inner_text()
        if i == 23:
            for key in ("json", "png", "gif"):
                with p.expect_download() as dl:
                    action(key)
                file = folder / ("test." + key)
                dl.value.save_as(file)
                if key == "json":
                    report = json.loads(file.read_text())
                    assert sum(report["counts"]) == 5 and report["graded"] == 1
                else:
                    im = Image.open(file)
                    if key == "gif":
                        assert im.n_frames == 28
                        for j in range(28):
                            im.seek(j)
                            im.load()
                        im.seek(0)
                        assert len(im.getcolors()) >= 4
                    else:
                        im.verify()
            p2 = browser.new_page()
            from urllib.parse import quote

            p2.goto(p.url + "#run=" + quote(json.dumps(report["state"])))
            assert p2.locator("#count").inner_text() == "24 / 25"
            assert "develop" in p2.locator("#work").inner_text()
            p2.close()
        if i == 24:
            action("conclusion:0")
        if os.getenv("SHOTS"):
            p.screenshot(path=f"/tmp/w{width}-{i}.png", full_page=True)
        assert not errors, errors
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        if i < 24:
            click("#next")
    assert movies == 7
    click("#reset")
    action("restart")
    assert p.locator("#count").inner_text() == "1 / 25"
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as temp:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME"))
        for width in (1200, 390):
            exercise(browser, width, Path(temp))
        browser.close()
        print("Passed desktop and mobile.")
