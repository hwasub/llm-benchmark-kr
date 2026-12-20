"""Smoke test for an isolated reviewer. No submissions leave the browser."""

import os, sys
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    p = b.new_page(viewport={"width": 390, "height": 844})
    p.set_default_timeout(12000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(sys.argv[1].rstrip("/") + "/panel.html")
    p.wait_for_selector("#name:not(:empty)")
    assert p.locator("#pick option").count() == 192
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert p.locator(".answer").count() in [1, 3]
    for e in p.locator("#scores select").all():
        e.select_option("4")
    p.select_option("#use", "minor")
    p.select_option("#critical", "no")
    p.fill("#note", "화면 시험")
    p.click("#next")
    assert p.locator("#note").input_value() == ""
    p.reload()
    p.wait_for_selector("#name:not(:empty)")
    assert p.locator("#note").input_value() == "화면 시험"
    assert p.locator("#meter").evaluate("e=>e.value") == 1
    with p.expect_download() as f:
        p.click("#export")
    assert f.value.suggested_filename == "kr-review.json"
    p.set_viewport_size({"width": 1380, "height": 900})
    p.select_option("#pick", "191")
    assert p.locator("#next").is_disabled()
    assert not errors, errors
    print("192 blind items, draft, navigation, download and responsive layout OK")
    b.close()
