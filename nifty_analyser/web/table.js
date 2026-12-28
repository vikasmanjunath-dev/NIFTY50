// A desk table: sort by a header, filter rows, keep to the reader's own names, fold long lists. Local only, like desk.js.
import { h } from "./ui.js";

const FOLD = 15;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const text = (c) => String(c && typeof c === "object" ? c.text : c ?? "");

// "₹1,200", "+2.1%", "−0.4%", "3.5×" and "12 of 40" sort as the numbers they start with; dates and words sort as text; "–" goes last.
export function sortValue(c) {
  const s = text(c).trim();
  if (s === "–" || s === "") return null;
  // "26 Dec 19:46" carries no year: cells sort by month and day, and `sorted` puts early months after late ones when both appear
  const day = s.match(/^(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b(?: (\d{4}))?(?: (\d\d):(\d\d))?/);
  if (day) return { month: MONTHS.indexOf(day[2]), year: Number(day[3]) || null, rest: Number(day[1]) * 1440 + Number(day[4] || 0) * 60 + Number(day[5] || 0) };
  const n = s.replace(/−/g, "-").replace(/[₹,+]/g, "").match(/^(-?\d+(?:\.\d+)?)(?:[×%]| of |$)/);
  return n ? Number(n[1]) : s.toLowerCase();
}
export function sorted(rows, column, down) {
  const keys = rows.map((r) => sortValue(r[column]));
  const wraps = keys.some((k) => k?.month >= 9) && keys.some((k) => k && k.month <= 2);
  // a cell from another year prints it; the others are then this year's
  const years = keys.some((k) => k?.year), now = new Date().getFullYear();
  const key = (k) => (k && typeof k === "object" ? (years ? (k.year || now) * 12 + k.month : k.month + (wraps && k.month <= 2 ? 12 : 0)) * 100000 + k.rest : k);
  return rows.map((r, i) => [r, key(keys[i])]).sort(([, x], [, y]) => {
    if (x === null || y === null) return (x === null) - (y === null);
    const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
    return down ? -order : order;
  }).map(([r]) => r);
}
// a cell names one of the reader's stocks when it is, or is a pair containing, one of their symbols
export const ownRow = (row, names) => row.some((c) => text(c).split(/[\s,/]+/).some((word) => names.has(word)));

const isDense = () => { try { return localStorage.getItem("denseTables") === "1"; } catch { return false; } };
export function dataTable(columns, rows, { label, names = new Set(), cell }) {
  let by = -1, down = false, all = false, mine = false, typed = "";
  const body = h("tbody", {}), count = h("span", { class: "dim", role: "status" });
  const heads = columns.map((name, i) => {
    const th = h("th", { scope: "col" }, h("button", { type: "button", class: "desk-sort", onclick: () => { down = by === i ? !down : false; by = i; draw(); } }, name));
    return th;
  });
  const more = h("button", { type: "button", onclick: () => { all = !all; draw(); } });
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
  const table = h("table", { class: `stack desk-table${isDense() ? " dense" : ""}` }, h("thead", {}, h("tr", {}, heads)), body);
  // closer rows, on wide screens only (app.css hides the button on a phone); the choice is kept in this browser
  const dense = long ? h("button", { type: "button", class: "dense-toggle", "aria-pressed": String(isDense()), onclick: (e) => {
    const on = !isDense();
    try { localStorage.setItem("denseTables", on ? "1" : "0"); } catch { return; }
    for (const t of document.querySelectorAll("table.desk-table")) t.classList.toggle("dense", on);
    for (const b of document.querySelectorAll(".dense-toggle")) b.setAttribute("aria-pressed", String(on));
  } }, "Dense rows") : null;
  return [find || own ? h("div", { class: "desk-tools noprint" }, find, own, dense, count) : null,
    h("div", { class: "scroller card", tabindex: "0", role: "region", "aria-label": label }, table),
    h("p", { class: "noprint" }, more)];
}
