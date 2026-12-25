// Quant Lens panels on the stock page (T-233). Every value carries its class, sample size and date. Text goes in with textContent (ui.js h).
import { pct, h } from "./ui.js";

const signedPct = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${pct(Math.abs(v))}`;
const rupeesCrore = (v) => `₹${Math.round(v / 1e7).toLocaleString("en-IN")} cr`;
const SIGNED = /^(return_|from_|vs_|drawdown|max_drawdown|worst_)/;
export const show = (key, v) => (v == null ? "–" : key === "traded_value" ? rupeesCrore(v) : key === "relative_volume" ? `${v.toFixed(2)}×` : SIGNED.test(key) ? signedPct(v) : pct(v));

const PANELS = [["move", "How much it moves"], ["loss", "Past losses"], ["trend", "Trend and position"], ["activity", "Trading activity"]];
const COMPANY = [["pe", "Price to earnings", (v) => v.toFixed(1)], ["dividend_yield", "Dividend yield, past year", pct], ["margin", "Profit margin, latest quarter", pct],
  ["revenue_yoy", "Revenue on a year earlier", signedPct], ["profit_yoy", "Profit on a year earlier", signedPct]];

const value = (label, kind, shown, basis, says, not) => h("div", { class: "card stat" }, h("small", {}, label), h("b", {}, shown),
  h("small", {}, `${kind} · ${basis}`), h("details", {}, h("summary", {}, "What this means"), h("small", {}, `${says} ${not}`)));

export function quantSection(q, measures) {
  if (!q) return "";
  const out = [h("h2", {}, "Numbers on this stock")];
  const loss = [["var95_1d", 1], ["var95_5d", 5]].filter(([k]) => q[k]);
  if (loss.length || q.beta) {
    out.push(h("div", { class: "grid" },
      loss.map(([k, days]) => value(`Loss passed 1 time in 20, ${days} day${days > 1 ? "s" : ""}`, "FORECAST", pct(q[k].loss), `${days > 1 ? "last 250 sessions" : "recent sessions weighted most"}, to ${q.as_of}`,
        "A fall larger than this has been expected about once in twenty such periods.", "It is not the most that can be lost.")),
      q.beta ? value("Beta against the Nifty", "ESTIMATE", q.beta.value.toFixed(2), `1 year to ${q.as_of}, pulled toward 1`,
        "How far this stock has tended to move when the index moved 1%.", "It does not say what the index will do.") : ""));
  }
  for (const [panel, title] of PANELS) {
    const cells = measures.filter((m) => m.panel === panel && q.facts?.[m.key]?.value != null).map((m) => {
      const f = q.facts[m.key];
      return value(m.label, m.kind, show(m.key, f.value), f.date ? `on ${f.date}` : `${f.n} sessions to ${f.as_of}`, m.says, m.does_not_say);
    });
    if (cells.length) out.push(h("h3", {}, title), h("div", { class: "grid" }, cells));
  }
  const company = COMPANY.filter(([k]) => q.company?.[k] != null || q.company_missing?.[k]);
  if (company.length) out.push(h("h3", {}, "Company"), h("div", { class: "grid" }, company.map(([k, label, format]) =>
    (q.company[k] != null ? value(label, "FACT", format(q.company[k]), `filed results, ${q.as_of}`, "From filed quarters and NSE's list of dividends, bonuses and splits.", "It does not say whether the price is fair.")
      : h("div", { class: "card stat" }, h("small", {}, label), h("b", {}, "–"), h("small", {}, `not shown: ${q.company_missing[k]}`))))));
  out.push(h("p", { class: "dim" }, "Descriptions and measured estimates, not advice."));
  return out;
}
