"use strict";
const byId = (id) => document.getElementById(id);
const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const fixed = (value) => (value == null ? "—" : value.toFixed(1));
const labels = {
  overall: "종합",
  work: "일상·업무",
  translation: "번역·현지화",
  creative: "창작·출판",
  learning: "학습·연구",
  public: "보도·공공",
};
const judges = {
  neon: "Gemini Neon",
  astra: "GPT-6.3 Astra",
  fable: "Claude Fable 5.1",
};
const logos = {
  Claude: "claude-color.svg",
  Gemini: "gemini-color.svg",
  GPT: "openai.svg",
  Solar: "upstage-color.svg",
  Gemma: "gemma-color.svg",
  Mistral: "mistral-color.svg",
  KT: "kt.svg",
  Motif: "motif.svg",
  MiniMax: "minimax-color.svg",
  ds1214: "deepseek-color.svg",
  glm54: "zai.svg",
  kimi31: "kimi-color.svg",
  inkling2: "thinking-machines.png",
};
function icon(m) {
  const file = logos[m] || logos[data.names[m].split(/[ -]/)[0]];
  return `<span aria-hidden="true" class="symbol"><img src="icons/${file}" alt="" width="26" height="26"></span>`;
}
function table(head, rows, exact = []) {
  const cells = (row, tag, values = []) =>
    row
      .map(
        (x, i) =>
          `<${tag}${values[i] == null ? "" : ' data-sort="' + values[i] + '"'}>${esc(x)}</${tag}>`,
      )
      .join("");
  return (
    "<table><thead><tr>" +
    cells(head, "th") +
    "</tr></thead><tbody>" +
    rows
      .map((row, i) => "<tr>" + cells(row, "td", exact[i]) + "</tr>")
      .join("") +
    "</tbody></table>"
  );
}
const revision = new URL(document.currentScript.src).search;
const load = async (url) => {
  const r = await fetch(url + revision, { cache: "no-cache" });
  if (!r.ok) throw Error("HTTP " + r.status);
  return r.json();
};
let data,
  samples,
  profile = "overall",
  judge = "combined";
const ordered = (score) => [...data.models].sort((a, b) => score[b] - score[a]);
const metricNames = { tscore: "T점수", win: "상대 승률", quality: "원점수" };
const descriptions = {
  tscore:
    "Astra와 Fable의 점수를 각각 표준화해 50%씩 반영했습니다. 기준 집단 25개 모델의 평균은 50, 표준편차는 10입니다.",
  win: "같은 문항에서 기준 집단의 다른 모델보다 높은 점수를 받은 비율입니다. Opus 5.6은 25개 모델과, 기존 모델은 24개 모델과 비교했습니다. 동점은 0.5승으로 계산하고 두 채점자의 승률을 평균했습니다.",
  quality:
    "100점 만점으로 두 채점자의 점수를 평균했습니다. 아래에서 용도와 채점자를 바꿔 볼 수 있습니다.",
};
let metricKey = "quality",
  rankOrder = { key: "rank", flip: false };
function selectMetric(key) {
  metricKey = key;
  rankOrder = { key, flip: false };
  profile = "overall";
  judge = byId("judge").value = byId("area-judge").value = "combined";
  byId("mix").hidden = true;
  byId("raw-tools").hidden = key !== "quality";
  byId("metric-description").textContent = descriptions[key];
  const link = byId("metric-link");
  link.href =
    key === "tscore" ? "score-guide.html" : "methodology.html#report-section-1";
  link.textContent = key === "tscore" ? "T점수와 채점 비중 ↗" : "계산 방법 ↗";
  byId("metrics")
    .querySelectorAll("button")
    .forEach((btn) =>
      btn.setAttribute("aria-pressed", String(btn.dataset.metric === key)),
    );
  byId("vertical").value = key;
  matrix();
  ranking();
  costMap();
}
function head(key, title) {
  const direction =
    key === "score" || metricNames[key] ? !rankOrder.flip : rankOrder.flip;
  const attr =
    rankOrder.key === key ? (direction ? "descending" : "ascending") : "none";
  return `<button class="order" data-order="${key}" data-direction="${attr}" aria-label="${title} 정렬 · ${attr === "none" ? "기본" : direction ? "내림차순" : "오름차순"}">${title}</button>`;
}
function ranking() {
  const source = data.metrics?.[metricKey] || data;
  const scores = source === data ? data.scores[profile][judge] : source.scores;
  const order = ordered(scores);
  const showCI = profile === "overall" && judge === "combined";
  const global = data.metrics && showCI;
  const pctMode = metricKey === "win";
  const unit = pctMode ? "%" : "점",
    diffUnit = pctMode ? "%p" : "점";
  const lower = Math.min(
    ...order.map((m) => (showCI ? source.ci[m][0] : scores[m])),
  );
  const upper = Math.max(
    ...order.map((m) => (showCI ? source.ci[m][1] : scores[m])),
  );
  const normalized = metricKey !== "quality";
  const min = normalized
    ? Math.floor(lower / 10) * 10
    : Math.min(90, Math.floor(lower / 5) * 5);
  const max = normalized ? Math.ceil(upper / 10) * 10 : 100;
  const pos = (x) => (100 * (x - min)) / (max - min);
  const step = normalized
    ? 10
    : min >= 90
      ? 2.5
      : min >= 70
        ? 5
        : min >= 40
          ? 10
          : 20;
  const ticks = Array.from(
    { length: Math.ceil((max - min) / step) + 1 },
    (_, i) => Math.max(min, max - step * i),
  ).reverse();
  const groups = data.profiles[profile].categories;
  const cases = data.cases.filter((c) => groups.includes(c.category));
  const missing = data.failures.filter((f) =>
    cases.some((c) => c.id === f.case_id),
  );
  const columns = Object.keys(metricNames);
  const headers = global
    ? columns.map((k) => head(k, metricNames[k])).join("")
    : head("score", "점수") + "<span>완료</span>";
  let html = `<div class="line caption">${head("rank", "순위")}${head("name", "모델")}<div class="axis track">${ticks.map((t) => "<span>" + t + "</span>").join("")}</div>${headers}</div>`;
  const display = [...order];
  if (rankOrder.key === "name")
    display.sort((a, b) => data.names[a].localeCompare(data.names[b], "ko"));
  if (rankOrder.flip) display.reverse();
  for (const m of display) {
    const [lo, hi] = source.ci[m];
    const range = showCI
      ? `<b style="left:${pos(lo)}%;width:${pos(hi) - pos(lo)}%"></b>`
      : "";
    const ciText = showCI
      ? `95% 구간 ${lo.toFixed(2)}–${hi.toFixed(2)}${unit}`
      : "";
    const units = cases.length * 2;
    const cells = global
      ? columns
          .map((k) => {
            const x =
              k === "quality"
                ? data.scores.overall.combined[m]
                : data.metrics[k].scores[m];
            const tag = k === metricKey ? "strong" : "span";
            return `<${tag} class="measure" data-value="${k}" aria-label="${metricNames[k]} ${x.toFixed(2)}${k === "win" ? "%" : ""}">${x.toFixed(2)}${k === "win" ? "%" : ""}</${tag}>`;
          })
          .join("")
      : `<strong>${fixed(scores[m])}</strong><span class="count">${units - missing.filter((f) => f.model === m).length} / ${units}</span>`;
    html += `<div class="line ${m === order[0] ? "toprow" : ""}">
    <span class="ranknum">${order.findIndex((k) => scores[k] === scores[m]) + 1}</span>
    <button class="name" data-model="${m}" title="답안 비교로 이동">${icon(m)}${esc(data.names[m])}</button>
    <div class="track" title="${ciText}" role="img" aria-label="${metricNames[metricKey]} ${scores[m].toFixed(2)}${unit} ${ciText}">
      ${ticks.map((t) => `<i class="${normalized && t === 50 ? "baseline" : ""}" style="left:${pos(t)}%"></i>`).join("")}${range}<em style="left:${pos(scores[m])}%"></em>
    </div>${cells}</div>`;
  }
  byId("chart").classList.toggle("comparison", Boolean(global));
  byId("chart").innerHTML = html;
  byId("profile-note").textContent =
    `${data.profiles[profile].description} · ${metricNames[metricKey]} ${min}~${max}${unit}${showCI ? " · 가로선은 95% 신뢰구간입니다." : ""}`;
  const [first, second] = order,
    key = first + "-" + second,
    limits = source.pairwise_ci[key];
  byId("conclusion").textContent =
    showCI && limits
      ? `1위와 2위의 차이는 ${(scores[first] - scores[second]).toFixed(2)}${diffUnit}입니다. 차이의 95% 구간은 ${limits.map((x) => x.toFixed(2)).join(" ~ ")}${diffUnit}입니다.${source.adjusted_p[key] >= 0.05 ? " 여러 모델을 함께 비교하면 두 모델의 우열을 구분하기 어렵습니다." : ""}`
      : "순위는 반올림 전 점수로 계산했습니다.";
  byId("profiles")
    .querySelectorAll("button")
    .forEach((el) =>
      el.setAttribute("aria-pressed", String(profile === el.dataset.profile)),
    );
}
function matrix() {
  const scores = data.category_scores[judge];
  const order = ordered(data.scores.overall[judge]);
  const headings = [
    "작문",
    "영한 번역",
    "일한 번역",
    "문학",
    "학술",
    "기사",
    "요약",
    "퇴고",
    "소통",
    "교육",
    "대화",
    "현지화",
  ];
  const values = Object.values(scores).flatMap((row) => Object.values(row));
  const min = Math.min(...values),
    span = Math.max(...values) - min || 1;
  const rows = order.map((m) => {
    const cells = Object.entries(data.categories).map(([c, name]) => {
      const x = scores[c][m],
        alpha = (x - min) / span;
      const label = `${data.names[m]}, ${name}, ${fixed(x)}점 답안 비교`;
      return `<td data-sort="${x}"><button aria-label="${esc(label)}" title="${esc(label)}" data-category="${c}" data-model="${m}" style="color:${alpha > 0.56 ? "white" : "#061930"};background:hsl(212 65% ${97 - 68 * alpha}%)">${fixed(x)}</button></td>`;
    });
    return (
      '<tr><th scope="row">' +
      esc(data.names[m]) +
      "</th>" +
      cells.join("") +
      "</tr>"
    );
  });
  byId("matrix").innerHTML =
    "<thead><tr><th>모델</th>" +
    headings.map((h) => '<th scope="col">' + h + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows.join("") +
    "</tbody>";
}
const thousands = (n) => n.toLocaleString("ko-KR");
const money = (n, places = 4) => "$" + n.toFixed(places);
// The frontier is computed on raw scores and costs, before display rounding.
function frontier(points) {
  return points
    .filter(
      (p) =>
        !points.some(
          (q) =>
            q.usd <= p.usd &&
            q.score >= p.score &&
            (q.usd < p.usd || q.score > p.score),
        ),
    )
    .sort((a, b) => a.usd - b.usd);
}
// Keep point positions exact. Only the captions move when the plot narrows.
function arrangeCaptions(plot) {
  const area = plot.getBoundingClientRect();
  const points = Array.from(plot.querySelectorAll(".dot"), (button) => {
    const box = button.getBoundingClientRect();
    const label = button.querySelector("span");
    return {
      button,
      label,
      width: label.offsetWidth,
      height: label.offsetHeight,
      x: box.left + box.width / 2 - area.left,
      y: box.top + box.height / 2 - area.top,
      optimal: button.classList.contains("optimal"),
    };
  });
  if (matchMedia("(max-width: 820px)").matches) {
    for (const p of points) {
      p.label.style.cssText = "";
      p.button.style.removeProperty("--arm");
    }
    return;
  }
  const occupied = points.map((p) => ({
    x: p.x,
    y: p.y,
    width: 20,
    height: 20,
  }));
  // Reserve the dashed curve so that captions do not hide a segment.
  const edge = points.filter((p) => p.optimal).sort((a, b) => a.x - b.x);
  for (let i = 1; i < edge.length; i++) {
    const a = edge[i - 1],
      b = edge[i];
    const steps = Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 5);
    for (let j = 1; j < steps; j++)
      occupied.push({
        x: a.x + ((b.x - a.x) * j) / steps,
        y: a.y + ((b.y - a.y) * j) / steps,
        width: 4,
        height: 4,
      });
  }
  const overlaps = (a, b) =>
    Math.abs(a.x - b.x) * 2 < a.width + b.width + 3 &&
    Math.abs(a.y - b.y) * 2 < a.height + b.height + 2;
  // Place the frontier first, then work outwards from the highest scores.
  points.sort((a, b) => Number(b.optimal) - Number(a.optimal) || a.y - b.y);
  for (const p of points) {
    const half = p.width / 2;
    let best;
    for (let gap = 0; gap <= 140 && !best; gap += 10) {
      const h = 22 + gap,
        w = half + 12 + gap;
      for (const [dx, dy] of [
        [0, -h],
        [0, h],
        [-w, 0],
        [w, 0],
        [-w, h - 5],
        [w, h - 5],
        [-w, 5 - h],
        [w, 5 - h],
        [-half, -h],
        [half, -h],
        [-half, h],
        [half, h],
      ]) {
        const x = Math.min(area.width - half + 8, Math.max(half - 8, p.x + dx)),
          y = p.y + dy;
        const candidate = { x, y, width: p.width, height: p.height };
        if (
          y < -18 ||
          y > area.height - 6 ||
          occupied.some((o) => overlaps(candidate, o))
        )
          continue;
        // A line through a neighbouring dot would attach the caption to the wrong model.
        const vx = x - p.x,
          vy = y - p.y;
        const length = Math.hypot(vx, vy);
        if (
          points.some((q) => {
            if (q === p) return false;
            const ax = q.x - p.x,
              ay = q.y - p.y;
            const along = (ax * vx + ay * vy) / length;
            return (
              along > 0 &&
              along < length &&
              Math.abs(ax * vy - ay * vx) < 9 * length
            );
          })
        )
          continue;
        best = candidate;
        break;
      }
    }
    // In dense clusters a clear leader may not exist. Prefer the nearest free caption.
    if (!best) {
      for (let radius = 22; radius < area.width && !best; radius += 6) {
        for (let turn = 0; turn < 40; turn++) {
          const angle = (Math.PI * turn) / 20;
          const x = p.x + Math.cos(angle) * radius;
          const y = p.y + Math.sin(angle) * radius;
          if (
            x < half ||
            x > area.width - half ||
            y < -18 ||
            y > area.height - 6
          )
            continue;
          const candidate = { x, y, width: p.width, height: p.height };
          if (!occupied.some((o) => overlaps(candidate, o))) {
            best = candidate;
            break;
          }
        }
      }
    }
    if (!best) continue;
    occupied.push(best);
    const dx = best.x - p.x,
      dy = best.y - p.y;
    p.label.style.left = "calc(50% + " + dx + "px)";
    p.label.style.top = "calc(50% + " + dy + "px)";
    const distance = Math.hypot(dx, dy);
    const inset = Math.min(
      (half * distance) / Math.abs(dx),
      ((p.height / 2) * distance) / Math.abs(dy),
    );
    p.button.style.setProperty(
      "--arm",
      distance - inset > 15 ? distance - 8 + "px" : "0px",
    );
    p.button.style.setProperty("--angle", Math.atan2(dy, dx) + "rad");
  }
}

let chartObserver;
function costMap() {
  const key = byId("vertical").value;
  const fmt =
    key === "win"
      ? (v) => v.toFixed(2) + "%"
      : key === "style"
        ? (v) => (100 - v).toFixed(1) + "%"
        : key === "success"
          ? (v) => v.toFixed(1) + "%"
          : (v) => v.toFixed(2) + "점";
  const metric =
    metricNames[key] ||
    (key === "style"
      ? "공통 지적률"
      : key === "success"
        ? "기준 충족률"
        : data.categories[key]);
  const value = (m) =>
    data.metrics?.[key]
      ? data.metrics[key].scores[m]
      : key === "style"
        ? 100 - data.style.models[m].shared_rate
        : key === "success"
          ? data.reliability[m].success
          : key === "quality"
            ? data.scores.overall.combined[m]
            : data.category_scores.combined[key][m];
  const el = byId("scatter");
  el.setAttribute("aria-label", "총 생성 비용과 " + metric + "의 관계");
  const labels = {
    fable52: "Fable",
    astra63: "Astra",
    sol62: "Sol",
    terra61: "Terra",
    luna6: "Luna",
    opus55: "Opus 5.5",
    opus56: "Opus 5.6",
    sonnet55: "Sonnet",
    haiku55: "Haiku",
    kimi31: "Kimi",
    glm54: "GLM",
    inkling2: "Inkling",
    minimax31: "MiniMax Flash",
    ds1214: "DeepSeek",
    carbon: "Carbon",
    neon: "Neon",
    hydrogen: "Hydrogen",
    helium: "Helium",
    solar4: "Solar Pro",
    solarmini45: "Solar Mini",
    motif3: "Motif",
    midm3: "Mi:dm",
    gemma4: "Gemma",
    nano5: "Mistral Nano",
    flash5: "Mistral Flash",
    minimax4: "MiniMax M4",
  };
  const points = data.models.map((m) => ({
    m,
    usd: data.cost.models[m].usd,
    score: value(m),
  }));
  const edge = frontier(points);
  const floor = Math.min(
    80,
    Math.floor(Math.min(...points.map((p) => p.score)) / 5) * 5,
  );
  const exponents = points.map((p) => Math.log10(p.usd));
  const start = Math.floor(Math.min(...exponents));
  const steps = Math.max(1, Math.ceil(Math.max(...exponents)) - start);
  const x = (p) => ((Math.log10(p.usd) - start) * 100) / steps;
  const ceiling = data.metrics?.[key]
    ? Math.ceil((Math.max(...points.map((p) => p.score)) + 2) / 5) * 5
    : 100;
  const y = (p) => ((ceiling - p.score) * 100) / (ceiling - floor);
  const step = data.metrics?.[key]
    ? ceiling - floor <= 50
      ? 5
      : 10
    : floor >= 75
      ? 5
      : floor >= 50
        ? 10
        : 20;
  const ticks = Array.from(
    { length: Math.floor((ceiling - floor) / step) + 1 },
    (_, i) => ceiling - i * step,
  );
  const grid =
    ticks
      .map(
        (score) =>
          `<div class="horizontal" style="top:${y({ score })}%"><span>${fmt(score).replace(/\.0+(?=점|%)/, "")}</span></div>`,
      )
      .join("") +
    Array.from({ length: steps + 1 }, (_, i) => 10 ** (start + i))
      .map(
        (n, i) =>
          `<div class="vertical" style="left:${(100 * i) / steps}%"><span>$${n}</span></div>`,
      )
      .join("");
  const path = edge.map((p) => x(p) + "," + y(p)).join(" ");
  el.innerHTML =
    grid +
    `<svg class="frontier" aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none"><polyline vector-effect="non-scaling-stroke" points="${path}"/></svg>` +
    points
      .map((p) => {
        const name = labels[p.m];
        const optimal = edge.includes(p);
        return `<button class="dot ${optimal ? "optimal" : ""}" data-cost="${p.m}" aria-label="${esc(data.names[p.m])}" title="${esc(data.names[p.m])} · ${money(p.usd)} · ${metric} ${fmt(p.score)}" style="bottom:${100 - y(p)}%;left:${x(p)}%"><span>${name}</span></button>`;
      })
      .join("");
  const picker = byId("cost-model");
  const previous = picker.value;
  picker.innerHTML = byId("first").innerHTML;
  picker.onchange = () => select(picker.value);
  function select(m) {
    picker.value = m;
    const r = data.cost.models[m];
    el.querySelectorAll("button[data-cost]").forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.cost === m)),
    );
    byId("selected-cost").textContent =
      `${metric} ${fmt(value(m))} · 총 ${money(r.usd)} · 1건당 ${money(r.per_answer, 6)}`;
  }
  el.onclick = el.onfocusin = (e) => {
    const m = e.target.closest("button")?.dataset.cost;
    if (m) select(m);
  };
  select(previous || (data.models.includes("luna6") ? "luna6" : edge[0].m));
  const layout = () => arrangeCaptions(el);
  chartObserver?.disconnect();
  chartObserver = new ResizeObserver(layout);
  chartObserver.observe(el);
  document.fonts.ready.then(layout);
}
function costs() {
  const { total, models, pricing } = data.cost;
  byId("totals").innerHTML = [
    ["입력 토큰", thousands(total.input)],
    ["출력 토큰", thousands(total.output)],
    ["총 생성 비용", money(total.usd, 2)],
  ]
    .map(([label, value]) => `<div>${label}<strong>${value}</strong></div>`)
    .join("");
  const cutoff = Number(byId("threshold").value);
  const rows = ordered(data.scores.overall.combined).map((m) => {
    const r = models[m],
      n =
        cutoff === -1 ? r.success : r.scores.filter((x) => x >= cutoff).length;
    return { m, r, n, eff: n / r.usd };
  });
  const label =
    cutoff === -1 ? "기준 충족 답안" : cutoff ? cutoff + "점 이상" : "완료";
  byId("cost-table").innerHTML = table(
    [
      "모델",
      "원점수",
      "전체 입력",
      "출력",
      "생성 비용",
      "완료 건당",
      label,
      "1달러당",
    ],
    rows.map(({ m, r, n, eff }) => [
      data.names[m],
      fixed(data.scores.overall.combined[m]),
      thousands(r.input),
      thousands(r.output),
      money(r.usd),
      money(r.per_answer, 6),
      n + " / " + r.completed,
      fixed(eff) + "건",
    ]),
    rows.map(({ m, r, n, eff }) => [
      null,
      data.scores.overall.combined[m],
      r.input,
      r.output,
      r.usd,
      r.per_answer,
      n,
      eff,
    ]),
  );
  byId("cost-table")
    .querySelector("th:nth-child(2)")
    .setAttribute("aria-sort", "descending");
  byId("rates").innerHTML =
    '<p>단가는 100만 토큰당 금액입니다.</p><div class="scroll">' +
    table(
      ["모델", "입력 단가", "출력 단가", "입력 비용", "출력 비용"],
      rows.map(({ m }) => [
        data.names[m],
        ...pricing.rates[m].map((x) => "$" + x),
        money(models[m].input_usd),
        money(models[m].output_usd),
      ]),
    ) +
    "</div>";
}

function styleTable() {
  const mode = byId("style-view").value;
  const modelView = mode === "models";
  const names = modelView ? data.names : data.categories;
  const all = data.style.overall;
  byId("style-overview").textContent =
    `완료 답안 ${thousands(all.completed)}개 가운데 두 검토자가 모두 문체를 지적한 답안은 ${all.both}개입니다. 그중 ${all.shared}개에서는 같은 구절에 같은 규칙을 적용했습니다.`;
  const ids = modelView
    ? ordered(data.scores.overall.combined)
    : Object.keys(data.categories);
  const rows = ids.map((id) => {
    const r = data.style[mode][id];
    const top = Object.entries(r.rules)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 2)
      .map(([k, n]) => data.style.rules[k] + " " + n + "건")
      .join(" · ");
    return [
      names[id],
      r.completed,
      r.astra,
      r.fable,
      r.both,
      r.shared,
      fixed(r.shared_rate) + "%",
      r.per_1000.toFixed(2),
      fixed(r.agreement) + "%",
      top || "—",
    ];
  });
  byId("style-table").innerHTML = table(
    [
      modelView ? "모델" : "영역",
      "완료",
      "GPT-6 Astra 지적",
      "Fable 지적",
      "둘 다 지적",
      "공통 지적",
      "공통 비율",
      "1천 자당",
      "지적 여부 일치",
      "주요 공통 지적",
    ],
    rows,
  );
}
function citations(s, onlyShared = false, link = false) {
  const review = s.style;
  if (!review) return "<p>이 답안은 문체 점검을 받지 않았습니다.</p>";
  const sections = [];
  for (const [i, j] of ["astra", "fable"].entries()) {
    review[j].forEach((item, index) => {
      const common = review.matches.some((pair) => pair[i] === index);
      if (onlyShared && !common) return;
      const source = data.cases.find((c) => c.id === s.case_id);
      const button = link
        ? `<button data-model="${s.model}" data-case="${s.case_id}" data-repeat="${s.repeat}">${esc(data.names[s.model])} · ${esc(source.title)} · ${s.repeat}회차 ↘</button>`
        : "";
      sections.push(
        `<div class="citation">${button}<p><b>${common ? "공통 지적 · " : ""}${j === "astra" ? "GPT-6 Astra" : "Fable"} · ${item.turn}턴</b>　${item.rule} ${esc(data.style.rules[item.rule])}</p><blockquote>${esc(item.quote)}</blockquote><p>${esc(item.reason)}</p></div>`,
      );
    });
  }
  return sections.join("");
}
function evidence() {
  const model = byId("style-model").value;
  const common = byId("style-scope").value === "shared";
  const list = (data.judges.neon ? samples : styleEvidence)
    .filter(
      (s) =>
        (!model || s.model === model) &&
        (common
          ? s.style.matches.length
          : s.style.astra.length + s.style.fable.length),
    )
    .map((s) => citations(s, common, true));
  byId("evidence").innerHTML =
    list.slice(0, 100).join("") +
      (list.length > 100
        ? `<p>전체 ${list.length}개 중 100개를 표시합니다. 모델을 선택하거나 <a href="report.html#appendix">전체 부록</a>을 확인하세요.</p>`
        : "") ||
    `<p class="note">${common ? "이 선택에는 공통 지적이 없습니다. 전체 지적에서 검토자별 의견을 확인하세요." : "이 선택에는 검토자가 지적한 구절이 없습니다."}</p>`;
}

function gradeHTML(s) {
  return (
    Object.entries(judges)
      .filter(([j]) => s.grades[j])
      .map(([j, name]) => {
        const g = s.grades[j];
        return `<details><summary>${name}　${fixed(g.total)}점${g.reviewed ? " · 재검토" : ""}</summary>
    <p>한국어 · 충실성 · 구성 · 문체 · 지시 준수<br>${g.scores.join(" / ")}</p>
    <p><b>판단 근거</b>　${esc(g.reason)}</p>
    <p><b>중대 오류</b>　${esc(g.critical || "없음")}</p>
    ${g.reviewed ? "<p>최초 점수　" + s.initial[j].scores.join(" / ") + "</p><p>" + esc(s.initial[j].reason) + "</p>" : ""}</details>`;
      })
      .join("") +
    (s.neon
      ? `<details><summary>Neon 검증 · ${fixed(s.neon.total)}점</summary><p>공식 점수 미반영 · ${groupLabels[s.neon.cohort]}</p><p>${esc(s.neon.reason)}</p><p>중대 오류　${esc(s.neon.critical || "없음")}</p></details>`
      : "") +
    `<details><summary>문체 점검</summary>${citations(s) || "<p>두 검토자 모두 지적 없음</p>"}</details>`
  );
}
const groupLabels = {
  prior: "기본 표본",
  split: "선별 표본",
  control: "무작위 대조군",
};
let styleEvidence = [],
  requested = 0;
const cache = new Map();
async function compare() {
  const c = data.cases.find((x) => x.id === byId("case").value);
  const repeat = Number(byId("repeat").value);
  const [a, b] = ["first", "second"].map((id) => byId(id).value);
  byId("prompt").innerHTML =
    `<p class="small">${esc(c.tier)} 문항</p><p>${esc(c.prompt)}</p><details><summary>평가 조건 보기</summary><ul>${c.checks.map((check) => "<li>" + esc(check) + "</li>").join("")}</ul></details>`;
  const ticket = ++requested;
  if (!data.judges.neon) {
    const cat = c.category;
    if (!cache.has(cat)) {
      for (const key of ["answer1", "answer2"])
        byId(key).textContent = "답안을 불러오는 중입니다.";
      byId("difference").textContent = "";
      cache.set(cat, load("answers/" + cat + ".json"));
    }
    try {
      const block = await cache.get(cat);
      if (ticket !== requested) return;
      samples = block;
    } catch {
      cache.delete(cat);
      if (ticket === requested)
        for (const key of ["answer1", "answer2"])
          byId(key).textContent =
            "답안 로드에 실패했습니다. 전체 부록에서 확인해 주세요.";
      return;
    }
  }
  [a, b].forEach((m, i) => {
    const el = byId("answer" + (i + 1));
    if (!samples) {
      el.textContent = "답안을 불러오는 중입니다.";
      return;
    }
    const s = samples.find(
      (x) => x.model === m && x.case_id === c.id && x.repeat === repeat,
    );
    if (!s) {
      const f = data.failures.find(
        (x) => x.model === m && x.case_id === c.id && x.repeat === repeat,
      );
      el.innerHTML =
        '<p class="note">최종 실패로 채점에서 제외했습니다. ' +
        esc(f.reasons.join(" → ")) +
        "</p>";
      return;
    }
    const u = s.usage;
    el.innerHTML =
      `<p class="small">입력 ${thousands(u.input)} · 출력 ${thousands(u.output)}토큰 · ${money(u.usd, 6)} (재시도 포함)</p><div class="judgment"><b>${fixed(s.combined)}점</b><span>${data.judges.neon ? "세" : "두"} 채점자 평균</span></div><div class="flag">${s.success ? "기준 충족 답안" : "기준 미달"} · ${s.critical ? "중대 오류" : "중대 오류 합의 없음"}</div><p class="small">자동 검사　${esc(s.checks.errors.join(" · ") || "통과")}　/　${s.checks.lengths.join(" · ")}자</p>` +
      s.turns
        .map(
          (t, n) =>
            (n
              ? `<h4>${n + 1}턴 요청</h4><p class="output">${esc(t.prompt)}</p>`
              : "") + `<div class="transcript">${esc(t.text)}</div>`,
        )
        .join("") +
      gradeHTML(s);
  });
  if (data.metrics) {
    const box = byId("difference");
    if (a === b) {
      box.textContent =
        "두 모델의 전체 결과를 비교하려면 서로 다른 모델을 선택하세요.";
      return;
    }
    const rows = Object.entries(metricNames).map(([key, label]) => {
      const info = data.metrics[key] || data;
      const scores = key === "quality" ? data.common_case_scores : info.scores;
      const pair = a + "-" + b,
        reverse = b + "-" + a;
      const limits =
        info.pairwise_ci[pair] ||
        info.pairwise_ci[reverse].map((x) => -x).reverse();
      const p = info.adjusted_p[pair] ?? info.adjusted_p[reverse];
      const pct = key === "win";
      const fmt = (m) => scores[m].toFixed(2) + (pct ? "%" : "");
      return [
        label,
        fmt(a),
        fmt(b),
        (scores[a] - scores[b]).toFixed(2) + (pct ? "%p" : "점"),
        limits.map((x) => x.toFixed(2)).join(" ~ "),
        p.toFixed(4),
      ];
    });
    box.innerHTML =
      '<h3>전체 120문항 비교</h3><div class="scroll" tabindex="0">' +
      table(
        [
          "지표",
          data.names[a],
          data.names[b],
          "차이",
          "차이의 95% 구간",
          "보정 p",
        ],
        rows,
      ) +
      '</div><p class="small">첫 번째 모델에서 두 번째 모델의 값을 뺐습니다. 지표마다 ' + Object.keys(data.pairwise_ci).length + '쌍을 비교해 보정한 p값이 0.05 미만이면 차이가 있다고 봅니다.</p>';
    return;
  }
  const ci =
    data.pairwise_ci[a + "-" + b] ||
    data.pairwise_ci[b + "-" + a]?.map((v) => -v).reverse();
  byId("difference").textContent = ci
    ? `전체 공통 ${data.common_case_count}문항에서 ${data.names[a]} − ${data.names[b]}의 원점수 차이는 ${(data.common_case_scores[a] - data.common_case_scores[b]).toFixed(2)}점입니다. 95% 구간은 ${ci.map((x) => x.toFixed(2)).join(" ~ ")}점이며, ${Object.keys(data.pairwise_ci).length}쌍 보정 후 ${(data.adjusted_p[a + "-" + b] ?? data.adjusted_p[b + "-" + a]) < 0.05 ? "차이가 관찰됩니다." : "우열을 구분하기 어렵습니다."}`
    : "";
}
async function openAnswer(event) {
  const key = event.target.closest("[data-order]")?.dataset.order;
  if (key) {
    if (metricNames[key] && key !== metricKey) selectMetric(key);
    else
      rankOrder = {
        key,
        flip: rankOrder.key === key ? !rankOrder.flip : false,
      };
    ranking();
    byId("chart")
      .querySelector('[data-order="' + key + '"]')
      .focus({ preventScroll: true });
    return;
  }
  const button = event.target.closest("[data-model]");
  if (!button) return;
  const { model, category } = button.dataset;
  byId("first").value = model;
  if (byId("second").value === model)
    byId("second").value = ordered(data.scores.overall.combined).find(
      (m) => m !== model,
    );
  if (button.dataset.case) {
    byId("case").value = button.dataset.case;
    byId("repeat").value = button.dataset.repeat;
  } else if (category)
    byId("case").value = data.cases.find((c) => c.category === category).id;
  else if (profile !== "overall")
    byId("case").value = data.cases.find((c) =>
      data.profiles[profile].categories.includes(c.category),
    ).id;
  await compare();
  location.hash = "compare";
  byId("compare").scrollIntoView();
}
function statistics() {
  byId("reliability").innerHTML = table(
    [
      "모델",
      "원점수",
      "95% 구간",
      "자동 통과율",
      "채점자 차이",
      "반복 차이",
      "재시도",
      "응답 중앙값",
    ],
    ordered(data.scores.overall.combined).map((m) => {
      const r = data.reliability[m];
      return [
        data.names[m],
        fixed(data.scores.overall.combined[m]),
        data.ci[m].map(fixed).join(" – "),
        fixed(r.checked) + "%",
        fixed(r.judge_mae),
        fixed(r.repeat_mae),
        r.retries,
        fixed(r.median_response_seconds) + "초",
      ];
    }),
  );
  byId("stat-note").textContent =
    `신뢰구간은 영역별 원자료를 10,000회 재표집해 계산했습니다.`;
}
function audit() {
  const order = ordered(data.scores.overall.combined),
    v = data.verification;
  const pct = (x) => fixed(x) + "%";
  const rank = (scores, m) =>
    1 + Object.values(scores).filter((x) => x > scores[m] + 1e-9).length;
  const display = (id, heads, rows) =>
    (byId(id).innerHTML = table(heads, rows));
  display(
    "success-table",
    [
      "모델",
      "기준 충족률",
      "기준 충족 답안",
      "중대 오류율",
      "자동 통과율",
      "만점률",
      "충족 답안당 비용",
      "충족 답안 / $1",
    ],
    order.map((m) => {
      const u = data.cost.models[m],
        r = data.reliability[m];
      return [
        data.names[m],
        pct(r.success),
        u.success + " / " + u.completed,
        pct(r.critical),
        pct(r.checked),
        pct(r.perfect),
        u.per_success ? money(u.per_success, 6) : "—",
        fixed(u.success / u.usd),
      ];
    }),
  );
  byId("review-totals").innerHTML = [
    [data.regrade ? "품질 채점" : "최초 채점", v.initial],
    data.judges.neon
      ? ["재검토 답안", v.reviewed]
      : [
          "Neon 별도 검증",
          Object.values(v.neon || {}).reduce((a, b) => a + b, 0),
        ],
    ["문체 점검", v.style],
  ]
    .map(([n, x]) => `<div>${n}<strong>${thousands(x)}건</strong></div>`)
    .join("");
  const note = byId("agreement-note");
  const pair = data.agreement["astra-fable"];
  if (note && pair) {
    note.textContent =
      `두 채점자의 점수 차이는 평균 ${pair.mae.toFixed(2)}점입니다. ` +
      `각자 준 점수가 90점 이상인지 비교했을 때 전체 답안의 ${pair.pass90.toFixed(2)}%에서 판단이 일치했습니다.`;
    note.hidden = false;
  }
  display(
    "judges-table",
    [
      "채점자",
      "평균",
      "표준편차",
      "만점률",
      "중대 오류율",
      "90점 이상",
      data.judges.neon ? "다른 두 명과 차이" : "상대와 평균 절대 차이",
    ],
    Object.entries(data.judges).map(([j, r]) => [
      judges[j],
      r.avg.toFixed(2),
      fixed(r.sd),
      pct(r.perfect),
      pct(r.critical),
      r.pass90,
      r.absolute.toFixed(2),
    ]),
  );
  display(
    "pairs-table",
    [
      "채점자 조합",
      "순위 상관",
      "평균 절대 차이",
      "90점 판정 일치",
      "중대 오류 일치",
      "공동 지적 / 전체 지적",
    ],
    Object.entries(data.agreement).map(([pair, r]) => [
      pair
        .split("-")
        .map((j) => judges[j])
        .join(" · "),
      r.rho.toFixed(3),
      r.mae.toFixed(2),
      pct(r.pass90),
      pct(r.critical),
      r.final_flags.both + " / " + (r.final_flags.both + r.final_flags.one),
    ]),
  );
  display(
    "audit-ranks",
    [
      "모델",
      "종합",
      "Astra",
      "Fable",
      ...(data.judges.neon ? ["Neon"] : []),
      "동일 제공사 제외",
      "문항 제외 범위",
    ],
    order.map((m) => [
      data.names[m],
      rank(data.scores.overall.combined, m),
      ...Object.keys(data.judges).map((j) => data.judges[j].ranks[m]),
      rank(data.scores.overall.outside, m),
      data.reliability[m].span.join("–"),
    ]),
  );
  display(
    "question-table",
    ["문항", "구분", "평균", "모델 간 표준편차", "만점 답안"],
    data.cases.map((c) => {
      const r = data.questions[c.id];
      return [c.title, c.tier, r.avg.toFixed(2), r.sd.toFixed(2), r.perfect];
    }),
  );
  display(
    "lab-summary",
    [
      "채점자",
      "같은 순서",
      "역순",
      "단독 채점",
      "장문 − 원문",
      "격식체 − 원문",
    ],
    Object.entries(data.experiment).map(([j, trial]) => [
      judges[j],
      ...["repeat", "reverse", "single", "long", "formal"].map((k) =>
        trial[k].mean.toFixed(2),
      ),
    ]),
  );
  if (data.validation) {
    byId("neon-check").hidden = false;
    const changes = byId("change-list");
    function listChanges() {
      const group = byId("change-scope").value;
      const changed = data.validation.changes.filter((x) => x.cohort === group);
      if (!changed.length) {
        changes.textContent = "이 표본에서는 판정이 바뀐 답안이 없습니다.";
        return;
      }
      display(
        "change-list",
        [
          "문항",
          "모델",
          "회차",
          "Astra",
          "Fable",
          "Neon",
          "공식 평균",
          "세 점수 평균",
        ],
        changed.map((x) => {
          const title = data.cases.find((c) => c.id === x.case_id).title;
          return [
            title,
            data.names[x.model],
            x.repeat,
            x.astra,
            x.fable,
            x.neon,
            x.official.toFixed(2),
            x.trio.toFixed(2),
          ];
        }),
      );
      changes.querySelectorAll("tbody td:first-child").forEach((td, i) => {
        const x = changed[i],
          link = document.createElement("button");
        Object.assign(link.dataset, {
          case: x.case_id,
          model: x.model,
          repeat: x.repeat,
        });
        link.textContent = td.textContent + " ↘";
        td.replaceChildren(link);
      });
    }
    byId("change-scope").onchange = listChanges;
    changes.onclick = async (e) => {
      if (!e.target.closest("[data-model]")) return;
      await openAnswer(e);
      byId("answer1")
        .querySelectorAll("details")
        .forEach((node, i) => (node.open = i < 3));
    };
    listChanges();
    byId("neon-groups").innerHTML = Object.entries(data.validation.groups)
      .map(([key, g]) => {
        const change = (100 * g.pass_flip) / g.n;
        return `<article><strong>${groupLabels[key]}</strong><b>${pct(change)}</b><div class="gauge" aria-hidden="true"><i style="width:${change}%"></i></div><span>${thousands(g.n)}건 중 ${thousands(g.pass_flip)}건 변화</span></article>`;
      })
      .join("");
  }
  const ids = Object.keys(data.judges);
  byId("sliders").innerHTML = ids
    .map(
      (j) =>
        `<label>${judges[j]} <output id="out-${j}"></output><input id="w-${j}" type="range" min="0" max="100" step="5" value="50"></label>`,
    )
    .join("");
  function mix() {
    let weights = ids.map((j) => Number(byId("w-" + j).value));
    if (!weights.some(Boolean)) {
      weights = ids.map(() => 1);
      ids.forEach((j) => (byId("w-" + j).value = 50));
    }
    const total = weights.reduce((a, b) => a + b);
    ids.forEach(
      (j, i) =>
        (byId("out-" + j).textContent = pct((100 * weights[i]) / total)),
    );
    function weighted(fn) {
      return Object.fromEntries(
        data.models.map((m) => [
          m,
          ids.reduce((a, j, i) => a + weights[i] * fn(m, j), 0) / total,
        ]),
      );
    }
    Object.values(data.scores).forEach(
      (row) => (row.custom = weighted((m, j) => row[j][m])),
    );
    data.category_scores.custom = Object.fromEntries(
      Object.keys(data.categories).map((c) => [
        c,
        weighted((m, j) => data.category_scores[j][c][m]),
      ]),
    );
    if (judge === "custom") {
      ranking();
      matrix();
    }
  }
  ids.forEach((j) => (byId("w-" + j).oninput = mix));
  byId("equal").onclick = () => {
    ids.forEach((j) => (byId("w-" + j).value = 50));
    mix();
  };
  mix();
}
async function start() {
  data = await load("summary.json");
  byId("profiles").innerHTML = Object.entries(labels)
    .map(([p, label]) => `<button data-profile="${p}">${label}</button>`)
    .join("");
  byId("profiles").onclick = (e) => {
    if (e.target.dataset.profile) {
      profile = e.target.dataset.profile;
      ranking();
    }
  };
  byId("area-judge").innerHTML = byId("judge").innerHTML;
  byId("judge").onchange = byId("area-judge").onchange = (e) => {
    const next = e.target.value;
    if (metricKey !== "quality") selectMetric("quality");
    judge = byId("judge").value = byId("area-judge").value = next;
    byId("mix").hidden = judge !== "custom";
    ranking();
    matrix();
  };
  byId("case").innerHTML = data.cases
    .map(
      (c) =>
        `<option value="${c.id}">${esc(data.categories[c.category])} · ${esc(c.title)}</option>`,
    )
    .join("");
  const order = ordered(data.scores.overall.combined);
  for (const [i, id] of ["first", "second"].entries()) {
    byId(id).innerHTML = order
      .map((m) => `<option value="${m}">${esc(data.names[m])}</option>`)
      .join("");
    byId(id).value = order[i];
  }
  ["first", "second", "case", "repeat"].forEach(
    (id) => (byId(id).onchange = compare),
  );
  byId("chart").onclick = byId("matrix").onclick = openAnswer;
  byId("style-view").onchange = styleTable;
  byId("style-model").innerHTML =
    '<option value="">모든 모델</option>' + byId("first").innerHTML;
  byId("threshold").onchange = costs;
  audit();
  Object.entries(data.categories).forEach(([k, v]) =>
    byId("vertical").add(new Option(v, k)),
  );
  byId("vertical").onchange = costMap;
  if (data.metrics) {
    byId("metrics").onclick = (e) => {
      if (e.target.dataset.metric) selectMetric(e.target.dataset.metric);
    };
    selectMetric("tscore");
  } else {
    ranking();
    matrix();
    costMap();
  }
  statistics();
  styleTable();
  costs();
  if (data.judges.neon) samples = await load("samples.json");
  const comparison = compare();
  if (!data.judges.neon) styleEvidence = await load("evidence.json");
  byId("style-model").onchange = byId("style-scope").onchange = evidence;
  byId("evidence").onclick = openAnswer;
  evidence();
  await comparison;
  document.documentElement.dataset.ready = "true";
  if (location.hash) byId(location.hash.slice(1))?.scrollIntoView();
}
start().catch((e) => {
  byId("error").textContent =
    "데이터를 불러오지 못했습니다. 새로 고침하거나 전체 보고서를 열어주세요.";
  console.error(e);
});
