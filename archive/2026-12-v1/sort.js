// Applies to the dashboard, the standalone report and the archived edition.
(() => {
  const collator = new Intl.Collator("ko", {
    numeric: true,
    sensitivity: "base",
  });
  const previous = new WeakMap();
  function value(cell) {
    const text = (cell.dataset.sort ?? cell.textContent).trim();
    if (!text || text === "—" || text === "없음") return null;
    const number = text
      .replaceAll(",", "")
      .replace(/^\$/, "")
      .replace(/^−/, "-")
      .match(/^[+-]?(?:\d+\.?\d*|\.\d+)(?=$|\s|%|점|회|개|건|초|–|\/)/);
    return number ? Number(number[0]) : text;
  }
  function sort(table, index, direction) {
    const heads = table.tHead.rows[0].cells;
    for (const h of heads) h.removeAttribute("aria-sort");
    heads[index].setAttribute("aria-sort", direction);
    const body = table.tBodies[0];
    const rows = Array.from(body.rows);
    rows.sort((a, b) => {
      const x = value(a.cells[index]),
        y = value(b.cells[index]);
      if (x === null || y === null)
        return Number(x === null) - Number(y === null);
      const diff =
        typeof x === "number" && typeof y === "number"
          ? x - y
          : collator.compare(x, y);
      return direction === "ascending" ? diff : -diff;
    });
    body.append(...rows);
    previous.set(table.parentNode.id ? table.parentNode : table, {
      index,
      direction,
    });
  }
  function enhance(table) {
    if (!table.tHead || !table.tBodies[0] || table.tBodies[0].rows.length < 2)
      return;
    const heads = table.tHead.rows[0].cells;
    if (heads[0].querySelector(".order")) return;
    for (const [i, h] of Array.from(heads).entries()) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "order";
      button.title = h.textContent.trim() + " 기준 정렬";
      button.append(...h.childNodes);
      button.addEventListener("click", () => {
        const current = h.getAttribute("aria-sort");
        const asc = current
          ? current === "descending"
          : i === 0 || /비용|단가|시간/.test(button.textContent);
        sort(table, i, asc ? "ascending" : "descending");
      });
      h.append(button);
    }
    const state = previous.get(table.parentNode.id ? table.parentNode : table);
    if (state && heads[state.index]) sort(table, state.index, state.direction);
  }
  document.querySelectorAll("table").forEach(enhance);
  if (document.querySelector(".dashboard")) {
    const observer = new MutationObserver((records) => {
      for (const r of records) {
        if (r.target.tagName === "TABLE") enhance(r.target);
        for (const n of r.addedNodes)
          if (n.nodeType === 1) {
            if (n.tagName === "TABLE") enhance(n);
            else if (n.tagName === "DIV")
              n.querySelectorAll("table").forEach(enhance);
          }
      }
    });
    observer.observe(document.querySelector(".dashboard"), {
      childList: true,
      subtree: true,
    });
  }
})();
