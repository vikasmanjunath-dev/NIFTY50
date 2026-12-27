// A desk table: sort by a header, filter rows, keep to the reader's own names, fold long lists. Local only, like desk.js.
import { h } from "./ui.js";

const FOLD = 15;
const text = (c) => String(c && typeof c === "object" ? c.text : c ?? "");

// "₹1,200", "+2.1%", "−0.4%", "3.5×" and "12 of 40" sort as the numbers they start with; dates and words sort as text; "–" goes last.
export function sortValue(c) {
  const s = text(c).trim();
  if (s === "–" || s === "") return null;
  const n = s.replace(/−/g, "-").replace(/[₹,+]/g, "").match(/^(-?\d+(?:\.\d+)?)(?:[×%]| |$)/);
  return n ? Number(n[1]) : s.toLowerCase();
}
export function sorted(rows, column, down) {
  return [...rows].sort((a, b) => {
    const x = sortValue(a[column]), y = sortValue(b[column]);
    if (x === null || y === null) return (x === null) - (y === null);
    const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
    return down ? -order : order;
  });
}
// a cell names one of the reader's stocks when it is, or is a pair containing, one of their symbols
export const ownRow = (row, names) => row.some((c) => text(c).split(/[\s,/]+/).some((word) => names.has(word)));

export function dataTable(columns, rows, { label, names = new Set(), cell }) {
  let by = -1, down = false, all = false, mine = false, typed = "";
  const body = h("tbody", {}), count = h("span", { class: "dim", role: "status" });
  const heads = columns.map((name, i) => {
    const th = h("th", { scope: "col" }, h("button", { type: "button", class: "desk-sort", onclick: () => { down = by === i ? !down : false; by = i; draw(); } }, name));
    return th;
  });
  const more = h("button", { type: "button", class: "noprint", onclick: () => { all = !all; draw(); } });
  const some = rows.some((r) => ownRow(r, names));
  function draw() {
    const kept = (by < 0 ? rows : sorted(rows, by, down)).filter((r) => (!mine || ownRow(r, names)) && (!typed || r.some((c) => text(c).toLowerCase().includes(typed))));
    heads.forEach((th, i) => th.setAttribute("aria-sort", i === by ? (down ? "descending" : "ascending") : "none"));
    // folded rows stay in the page, so that printing shows every one
    body.replaceChildren(...kept.map((r, at) => h("tr", { class: !all && at >= FOLD ? "desk-more" : null }, r.map((c, i) =>
      h("td", { "data-label": columns[i] }, cell(c), i === 0 || columns[i] === "Stock" ? (names.has(text(c)) ? h("span", { class: "badge" }, "yours") : null) : null)))));
    count.textContent = typed || mine ? `${kept.length} of ${rows.length} rows` : "";
    more.hidden = kept.length <= FOLD;
    more.textContent = all ? `Show ${FOLD} rows` : `Show all ${kept.length}`;
  }
  const long = rows.length > 5;
  const find = long ? h("input", { type: "search", placeholder: "Filter rows", "aria-label": `Filter rows of ${label}`, oninput: (e) => { typed = e.target.value.trim().toLowerCase(); draw(); } }) : null;
  const own = some ? h("button", { type: "button", "aria-pressed": "false", onclick: (e) => { mine = !mine; e.target.setAttribute("aria-pressed", String(mine)); draw(); } }, "My names only") : null;
  draw();
  return [find || own ? h("div", { class: "desk-tools noprint" }, find, own, count) : null,
    h("div", { class: "scroller card", tabindex: "0", role: "region", "aria-label": label }, h("table", { class: "stack desk-table" }, h("thead", {}, h("tr", {}, heads)), body)),
    h("p", {}, more)];
}
