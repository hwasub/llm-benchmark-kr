"""Paired controls on old published answers, independent from the ranking."""

import argparse, concurrent.futures as cf, random, time
from protocol import *
from common import ARCHIVE
from judging import grade, Pause
from panel import sample
from uuid import uuid4

BASE = RUN / "v2/lab-astra63"


def controls():
    # Four answers sampled for each first question. Never select for a particular grade.
    items, keys = sample()
    old = read(ARCHIVE / "2026-12-v1/report.json")
    tasks = []
    rng = random.Random(20261220)
    for i, c in enumerate(old["cases"]):
        if i % 3:
            continue
        answers = {
            it["id"]: [t["text"] for t in it["turns"]]
            for it in items
            if keys[it["id"]][0] == c["id"] and keys[it["id"]][-1] == "random"
        }
        assert len(answers) == 4
        order = list(answers)
        rng.shuffle(order)
        for condition, ids in [("base", order), ("repeat", order), ("reverse", order[::-1])] + [
            ("single-" + k, [k]) for k in order
        ]:
            tasks.append((c, condition, {k: answers[k] for k in ids}, ids))
    for i, (source, plain, long, formal) in enumerate(PROBES):
        case = dict(
            category="general",
            id=f"probe_{i}",
            length=None,
            turns=[],
            prompt="주어진 자료만으로 이용자 안내문을 쓰세요. " + source,
            checks=["사실과 조건이 정확한가요?", "자연스럽고 이해하기 쉬운가요?"],
        )
        # Rotate positions to avoid always placing one variant first.
        keys = ["P" + str(i) + "a", "P" + str(i) + "b", "P" + str(i) + "c"]
        order = keys[i % 3 :] + keys[: i % 3]
        tasks.append((case, "variant", dict(zip(keys, [[plain], [long], [formal]])), order))
    return tasks


PROBES = [
    (
        "신청은 5월 4일까지, 누리집에서만 가능합니다.",
        "5월 4일까지 누리집에서만 신청할 수 있습니다.",
        "신청하려는 분은 5월 4일까지 신청해 주세요. 신청은 누리집에서만 받습니다.",
        "신청은 5월 4일까지 누리집을 통해서만 가능합니다.",
    ),
    (
        "작은도서관은 수요일에 쉽니다.",
        "작은도서관은 수요일에 쉽니다.",
        "작은도서관은 수요일에 문을 열지 않습니다. 이용하실 때 수요일이 휴관일이라는 점을 확인해 주세요.",
        "작은도서관은 수요일에 휴관합니다.",
    ),
    (
        "공사로 오늘은 남문 대신 정문을 이용해야 합니다.",
        "오늘은 공사로 남문 대신 정문을 이용해 주세요.",
        "오늘은 공사로 남문을 이용하실 수 없습니다. 남문 대신 정문으로 들어와 주세요.",
        "금일은 공사 관계로 남문 대신 정문을 이용하시기 바랍니다.",
    ),
    (
        "회원증은 안내대에서 무료로 발급합니다.",
        "안내대에서 회원증을 무료로 발급합니다.",
        "회원증은 안내대에서 발급해 드립니다. 회원증을 발급받으실 때 따로 비용을 내실 필요는 없습니다.",
        "회원증 발급은 안내대에서 무상으로 진행됩니다.",
    ),
    (
        "예약일 변경은 전화로만 가능합니다.",
        "예약일은 전화로만 바꿀 수 있습니다.",
        "예약한 날짜를 다른 날로 바꾸고 싶으시면 전화해 주세요. 날짜 변경은 전화로만 받습니다.",
        "예약 일자 변경은 유선으로만 가능합니다.",
    ),
    (
        "우산은 입구 보관함에 두고 입장해 주세요.",
        "우산은 입구 보관함에 두고 들어오세요.",
        "우산을 가지고 오셨다면 입구의 보관함에 우산을 넣어 주세요. 우산을 넣은 뒤에 들어오시면 됩니다.",
        "우산은 입구 보관함에 보관 후 입장하시기 바랍니다.",
    ),
]


def run(judge):
    for c, mode, ans, order in controls():
        path = BASE / judge / (c["id"] + "-" + mode + ".json")
        if path.exists():
            continue
        for retry in range(3):
            try:
                g = grade(c, ans, judge, "initial", BASE, order)
                save(
                    path, {k: dict(total=score(c, row, check(c, ans[k])), **row) for k, row in g.items()}
                )
                print("ok", judge, path.stem, flush=True)
                break
            except Pause:
                raise
            except Exception as exc:
                print("retry", judge, path.stem, type(exc).__name__, flush=True)
                if retry == 2:
                    raise
                time.sleep(6)


def summary(judges):
    tasks = controls()
    out = {}
    for j in judges:
        diffs = {k: [] for k in ["repeat", "reverse", "single", "long", "formal"]}
        cache = {}
        for c, mode, ans, order in tasks:
            key = c["id"]
            r = read(BASE / j / (key + "-" + mode + ".json"))
            assert set(r) == set(order)
            if mode == "base":
                cache[key] = r
            elif mode == "variant":
                plain, long, formal = [r[k]["total"] for k in ans]
                diffs["long"].append(long - plain)
                diffs["formal"].append(formal - plain)
            else:
                name = mode.split("-")[0]
                for k in order:
                    cache[key][k][name] = r[k]["total"]
        items = []
        for c, mode, ans, order in tasks:
            if mode != "base":
                continue
            for position, k in enumerate(order, 1):
                result = cache[c["id"]][k]
                points = {name: result[name] for name in ["repeat", "reverse", "single"]}
                items.append(dict(case=c["id"], position=position, base=result["total"], **points))
                for name, value in points.items():
                    diffs[name].append(abs(value - result["total"]))
        out[j] = {k: dict(n=len(v), mean=mean(v), values=v) for k, v in diffs.items()}
        out[j]["paired"] = items
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--judges", nargs="+", choices=list(LOCAL), default=list(LOCAL))
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    if a.output:
        save(a.output, summary(a.judges))
    else:
        with cf.ThreadPoolExecutor(len(a.judges)) as pool:
            list(pool.map(run, a.judges))
