"""Check the local site or the published Pages URL, including mobile views."""

import argparse
import os
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8765/")
parser.add_argument("--capture")
opts = parser.parse_args()
base = opts.url.rstrip("/") + "/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.goto(base)
    page.wait_for_selector("#previous .order")
    page.evaluate("document.fonts.ready")
    if opts.capture:
        page.screenshot(path=opts.capture)
    assert page.locator("#chart .name").count() == 13
    assert (
        page.locator('#chart [data-model="ds1214"] img').get_attribute("src")
        == "icons/deepseek-color.svg"
    )
    assert page.locator("#chart img").evaluate_all(
        "(all)=>all.every(x=>x.naturalWidth>0)"
    )
    assert page.locator("#matrix tbody td").count() == 156
    assert page.locator("#leaders button").all_text_contents() == [
        "Luna",
        "Terra",
        "Sol",
        "Astra",
        "Fable",
    ]
    assert page.locator("#scatter .optimal").count() == 5
    assert (
        page.locator("#scatter polyline").evaluate(
            "(n)=>getComputedStyle(n).strokeDasharray"
        )
        != "none"
    )
    for w in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": w, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    for button in page.locator("#scatter .dot").all():
        button.click()
        assert (
            button.get_attribute("aria-label")
            in page.locator("#selected-cost").inner_text()
        )
    for key in ("rank", "score", "name"):
        page.locator(f'[data-order="{key}"]').click()
    for i in range(2):
        page.locator("#cost-table thead button").filter(has_text="환산 비용").click()
        values = [
            float(x[1:])
            for x in page.locator("#cost-table td:nth-child(5)").all_text_contents()
        ]
        assert values == sorted(values, reverse=bool(i))
    page.select_option("#threshold", "95")
    assert "95점" in page.locator("#cost-note").inner_text()
    page.select_option("#style-view", "categories")
    assert page.locator("#style-table tbody tr").count() == 12
    page.locator("#style-table thead button").nth(5).click()
    page.select_option("#style-view", "models")
    assert page.locator("#style-table tbody tr").count() == 13
    page.select_option("#style-model", "haiku55")
    page.locator("#evidence button").first.click()
    assert page.locator("#first").input_value() == "haiku55"
    page.locator("#matrix thead button").nth(1).click()
    page.select_option("#area-judge", "astra")
    assert page.locator("#judge").input_value() == "astra"
    page.locator('#matrix [data-category="dialogue"][data-model="sol62"]').click()
    assert page.locator("#answer1 .transcript").count() == 3
    page.select_option("#case", "localization_1")
    assert "JSON 객체" in page.locator("#prompt details").text_content()
    for path in (
        "methodology.html",
        "style-guide.html",
        "2026-09/report.html",
        "report.html",
    ):
        page.goto(base + path)
        if path == "style-guide.html":
            assert page.locator(".rule").count() == 33
        if "report" in path:
            assert page.locator(".result-unit").count() == (
                288 if path.startswith("2026-09") else 936
            )
            if path == "report.html":
                assert page.locator(".answer-text").count() == 1092
                assert page.locator(".judge-rationale").count() == 1872
        assert page.locator("thead th:not(:has(.order))").count() == 0
        assert page.evaluate(
            "Array.from(document.links).filter(a=>a.getAttribute('href').startsWith('#')).every(a=>document.getElementById(a.hash.slice(1)))"
        )
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), path
    assert not errors, errors
    print(
        "Passed. Two editions, 936 answers, 33 style rules, sorting, five Pareto points, mobile layout."
    )
    browser.close()
