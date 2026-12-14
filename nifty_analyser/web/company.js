// Company and market figures shown beside the forecast. Descriptive only. Server text goes in with textContent (ui.js h).
import { pct, h, card, stat, download } from "./ui.js";

export const crore = (rupees) => (rupees == null ? "–" : `₹${Math.round(rupees / 1e7).toLocaleString("en-IN")} cr`);
const change = (v) => (v == null ? "" : `${v > 0 ? "+" : ""}${pct(v)} on a year earlier`);
const flowText = (v) => `${v > 0 ? "+" : "−"}₹${Math.abs(Math.round(v)).toLocaleString("en-IN")} cr`;
export const resultRows = (items) => [["quarter_end", "filed", "revenue_rupees", "profit_rupees", "eps", "revenue_change", "profit_change"],
  ...items.map((r) => [r.quarter, r.filed, r.revenue, r.profit, r.eps, r.revenue_yoy, r.profit_yoy])];

export function resultsSection(symbol, items) {
  if (!items?.length) return "";
  const now = items[0];
  return [h("h2", {}, "Latest quarterly results"),
    h("div", { class: "grid" }, stat("Revenue", crore(now.revenue), change(now.revenue_yoy)),
      stat("Profit after tax", crore(now.profit), change(now.profit_yoy)), stat("Earnings per share", now.eps == null ? "–" : `₹${now.eps}`, `quarter to ${now.quarter}, filed ${now.filed}`)),
    h("div", { class: "list" }, items.slice(1).map((r) => h("div", { class: "filing" }, h("strong", {}, r.quarter),
      ` · revenue ${crore(r.revenue)} · profit ${crore(r.profit)}`))),
    h("p", {}, h("button", { type: "button", onclick: () => download(`${symbol}-results.csv`, resultRows(items)) }, "Results as CSV")),
    h("p", { class: "dim" }, "As filed with NSE, consolidated where the company files it. For insurers, revenue is net premium income. Not part of the forecast.")];
}

export function deliverySection(d) {
  if (!d) return "";
  return [h("h2", {}, "Delivery: shares actually taken home"),
    h("div", { class: "grid" }, stat(`On ${d.date}`, pct(d.latest), "of traded shares; the rest were bought and sold the same day"),
      stat("20-day average", pct(d.avg20)), stat(`${d.days}-day average`, pct(d.year)))];
}

export function flowsSection(flows) {
  if (!flows?.length) return "";
  return [h("h2", {}, "Institutions buying and selling"),
    h("div", { class: "grid" }, flows.map((f) => stat(f.who, flowText(f.latest), `net on ${f.date} · ${flowText(f.sum)} over ${f.days} reported days`))),
    h("p", { class: "dim" }, "Net share purchases (+) or sales (−), from NSDL. Past flows; no forecast uses them.")];
}

export function reportedSection(items) {
  if (!items?.length) return "";
  return [h("h2", {}, "Results filed in the last 7 days"), h("div", { class: "tiles" }, items.map((r) =>
    h("a", { class: "card", href: `#/stock/${encodeURIComponent(r.id)}` }, h("strong", {}, r.symbol),
      h("div", { class: "dim" }, r.profit_yoy == null ? `profit ${crore(r.profit)}` : `profit ${change(r.profit_yoy)}`))))];
}

export function sectorResults(rows) {
  const have = rows.filter((r) => r.results);
  if (!have.length) return "";
  return [h("h2", {}, "Latest results"), h("div", { class: "list" }, have.map((r) => h("a", { class: "filing", href: `#/stock/${encodeURIComponent(r.id)}` },
    h("strong", {}, r.symbol), ` · quarter to ${r.results.quarter} · revenue ${r.results.revenue_yoy == null ? "–" : pct(r.results.revenue_yoy)} · profit ${r.results.profit_yoy == null ? "–" : pct(r.results.profit_yoy)}`))),
    h("p", { class: "dim" }, "Change on the same quarter a year earlier. No percentage when the earlier figure was a loss.")];
}

const SHORTCUTS = [["/", "Search on this page"], ["⌘K or Ctrl K", "Jump to any stock"], ["← →", "Step through a focused chart"], ["?", "This list"], ["Esc", "Close"]];

export function shortcutHelp() {
  if (document.querySelector("dialog.keys")) return;
  const box = h("dialog", { class: "keys card", "aria-label": "Keyboard shortcuts" }, h("h2", {}, "Keyboard shortcuts"),
    SHORTCUTS.map(([key, what]) => h("p", {}, h("kbd", {}, key), ` ${what}`)), h("button", { type: "button", onclick: () => box.close() }, "Close"));
  box.addEventListener("close", () => box.remove());
  document.body.append(box);
  box.showModal();
}
