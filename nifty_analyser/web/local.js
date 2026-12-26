// Screens for this computer only, never published: the trade book (T-297) and your own limits (T-289).
import { pct, h, card, stat, header } from "./ui.js";
import { get } from "./common.js";
import { rupees } from "./portfolio.js";

const post = (path, body) => fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" }, body: JSON.stringify(body) }).catch(() => null);
const why = async (res) => { const d = res && (await res.json().catch(() => null))?.detail; return typeof d === "string" ? d : "The app's server did not accept it."; };
const back = () => h("a", { href: "#/system" }, "‹ System");

export async function trades() {
  const out = h("div", { "aria-live": "polite" });
  const file = h("input", { type: "file", accept: ".csv,text/csv", "aria-label": "Broker trade book (CSV)", onchange: async (e) => {
    const chosen = e.target.files[0];
    if (!chosen) return;
    const res = await post("/api/tradebook", { text: await chosen.text() });
    e.target.value = "";
    if (!res?.ok) return out.replaceChildren(card(`Could not read the trade book: ${await why(res)}`));
    const d = await res.json(), held = (v, unit) => (v == null ? "–" : `average held ${v.toFixed(1)} ${unit}`);
    out.replaceChildren(h("p", { class: "dim" }, `${d.fills} fills, ${d.first_day ?? "–"} to ${d.last_day ?? "–"}`),
      h("div", { class: "grid" }, stat("Turnover", rupees(d.turnover), "bought plus sold"),
        stat("Charges", rupees(d.charges), d.charges_share_of_turnover == null ? "" : `${pct(d.charges_share_of_turnover, 3)} of turnover`),
        stat("Realised before charges", rupees(d.gross_realised), ""), stat("Realised after charges", rupees(d.net_realised), "before tax"),
        stat("Same-day round trips", String(d.intraday.round_trips), held(d.intraday.avg_hold_min, "minutes")),
        stat("Delivery shares closed", String(d.delivery.shares_closed), held(d.delivery.avg_hold_days, "days"))),
      h("p", { class: "dim" }, `${d.delivery.shares_still_held} shares still held. ${d.delivery.shares_sold_without_purchase} sold with no purchase in the file (no hold time or gain for those). `
        + `Charges use the rates of ${d.rates_as_of}${d.rates_assumed ? "; some trades are older, so their rates are assumed" : ""}. Estimates, not a contract note.`));
  } });
  return [back(), ...header("Trade book", "What your trades turned over, what charges took and how long you held. Read on this computer and not saved."), h("div", { class: "controls" }, file),
    h("p", { class: "dim" }, "A CSV with the columns symbol, trade_date, trade_type (buy or sell), quantity and price. Zerodha's tradebook export has them."), out];
}

export async function limits() {
  const d = await get("/api/limits");
  let rules = d.rules;
  const list = h("div", { class: "list" }), said = h("p", { class: "dim", role: "status" });
  const save = async (next) => {
    const res = await post("/api/limits", { rules: next });
    if (!res?.ok) { said.textContent = await why(res); return false; }
    rules = (await res.json()).rules;
    said.textContent = "Saved. Checked after the next evening refresh.";
    draw();
    return true;
  };
  const draw = () => list.replaceChildren(...(rules.length ? rules.map((r, at) => h("div", { class: "filing holding" },
    h("strong", {}, r.id), h("span", {}, ` ${d.measures[r.measure]} ${"above" in r ? "above" : "below"} ${r.above ?? r.below}`),
    h("button", { type: "button", class: "plain", "aria-label": `Remove limit ${at + 1}, ${r.id}`, onclick: () => save(rules.filter((_, i) => i !== at)) }, "Remove")))
    : [h("div", { class: "empty" }, "No limits set.")]));
  const id = h("input", { "aria-label": "Stock", placeholder: "NSE:TCS or INFY", required: true });
  const measure = h("select", { "aria-label": "Measure" }, Object.entries(d.measures).map(([v, t]) => h("option", { value: v }, t)));
  const side = h("select", { "aria-label": "Side" }, ["above", "below"].map((s) => h("option", { value: s }, s)));
  const value = h("input", { type: "number", step: "any", "aria-label": "Limit", placeholder: "0.35", required: true });
  const form = h("form", { class: "controls", onsubmit: async (e) => { e.preventDefault();
    if (await save([...rules, { id: id.value, measure: measure.value, [side.value]: Number(value.value) }])) { id.value = ""; value.value = ""; } } },
    id, measure, side, value, h("button", { class: "primary" }, "Add"));
  draw();
  return [back(), ...header("Your limits", "A notification when a risk or trading measure crosses a number you choose. Price and return alerts are not offered."),
    d.problem ? card(`${d.problem}. Correct or delete the file before editing here.`) : [form, h("p", { class: "dim" }, "Volatility and percentile are fractions: 0.35 is 35%."), said, list]];
}
