"""End-to-end checks for a staged or public edition."""

from playwright.sync_api import sync_playwright
import os, sys

base = sys.argv[1].rstrip("/") + "/"
preview = "--preview" in sys.argv
draft = "--draft" in sys.argv
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    p = b.new_page(viewport={"width": 1440, "height": 960})
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("response", lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None)
    p.set_default_timeout(24000)
    p.goto(base)
    p.wait_for_selector('html[data-ready="true"]')
    p.evaluate("document.fonts.ready")
    d = p.evaluate("data")
    v = d["verification"]
    if not preview:
        assert (v["models"], v["answers"], v["cases"], v["turns"]) == (26, 6240, 120, 7280)
    assert p.locator("#chart .name").count() == v["models"]
    assert p.locator("#matrix tbody td").count() == v["models"] * 12
    p.wait_for_function("Array.from(document.querySelectorAll('#chart img')).every(img => img.complete)")
    assert p.locator("#chart img").evaluate_all("(a)=>a.every(x=>x.naturalWidth>0)")
    assert p.locator("#success-table tbody tr").count() == v["models"]
    assert p.locator("#error").inner_text() == ""
    assert not p.locator('#cost-note, #history, a[href*="panel.html"]').count()
    assert p.locator("#rates th").count() == 5
    quality = p.locator("#cost-table tbody td:nth-child(2)").evaluate_all(
        "(cells) => cells.map(c => Number(c.dataset.sort))"
    )
    assert quality == sorted(d["scores"]["overall"]["combined"].values(), reverse=True)
    assert p.locator("#cost-table th:nth-child(2)").get_attribute("aria-sort") == "descending"
    if not preview:
        assert "50%씩" in p.locator("#metric-description").inner_text()
        assert p.locator("#cost-model").input_value() == "luna6"
        assert p.locator('#scatter [aria-pressed="true"]').get_attribute("data-cost") == "luna6"
    if "--capture" in sys.argv:
        p.screenshot(path="docs/preview.png")
    for w in [320, 390, 768, 821, 1024, 1440]:
        p.set_viewport_size({"width": w, "height": 960})
        p.wait_for_timeout(90)
        if w in [390, 1440] and "--capture" in sys.argv:
            p.locator("#rank").screenshot(path=f"runs/v2/snapshots/rank-{w}.png")
            p.locator(".cost-map").screenshot(path=f"runs/v2/snapshots/v2-{w}.png")
            p.locator("#audit").screenshot(path=f"runs/v2/snapshots/v2-audit-{w}.png")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
        if w > 820:
            conflicts = p.locator("#scatter .dot span").evaluate_all(
                """els=>els.flatMap((e,i)=>els.slice(i+1).filter(o=>{const a=e.getBoundingClientRect(),b=o.getBoundingClientRect();return Math.min(a.right,b.right)-Math.max(a.left,b.left)>4 && Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>3}).map(o=>[e.textContent,o.textContent]))"""
            )
            assert not conflicts, (w, conflicts)
    if not preview:
        assert p.locator("#difference tbody tr").count() == 3
        p.select_option("#first", "opus56")
        p.select_option("#second", "opus55")
        assert p.locator("#difference tbody tr").count() == 3
        assert "325쌍" in p.locator("#difference").inner_text()
        p.select_option("#second", p.locator("#first").input_value())
        assert p.locator("#difference tbody tr").count() == 0
        p.select_option("#second", "luna6")
        assert p.locator("#difference tbody tr").count() == 3
        assert p.locator("#vertical").input_value() == "tscore"
        for key in ("tscore", "win", "quality"):
            p.click(f'#metrics [data-metric="{key}"]')
            assert p.locator("#vertical").input_value() == key
            assert p.locator("#cost-model").input_value() == "luna6"
            scores = (
                d["scores"]["overall"]["combined"] if key == "quality" else d["metrics"][key]["scores"]
            )
            order = sorted(d["models"], key=scores.get, reverse=True)
            assert p.locator("#chart .name").evaluate_all("a=>a.map(b=>b.dataset.model)") == order
            assert p.locator("#chart .measure").count() == 3 * v["models"]
            assert p.locator("#chart .track b").count() == v["models"]
            assert "undefined" not in p.locator("#rank").inner_text()
            p.click(f'#chart [data-order="{key}"]')
            assert p.locator("#chart .name").first.get_attribute("data-model") == order[-1]
            p.click(f'#chart [data-order="{key}"]')
        p.click('#chart [data-order="win"]')
        assert p.locator("#vertical").input_value() == "win"
        p.click('#metrics [data-metric="quality"]')
    for k in [*d["judges"], "outside", "combined", "custom"] + (["median", "custom"] if preview else []):
        p.select_option("#judge", k)
        assert p.locator("#area-judge").input_value() == k
    p.locator("#w-astra").fill("0")
    if preview:
        p.locator("#w-fable").fill("0")
    target = "neon" if preview else "fable"
    assert (
        p.locator("#chart .name").first.inner_text().strip()
        == d["names"][max(d["scores"]["overall"][target], key=d["scores"]["overall"][target].get)]
    )
    p.click("#equal")
    p.select_option("#judge", "combined")
    other = next(m for m in d["models"] if m != "luna6")
    p.select_option("#cost-model", other)
    for k in ["success", "style", *d["categories"], "quality"] + ([] if preview else ["win", "tscore"]):
        p.select_option("#vertical", k)
        assert p.locator("#cost-model").input_value() == other
        assert p.locator("#scatter polyline").evaluate(
            '(e)=>getComputedStyle(e).strokeDasharray!=="none"'
        )
        if k == "style":
            score = {m: 100 - x["shared_rate"] for m, x in d["style"]["models"].items()}
        elif k == "success":
            score = {m: x["success"] for m, x in d["reliability"].items()}
        elif k in ("tscore", "win"):
            score = d["metrics"][k]["scores"]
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
    assert "기준 충족 답안" in p.locator("#cost-table th").nth(6).inner_text()
    p.locator("#cost-table th button").nth(4).click()
    vals = [float(x[1:]) for x in p.locator("#cost-table td:nth-child(5)").all_text_contents()]
    assert vals == sorted(vals)
    p.select_option("#case", "dialogue_4")
    p.wait_for_function('document.querySelectorAll("#answer1 .transcript").length === 3')
    assert p.locator("#answer1 details").count() in ([4] if preview else [3, 4])
    assert p.locator("#question-table tbody tr").count() == v["cases"]
    assert p.locator("#judges-table tbody tr").count() == len(d["judges"])
    assert p.locator("#pairs-table tbody tr td:nth-child(6)").count() == len(d["agreement"])
    if not preview and not draft:
        assert p.locator("#neon-groups article").count() == 3
        assert p.locator("#judge option[value=astra]").inner_text() == "GPT-6.3 Astra"
        note = p.locator("#agreement-note").inner_text()
        pair = d["agreement"]["astra-fable"]
        assert f"{pair['mae']:.2f}점" in note and f"{pair['pass90']:.2f}%" in note
        assert "GPT-6.3 Astra와 Claude Fable 5.1" in p.locator("#audit").inner_text()
        assert p.locator("#judge option[value=neon]").count() == 0
        p.select_option("#case", "en_1")
        p.wait_for_function('document.querySelectorAll("#answer1 .transcript").length === 1')
        assert "Neon 검증" not in p.locator("#answer1").inner_text()
        p.select_option("#first", "astra63")
        assert "Neon 검증" in p.locator("#answer1").inner_text()
        p.click("#changes summary")
        for key in ["prior", "control", "split"]:
            p.select_option("#change-scope", key)
            assert (
                p.locator("#change-list button[data-case]").count()
                == d["validation"]["groups"][key]["pass_flip"]
            )
        chosen = p.locator("#change-list button[data-case]").first
        model = chosen.get_attribute("data-model")
        chosen.click()
        p.wait_for_selector("#answer1 details[open]")
        assert p.locator("#first").input_value() == model
        assert p.locator("#answer1 details[open]").count() == 3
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
            assert ("최초 공동" if preview else "한 명만 지적") in p.locator("body").inner_text()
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
            assert (
                p.locator(".judge-rationale").count()
                == p.locator(".result-unit").count() * len(d["judges"])
                > 0
            )
        p.set_viewport_size({"width": 390, "height": 844})
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), path
        assert p.locator("table:has(tbody tr:nth-child(2)) thead th:not(:has(.order))").count() == 0, (
            path
        )
    if not preview:
        p.goto(base + "score-guide.html")
        assert "GPT-6.3 Astra" in p.locator(".score-guide").inner_text()
        assert "왜 5대 5" in p.locator(".score-guide").inner_text()
        assert p.locator(".weight-bar span").all_text_contents() == ["Astra 50%", "Fable 50%"]
        widths = p.locator(".weight-bar span").evaluate_all("(els) => els.map(el => el.offsetWidth)")
        assert abs(widths[0] - widths[1]) <= 1
        assert p.locator("#worked-model").input_value() == "luna6"
        assert p.locator("#worked-model option").count() == v["models"]
        for m, x in d["metrics"]["tscore"]["scores"].items():
            p.select_option("#worked-model", m)
            assert p.locator("#worked-example > div:visible").count() == 1
            steps = p.locator("#worked-example > div:visible dd").all_text_contents()
            scores = d["scores"]["overall"]
            assert steps[0].endswith(f"{scores['combined'][m]:.2f}")
            for i, judge in enumerate(("astra", "fable"), 1):
                assert steps[i].startswith(f"({scores[judge][m]:.4f} ")
            assert "÷ 2" in steps[3]
            assert steps[-1].endswith(f"{x:.2f}")
        p.select_option("#worked-model", "luna6")
        for w in (320, 390, 1024):
            p.set_viewport_size({"width": w, "height": 844})
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if "--capture" in sys.argv and w == 390:
                p.screenshot(path="runs/v2/snapshots/guide.png", full_page=True)
    assert not errors, errors
    print("Passed", v)
    b.close()
