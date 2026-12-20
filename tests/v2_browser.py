"""End-to-end checks for a staged or public edition."""

from playwright.sync_api import sync_playwright
import os, sys

base = sys.argv[1].rstrip("/") + "/"
preview = "--preview" in sys.argv
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    p = b.new_page(viewport={"width": 1440, "height": 960})
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("response", lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None)
    p.set_default_timeout(24000)
    p.goto(base)
    p.wait_for_selector("#previous .order")
    p.evaluate("document.fonts.ready")
    d = p.evaluate("data")
    v = d["verification"]
    if not preview:
        assert (v["models"], v["answers"], v["cases"], v["turns"]) == (25, 6000, 120, 7000)
    assert p.locator("#chart .name").count() == v["models"]
    assert p.locator("#matrix tbody td").count() == v["models"] * 12
    assert p.locator("#chart img").evaluate_all("(a)=>a.every(x=>x.naturalWidth>0)")
    assert p.locator("#success-table tbody tr").count() == v["models"]
    assert p.locator("#error").inner_text() == ""
    if "--capture" in sys.argv:
        p.screenshot(path="docs/preview.png")
    for w in [320, 390, 768, 821, 1024, 1440]:
        p.set_viewport_size({"width": w, "height": 960})
        p.wait_for_timeout(90)
        if w in [390, 1440] and "--capture" in sys.argv:
            p.locator(".cost-map").screenshot(path=f"runs/v2/snapshots/v2-{w}.png")
            p.locator("#audit").screenshot(path=f"runs/v2/snapshots/v2-audit-{w}.png")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
        if w > 820:
            conflicts = p.locator("#scatter .dot span").evaluate_all(
                """els=>els.flatMap((e,i)=>els.slice(i+1).filter(o=>{const a=e.getBoundingClientRect(),b=o.getBoundingClientRect();return Math.min(a.right,b.right)-Math.max(a.left,b.left)>4 && Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>3}).map(o=>[e.textContent,o.textContent]))"""
            )
            assert not conflicts, (w, conflicts)
    for k in ["astra", "fable", "neon", "outside", "median", "combined", "custom"]:
        p.select_option("#judge", k)
        assert p.locator("#area-judge").input_value() == k
    p.locator("#w-astra").fill("0")
    p.locator("#w-fable").fill("0")
    assert (
        p.locator("#chart .name").first.inner_text().strip()
        == d["names"][max(d["scores"]["overall"]["neon"], key=d["scores"]["overall"]["neon"].get)]
    )
    p.click("#equal")
    p.select_option("#judge", "combined")
    for k in ["success", "style", *d["categories"], "quality"]:
        p.select_option("#vertical", k)
        assert p.locator("#scatter polyline").evaluate(
            '(e)=>getComputedStyle(e).strokeDasharray!=="none"'
        )
        if k == "style":
            score = {m: 100 - x["shared_rate"] for m, x in d["style"]["models"].items()}
        elif k == "success":
            score = {m: x["success"] for m, x in d["reliability"].items()}
        elif k == "quality":
            score = d["scores"]["overall"]["combined"]
        else:
            score = d["category_scores"]["combined"][k]
        prices = {m: u["usd"] for m, u in d["cost"]["models"].items()}
        edge = [
            m
            for m in prices
            if not any(
                prices[n] <= prices[m]
                and score[n] >= score[m]
                and (prices[n] < prices[m] or score[n] > score[m])
                for n in prices
            )
        ]
        assert set(p.locator("#scatter .optimal").evaluate_all("(a)=>a.map(x=>x.dataset.cost)")) == set(
            edge
        ), k
        assert p.locator("#scatter polyline").evaluate("(e)=>e.points.length") == len(edge)
    for m in d["models"]:
        p.select_option("#cost-model", m)
        assert p.locator(f'#scatter [data-cost="{m}"]').get_attribute("aria-pressed") == "true"
    p.select_option("#threshold", "-1")
    assert "실사용 성공" in p.locator("#cost-note").inner_text()
    p.locator("#cost-table th button").nth(4).click()
    vals = [float(x[1:]) for x in p.locator("#cost-table td:nth-child(5)").all_text_contents()]
    assert vals == sorted(vals)
    p.select_option("#case", "dialogue_4")
    assert p.locator("#answer1 .transcript").count() == 3
    assert p.locator("#answer1 details").count() == 4
    assert p.locator("#question-table tbody tr").count() == v["cases"]
    assert p.locator("#judges-table tbody tr").count() == 3
    assert p.locator("#pairs-table tbody tr td:nth-child(6)").count() == 3
    assert p.locator("#audit a[href='reliability.html']").count() == 1
    assert p.locator("#lab-summary tbody tr").count() == 2
    for path in [
        "report.html",
        "reliability.html",
        "methodology.html",
        "style-guide.html",
        "answers/general.html",
    ]:
        p.goto(base + path)
        if path == "report.html":
            assert p.locator("#appendix li").count() == v["cases"]
        if path == "reliability.html":
            assert "동일 조건 반복" in p.locator("body").inner_text()
            assert "최초 공동" in p.locator("body").inner_text()
            for item in d["experiment"].values():
                assert len(item["paired"]) == 48
            targets = p.locator('a[href^="answers/"]').evaluate_all("(a)=>a.map(x=>x.href)")
            if preview:
                assert targets
            for target in targets[:1]:
                p.goto(target)
                assert p.locator("#" + target.split("#")[-1]).count() == 1
                p.goto(base + path)
        if path.startswith("answers"):
            assert p.locator(".judge-rationale").count() == p.locator(".result-unit").count() * 3 > 0
        p.set_viewport_size({"width": 390, "height": 844})
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), path
        assert p.locator("thead th:not(:has(.order))").count() == 0, path
    assert not errors, errors
    print("Passed", v)
    b.close()
