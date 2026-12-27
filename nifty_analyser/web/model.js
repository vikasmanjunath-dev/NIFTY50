// Live record and model pages.
import { pct, h, card, stat, chart, legend, meter, download, header, csvHead } from "./ui.js";
import { promiseSection } from "./quant.js";
import { get } from "./common.js";

export async function record() {
  const d = await get("/api/record");
  const counted = d.rows.filter((r) => !r.late), late = new Set(d.rows.filter((r) => r.late).map((r) => r.date)).size;
  const sum = (key) => counted.reduce((s, r) => s + (r[key] || 0), 0);
  const graded = sum("graded"), right = sum("right"), above = sum("above"), ranged = sum("ranged");
  const dates = new Set(counted.filter((r) => r.graded).map((r) => r.date)).size;
  const saved = new Set(counted.map((r) => r.date)).size; // the 60-date target (KR1.1) counts dates saved in time, graded or not
  return [h("a", { href: "#/model" }, "‹ Model"), ...header("Live record", "Forecasts saved before the outcome was known"),
    h("div", { class: "grid" }, stat("Graded so far", graded, `from ${dates} forecast date${dates === 1 ? "" : "s"}; periods overlap`),
      stat("Right call", graded ? pct(right / graded, 0) : "–", graded ? `one fixed answer would get ${pct(Math.max(above, graded - above) / graded, 0)}` : "above or not above usual"),
      stat("Inside price range", ranged ? pct(sum("inside") / ranged, 0) : "–", "target 90%"), stat("Record integrity", d.chain_ok ? "Intact" : "BROKEN", "hash chain")),
    d.rows.length ? h("p", {}, h("button", { type: "button", class: "primary", onclick: () => download("live-record.csv",
      [["data_date", "horizon_days", "stocks", "graded", "right", "ranged", "inside_range", "saved_late"], ...d.rows.map((r) => [r.date, r.horizon, r.stocks, r.graded, r.right, r.ranged, r.inside, r.late ? "yes" : "no"])], csvHead("Saved forecasts graded against NSE prices", d.rows.map((r) => r.date).sort().at(-1))) }, "Export CSV")) : "",
    saved && saved < 60 ? h("p", { class: "dim" }, `Too early to judge: ${saved} of the 60 forecast dates needed are saved, and ${dates} have results so far.`) : "",
    late ? h("p", { class: "dim" }, `${late} date${late === 1 ? " was" : "s were"} saved after the next session had opened. ${late === 1 ? "It is" : "They are"} listed below but not counted above.`) : "",
    h("h2", {}, "By date"), h("div", { class: "list" }, d.rows.length ? d.rows.map((r) => h("div", { class: "filing" }, h("strong", {}, r.date),
      ` · ${r.horizon}-day · ${r.stocks} stocks · `, r.late ? [h("span", { class: "badge STALE" }, "saved late"), " "] : "", r.graded ? `${r.right} of ${r.graded} right${r.ranged ? `, ${r.inside} of ${r.ranged} inside their price range` : ""}` : [h("span", { class: "badge" }, "pending"), r.days_left ? ` due after ${r.days_left} more trading day${r.days_left === 1 ? "" : "s"}` : ""]))
      : h("div", { class: "empty" }, "Nothing saved yet."))];
}

// Past year replayed with the live forecasting code: a back-test, not the forward record.
function recentTest(recent) {
  if (!recent) return "";
  return Object.entries(recent).map(([n, r]) => [h("h2", {}, `Last year replayed: ${n}-day forecasts`),
    h("p", { class: "dim" }, `${r.n.toLocaleString("en-IN")} forecasts dated ${r.first} to ${r.last}, each made from data available on its day and graded on real prices.`),
    h("div", { class: "grid" }, stat("Right call", pct(r.accuracy), `always guessing the commoner outcome: ${pct(r.always_same_accuracy)}`),
      stat("Ranking score (AUC)", r.auc.toFixed(3), `simple rule: ${r.auc_persistence.toFixed(3)}`),
      stat("Strong calls right", pct(r.confident_accuracy), `${r.confident_n.toLocaleString("en-IN")} calls of 70% or more either way`),
      stat("Price range held", pct(r.coverage_90), r.coverage_90 < 0.88 ? "below the 90% target" : "target 90%")),
    h("details", {}, h("summary", {}, "Month by month"), h("div", { class: "list" },
      h("div", { class: "row head" }, h("span", {}, "Month"), h("span", {}, "Right call"), h("span", {}, "Range held"), h("span", {}, "Cases")),
      r.months.map((m) => h("div", { class: "row" }, h("strong", {}, m.month), meter(m.accuracy), h("span", {}, pct(m.coverage_90, 0)), h("span", { class: "dim" }, m.n)))))]);
}

export async function model() {
  const d = await get("/api/model");
  const last = d.rounds.at(-1);
  return [...header("Model", "How well it works, and what was tried"), h("p", {}, h("a", { href: "#/record" }, "See the live record")),
    h("div", { class: "grid" }, stat("5-day accuracy score (AUC)", last.h5.toFixed(3), "0.5 is a coin flip, 1.0 is perfect"),
      stat("20-day accuracy score (AUC)", last.h20.toFixed(3), "Past data, examined many times"), stat("Up or down", d.direction_auc.toFixed(2), "No better than chance")),
    recentTest(d.recent),
    promiseSection(d.promises),
    h("h2", {}, "Progress"), card(legend("5-day", "20-day"),
      chart([{ name: "5-day", values: d.rounds.map((r) => r.h5) }, { name: "20-day", values: d.rounds.map((r) => r.h20) }], d.rounds.map((r) => r.label), (v) => v.toFixed(3))),
    Object.entries(d.reliability).map(([n, rows]) => [h("h2", {}, `${n}-day: when it said this, how often it happened`),
      h("div", { class: "list" }, h("div", { class: "row head" }, h("span", {}, "Model said"), h("span", {}, "Actually happened"), h("span", {}, "Cases")),
        rows.map((r) => h("div", { class: "row" }, h("strong", {}, pct(r.said, 0)), meter(r.happened), h("span", { class: "dim" }, r.n.toLocaleString("en-IN")))))]),
    h("h2", {}, "Price-range reliability"), h("div", { class: "grid" }, Object.entries(d.ranges).filter(([, v]) => v).map(([n, v]) =>
      stat(`${n}-day ranges held`, pct(v.coverage_90), "target 90%"))),
    h("h2", {}, "Tried and rejected"), h("div", { class: "list" }, d.rejected.map((t) => h("div", { class: "filing" }, t))),
    h("footer", {}, "The forward record, built from new data only, is the real test.")];
}
