"use strict";
const get = (id) => document.getElementById(id);
const cache = "kr-202612-v2-192";
let current = 0,
  records = {},
  items = [];
const scores = ["한국어", "충실성", "구성", "문체", "지시 준수"].map(
  (label) => {
    const row = document.createElement("label"),
      field = document.createElement("select");
    row.className = "score";
    row.textContent = label;
    field.add(new Option("선택", ""));
    for (let n = 5; n >= 0; n--) field.add(new Option(n + "점", n));
    row.append(field);
    get("scores").append(row);
    return field;
  },
);
function valid(r) {
  return (
    Array.isArray(r?.scores) &&
    r.scores.length === 5 &&
    r.scores.every(
      (v) => v === null || (Number.isInteger(v) && v >= 0 && v <= 5),
    ) &&
    ["", "yes", "no", "minor"].includes(r.use) &&
    ["", "yes", "no"].includes(r.critical) &&
    typeof r.note === "string"
  );
}
function done(r) {
  return valid(r) && r.scores.every((n) => n !== null) && r.use && r.critical;
}
function update() {
  const n = Object.values(records).filter(done).length;
  get("meter").value = n;
  get("status").textContent = n + " / " + items.length + " 완료";
  try {
    localStorage.setItem(cache, JSON.stringify(records));
  } catch {
    get("notice").textContent =
      "브라우저 저장이 제한됩니다. JSON으로 보관하세요.";
  }
}
function edit() {
  if (!items.length) return;
  records[items[current].id] = {
    scores: scores.map((e) => (e.value === "" ? null : +e.value)),
    use: get("use").value,
    critical: get("critical").value,
    note: get("note").value,
  };
  update();
}
function show(i) {
  current = i;
  const r = items[i],
    v = records[r.id];
  get("pick").selectedIndex = i;
  get("prev").disabled = !i;
  get("next").disabled = i === items.length - 1;
  get("name").textContent = r.id + "　" + r.title;
  get("texts").replaceChildren();
  get("criteria").replaceChildren();
  r.turns.forEach((t, k) => {
    for (const [title, css, content] of [
      ["요청", "prompt", t.prompt],
      ["답안", "answer", t.text],
    ]) {
      const h = document.createElement("h3"),
        text = document.createElement("div");
      h.textContent = (r.turns.length > 1 ? k + 1 + "턴 " : "") + title;
      text.className = css;
      text.textContent = content;
      get("texts").append(h, text);
    }
  });
  r.criteria.forEach((c) => {
    const li = document.createElement("li");
    li.textContent = c;
    get("criteria").append(li);
  });
  scores.forEach((e, k) => (e.value = v?.scores[k] ?? ""));
  for (const id of ["critical", "use", "note"]) get(id).value = v?.[id] ?? "";
  update();
}
function parse(o) {
  if (
    !o ||
    typeof o !== "object" ||
    Array.isArray(o) ||
    !Object.entries(o).every(
      ([k, v]) => items.some((s) => s.id === k) && valid(v),
    )
  )
    throw Error();
  return o;
}
async function init() {
  const res = await fetch("panel.json?v=202612-v2");
  items = await res.json();
  if (items.length !== 192) throw Error();
  items.forEach((item, i) => get("pick").add(new Option(item.id, i)));
  try {
    records = parse(JSON.parse(localStorage.getItem(cache) || "{}"));
  } catch {
    get("notice").textContent = "기존 기록을 읽지 못했습니다.";
  }
  get("prev").onclick = () => show(current - 1);
  get("next").onclick = () => show(current + 1);
  get("pick").onchange = (e) => show(+e.target.value);
  get("skip").onclick = () => {
    const i = items.findIndex((s) => !done(records[s.id]));
    if (i >= 0) show(i);
  };
  for (const e of [...scores, get("use"), get("critical"), get("note")])
    e.oninput = edit;
  get("export").onclick = () => {
    const a = document.createElement("a");
    a.download = "kr-review.json";
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(records)], { type: "application/json" }),
    );
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  };
  get("import").onclick = () => get("file").click();
  get("file").onchange = async (e) => {
    try {
      const added = parse(JSON.parse(await e.target.files[0].text()));
      records = { ...records, ...added };
      show(current);
      get("notice").textContent = "불러왔습니다.";
    } catch {
      get("notice").textContent = "파일 형식을 확인해 주세요.";
    }
    e.target.value = "";
  };
  show(0);
}
init().catch(
  () => (get("notice").textContent = "검토 자료를 불러오지 못했습니다."),
);
