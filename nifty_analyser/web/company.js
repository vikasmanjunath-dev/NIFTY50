// Company and market figures shown beside the forecast. Descriptive only. Server text goes in with textContent (ui.js h).
import { pct, h, card, stat, download, csvHead } from "./ui.js";

const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "");
const grouped = (v) => Math.abs(Math.round(v)).toLocaleString("en-IN");
export const crore = (rupees) => (rupees == null ? "–" : `${Math.round(rupees / 1e7) < 0 ? "−" : ""}₹${grouped(rupees / 1e7)} cr`);
export const signed = (v) => (v == null ? "–" : `${sign(v)}${pct(Math.abs(v))}`);
export const perShare = (v) => (v == null ? "–" : `${v < 0 ? "−" : ""}₹${Math.abs(v)}`);
const change = (v) => (v == null ? "" : `${signed(v)} on a year earlier`);
export const flowText = (v) => `${sign(Math.round(v))}₹${grouped(v)} cr`;
const basisText = (b) => (b === "Consolidated" ? "group (consolidated) figures" : "company-only (standalone) figures");
export const resultRows = (items) => [["quarter_end", "filed", "revenue_rupees", "profit_rupees", "eps", "revenue_change", "profit_change", "basis"],
  ...items.map((r) => [r.quarter, r.filed, r.revenue, r.profit, r.eps, r.revenue_yoy, r.profit_yoy, r.basis])];

// Each quarter beside the same quarter a year earlier (T-291). Figures are as first filed; a later, different filing is marked.
function yearTable(items) {
  const rows = items.filter((r) => r.revenue_year_ago != null || r.profit_year_ago != null);
  if (!rows.length) return "";
  const mark = (restated) => (restated ? " (restated later)" : "");
  const line = (now, before, growth) => `${crore(before)} → ${crore(now)}${growth == null ? "" : ` (${signed(growth)})`}`;
  return [h("h3", {}, "Change on a year earlier"), h("div", { class: "card", tabindex: "0", role: "region", "aria-label": "Change on a year earlier" }, h("table", {},
    h("thead", {}, h("tr", {}, ["Quarter to", "Revenue", "Profit after tax"].map((c) => h("th", { scope: "col" }, c)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, h("th", { scope: "row" }, `${r.quarter}${mark(r.restated)}${r.restated_year_ago ? " (year-earlier figures restated later)" : ""}`),
      h("td", {}, line(r.revenue, r.revenue_year_ago, r.revenue_yoy)), h("td", {}, line(r.profit, r.profit_year_ago, r.profit_yoy)))))))];
}

function restatementList(items) {
  const rows = items.flatMap((r) => (r.restatements || []).map((x) => h("div", { class: "filing" }, h("strong", {}, `Quarter to ${r.quarter}`),
    ` · first filed ${r.filed}: revenue ${crore(r.revenue)}, profit ${crore(r.profit)} · filed again ${x.filed}: revenue ${crore(x.revenue)}, profit ${crore(x.profit)}`)));
  return rows.length ? [h("h3", {}, "Figures that were later filed differently"), h("div", { class: "list" }, rows)] : "";
}

export function resultsSection(symbol, items, old, summary) {
  if (!items?.length) return "";
  const now = items[0];
  return [h("h2", {}, "Latest quarterly results"),
    old ? h("div", { class: "card notice" }, `The newest quarter on file ended ${now.quarter}. A later one has probably been filed and is missing here.`) : "",
    summary ? h("p", {}, summary) : "",
    h("div", { class: "grid" }, stat("Revenue", crore(now.revenue), change(now.revenue_yoy)),
      stat("Profit after tax", crore(now.profit), change(now.profit_yoy)), stat("Earnings per share", perShare(now.eps), `quarter to ${now.quarter}, filed ${now.filed}`)),
    h("div", { class: "list" }, items.slice(1).map((r) => h("div", { class: "filing" }, h("strong", {}, r.quarter),
      ` · revenue ${crore(r.revenue)} · profit ${crore(r.profit)}`))),
    yearTable(items), restatementList(items),
    h("p", {}, h("button", { type: "button", onclick: () => download(`${symbol}-results.csv`, resultRows(items), csvHead("Quarterly results as filed with NSE; newest filing date", now.filed)) }, "Results as CSV")),
    h("p", { class: "dim" }, `As first filed with NSE: ${basisText(now.basis)}. Revenue means interest earned for a bank and net premium income for an insurer. Not part of the forecast.`)];
}

export function indexHistorySection(items) {
  if (!items?.length) return "";
  return [h("h2", {}, "Joining and leaving the Nifty 50"), h("div", { class: "list" }, items.map((x) => h("div", { class: "filing" },
    h("strong", {}, x.effective), ` · ${x.action} · announced ${x.announced}${x.announced_is_estimate ? " (estimated date)" : ""}`))),
    h("p", { class: "dim" }, "Source: the list of replacements in Wikipedia's NIFTY 50 article, which cites NSE circulars and news. Changes from September 2021 on only.")];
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
    h("div", { class: "grid" }, flows.map((f) => stat(f.who, flowText(f.latest), `reported ${f.date} · ${flowText(f.sum)} over ${f.days} reports`))),
    h("p", { class: "dim" }, "Net share purchases (+) or sales (−), including new share issues, from NSDL. A report's date is when NSDL published it; its trades can be from the day before. Past flows; no forecast uses them.")];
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
    h("strong", {}, r.symbol), ` · quarter to ${r.results.quarter} · revenue ${signed(r.results.revenue_yoy)} · profit ${signed(r.results.profit_yoy)}`))),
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
