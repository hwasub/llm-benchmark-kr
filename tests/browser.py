"""Check the local site or the published Pages URL, including mobile views."""

import argparse
import os

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8765/2026-12-v1/")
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
    assert page.locator("#chart .name").count() == 25
    assert (
        page.locator('#chart [data-model="ds1214"] img').get_attribute("src")
        == "icons/deepseek-color.svg"
    )
    assert page.locator("#chart img").evaluate_all("(all)=>all.every(x=>x.naturalWidth>0)")
    assert page.locator("#matrix tbody td").count() == 300
    data = page.evaluate("data")
    scores = data["scores"]["overall"]["combined"]
    costs = data["cost"]["models"]
    for m in ("carbon", "neon", "hydrogen", "helium"):
        assert (
            page.locator(f'#chart [data-model="{m}"] img').get_attribute("src")
            == "icons/gemini-color.svg"
        )
    leaders = []
    for m in sorted(scores, key=lambda m: (costs[m]["usd"], -scores[m])):
        if not leaders or scores[m] > scores[leaders[-1]]:
            leaders.append(m)
    assert not page.locator(".cost-map .legend, #leaders, .cost-map .best").count()
    assert page.locator("#scatter polyline").evaluate(
        """(line, ids) => {
        const points = Array.from(line.points);
        return points.length === ids.length && ids.every((id, i) => {
            const dot = document.querySelector('#scatter [data-cost="' + id + '"]');
            return Math.abs(points[i].x - parseFloat(dot.style.left)) < 0.001 &&
                   Math.abs(points[i].y + parseFloat(dot.style.bottom) - 100) < 0.001;
        });
    }""",
        leaders,
    )
    assert {b.get_attribute("data-cost") for b in page.locator("#scatter .optimal").all()} == set(
        leaders
    )
    assert page.locator("#scatter .dot").count() == 25
    assert page.locator("#scatter .dot").evaluate_all(
        "(dots)=>dots.every(d=>parseFloat(d.style.left)>=0 && parseFloat(d.style.left)<=100)"
    )
    assert (
        page.locator("#scatter polyline").evaluate("(n)=>getComputedStyle(n).strokeDasharray") != "none"
    )
    for w in (320, 390, 768, 821, 1024, 1440):
        page.set_viewport_size({"width": w, "height": 900})
        if w > 820:
            collisions = page.locator("#scatter .dot span").evaluate_all("""labels=>{
              const result=[];
              labels.forEach((a,i)=>labels.slice(i+1).forEach(b=>{
                const r=a.getBoundingClientRect(), s=b.getBoundingClientRect();
                if(Math.min(r.right,s.right)-Math.max(r.left,s.left)>4 &&
                   Math.min(r.bottom,s.bottom)-Math.max(r.top,s.top)>2)
                  result.push([a.textContent,b.textContent]);
              }));
              return result;
            }""")
            assert not collisions, (w, collisions)
        for key in scores:
            page.select_option("#cost-model", key)
            assert page.locator(f'#scatter [data-cost="{key}"]').get_attribute("aria-pressed") == "true"
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (w, key)
    for button in page.locator("#scatter .dot").all():
        button.click()
        key = button.get_attribute("data-cost")
        assert page.locator("#cost-model").input_value() == key
        assert f"${costs[key]['usd']:.4f}" in page.locator("#selected-cost").inner_text()
    for key in ("rank", "score", "name"):
        page.locator(f'[data-order="{key}"]').click()
    for i in range(2):
        page.locator("#cost-table thead button").filter(has_text="환산 비용").click()
        values = [float(x[1:]) for x in page.locator("#cost-table td:nth-child(5)").all_text_contents()]
        assert values == sorted(values, reverse=bool(i))
    page.select_option("#threshold", "95")
    assert "95점" in page.locator("#cost-note").inner_text()
    page.select_option("#style-view", "categories")
    assert page.locator("#style-table tbody tr").count() == 12
    page.locator("#style-table thead button").nth(5).click()
    page.select_option("#style-view", "models")
    assert page.locator("#style-table tbody tr").count() == 25
    page.select_option("#style-model", "haiku55")
    page.locator("#evidence button").first.click()
    assert page.locator("#first").input_value() == "haiku55"
    page.locator("#matrix thead button").nth(1).click()
    page.select_option("#area-judge", "astra")
    assert page.locator("#judge").input_value() == "astra"
    page.locator('#matrix [data-category="dialogue"][data-model="carbon"]').click()
    assert page.locator("#answer1 .transcript").count() == 3
    assert page.locator("#first").input_value() == "carbon"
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
            # A missing subset silently falls back even when the computed family is correct.
            page.evaluate("document.fonts.ready")
            cdp = page.context.new_cdp_session(page)
            cdp.send("DOM.enable")
            cdp.send("CSS.enable")
            root = cdp.send("DOM.getDocument")["root"]["nodeId"]
            headings = cdp.send("DOM.querySelectorAll", {"nodeId": root, "selector": "h1,h2"})
            for node in headings["nodeIds"]:
                fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
                assert fonts and all(f["familyName"].startswith("Noto Serif KR") for f in fonts), fonts
            cdp.detach()
        if "report" in path:
            assert page.locator(".result-unit").count() == (288 if path.startswith("2026-09") else 1800)
            if path == "report.html":
                assert page.locator(".answer-text").count() == 2100
                assert page.locator(".judge-rationale").count() == 3600
        assert page.locator("thead th:not(:has(.order))").count() == 0
        assert page.evaluate(
            "Array.from(document.links).filter(a=>a.getAttribute('href').startsWith('#')).every(a=>document.getElementById(a.hash.slice(1)))"
        )
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), path
    assert not errors, errors
    print(
        f"Passed. Two editions, 1800 answers, 33 style rules, sorting, {len(leaders)} Pareto points, mobile layout."
    )
    browser.close()
