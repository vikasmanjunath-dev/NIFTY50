// Screens for this computer only, never published: the trade book (T-297), your own limits (T-289) and your decision journal.
import { pct, h, card, stat, header, download, csvHead } from "./ui.js";
import { get } from "./common.js";
import { rupees, holdings, saveHoldings } from "./portfolio.js";

const post = (path, body) => fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" }, body: JSON.stringify(body) }).catch(() => null);
const why = async (res) => { const d = res && (await res.json().catch(() => null))?.detail; return typeof d === "string" ? d : "The app's server did not accept it."; };
const back = () => h("a", { href: "#/system" }, "‹ System");

// Month by month, for whoever prepares your return. Built here from the reply; nothing is written on the computer.
function monthly(d) {
  const rows = d.months.map((m) => [m.month, m.turnover, m.charges]);
  return h("section", {}, h("h2", {}, "By month"), h("div", { class: "card", tabindex: 0 }, h("table", {},
    h("thead", {}, h("tr", {}, ["Month", "Turnover", "Charges (estimated)"].map((c) => h("th", { scope: "col" }, c)))),
    h("tbody", {}, rows.map(([m, t, c]) => h("tr", {}, [m, rupees(t), rupees(c)].map((x) => h("td", {}, x))))))),
    h("p", {}, h("button", { type: "button", onclick: () => download("trade-statement-by-month.csv", [["month", "turnover_rupees", "estimated_charges_rupees"], ...rows,
      ["total", d.turnover, d.charges], [], ["note", `Charges are estimates at rates of ${d.rates_as_of}; use your broker's contract notes. Not tax advice.`]]) }, "Download the statement (CSV)")),
    h("p", { class: "dim" }, "Not tax advice. Turnover here is bought plus sold, which is not the figure every tax rule means by turnover."));
}

const sheet = (head, rows) => h("div", { class: "card", tabindex: "0", role: "region", "aria-label": `Table: ${head[0]}` },
  h("table", { class: "stack" }, h("thead", {}, h("tr", {}, head.map((c) => h("th", { scope: "col" }, c)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c, i) => h("td", { "data-label": head[i] }, c)))))));
const CAVEAT = "Splits, bonuses (nil cost, held from the ex-date) and renames are applied from the stored exchange lists; demergers, mergers and rights are not, and shares bought outside this file are unknown. Not tax advice; check with your broker's statement.";

function yearly(d) {
  if (!d.years.length) return [];
  const head = ["Financial year", "Same day", "Held 12 months or less", "Held over 12 months", "Charges (estimated)"];
  const keys = ["year", "same_day", "upto_12_months", "over_12_months", "charges"];
  return [h("h2", {}, "Realised by financial year"), h("p", { class: "dim" }, `Rupees before charges, matched first in, first out. ${CAVEAT}`),
    sheet(head, d.years.map((y) => keys.map((k, i) => (i ? rupees(y[k]) : y[k])))),
    h("p", {}, h("button", { type: "button", onclick: () => download("realised-by-financial-year.csv", [keys, ...d.years.map((y) => keys.map((k) => y[k])), [], ["note", CAVEAT]]) }, "Download by year (CSV)")),
    d.unmatched_sales.length ? [h("h3", {}, "Sales with no purchase in the file"), h("p", { class: "dim" }, "No gain is worked out for these."),
      sheet(["Stock", "Sold on", "Shares"], d.unmatched_sales.map((u) => [u.symbol, u.date, u.qty]))] : []];
}

// Open lots at their last stored close, read by the same parser as a holdings file; the list stays in this browser.
function useAsHoldings(d) {
  const said = h("p", { class: "dim", role: "status" }), qty = new Map();
  for (const l of d.open_lots) qty.set(l.symbol, (qty.get(l.symbol) || 0) + l.qty);
  const use = async () => {
    const priced = [...qty].filter(([s]) => d.closes[s]);
    const res = priced.length ? await post("/api/holdings/parse", { text: ["symbol,quantity,closing price", ...priced.map(([s, n]) => `${s},${n},${d.closes[s]}`)].join("\n") }) : null;
    if (priced.length && !res?.ok) { said.textContent = await why(res); return; }
    const read = res ? Object.entries((await res.json()).holdings) : [];
    const found = new Set(read.map(([id]) => id.split(":").pop()));
    const left = [...qty.keys()].filter((s) => !found.has(s));
    const unknown = left.length ? ` Not added (no price here or not covered): ${left.join(", ")}.` : "";
    if (!read.length) { said.textContent = `Nothing to add.${unknown}`; return; }
    if (holdings.size && !confirm(`Replace your ${holdings.size} holding amount${holdings.size === 1 ? "" : "s"} with ${read.length === 1 ? "this one" : `these ${read.length}`}?`)) return;
    holdings.clear();
    for (const [id, value] of read) holdings.set(id, value);
    saveHoldings();
    said.textContent = `${read.length} stock${read.length === 1 ? "" : "s"} set on the Portfolio page, at the latest stored close.${unknown}`;
  };
  return [h("p", {}, h("button", { type: "button", onclick: use }, "Use shares still held as my holdings")), said];
}

function openLots(d) {
  if (!d.open_lots.length) return [];
  const today = new Date().toLocaleDateString("en-CA");
  return [h("h2", {}, "Shares still held, by purchase"), h("p", { class: "dim" }, `The date from which each purchase counts as held for more than 12 months. ${CAVEAT}`),
    sheet(["Stock", "Bought on", "Shares", "Price", "Over 12 months"], d.open_lots.map((l) => [l.symbol, l.bought, l.qty, `₹${l.price.toLocaleString("en-IN")}`,
      `${l.over_12_months_from <= today ? "since" : "from"} ${l.over_12_months_from}`])), ...useAsHoldings(d)];
}

export async function trades() {
  const out = h("div", { "aria-live": "polite" });
  const file = h("input", { type: "file", accept: ".csv,text/csv", multiple: true, "aria-label": "Broker trade books (CSV)", onchange: async (e) => {
    const chosen = [...e.target.files];
    if (!chosen.length) return;
    const res = await post("/api/tradebook", { texts: await Promise.all(chosen.map((f) => f.text())) });
    e.target.value = "";
    if (!res?.ok) return out.replaceChildren(card(`Could not read the trade book: ${await why(res)}`));
    const d = await res.json(), held = (v, unit) => (v == null ? "–" : `average held ${v.toFixed(1)} ${unit}`);
    out.replaceChildren(h("p", { class: "dim" }, `${d.fills} fills, ${d.first_day ?? "–"} to ${d.last_day ?? "–"}${d.files > 1 ? `, from ${d.files} files` : ""}`),
      d.overlap_unchecked ? card("These files cover some of the same dates and not every row has a trade_id, so a trade present in two files is counted twice. Choose files whose dates do not overlap.") : "",
      h("div", { class: "grid" }, stat("Turnover", rupees(d.turnover), "bought plus sold"),
        stat("Charges", rupees(d.charges), d.charges_share_of_turnover == null ? "" : `${pct(d.charges_share_of_turnover, 3)} of turnover`),
        stat("Realised before charges", rupees(d.gross_realised), ""), stat("Realised after charges", rupees(d.net_realised), "before tax"),
        stat("Same-day round trips", String(d.intraday.round_trips), held(d.intraday.avg_hold_min, "minutes")),
        stat("Delivery shares closed", String(d.delivery.shares_closed), held(d.delivery.avg_hold_days, "days"))),
      h("p", { class: "dim" }, `${d.delivery.shares_still_held} shares still held. ${d.delivery.shares_sold_without_purchase} sold with no purchase in the file (no hold time or gain for those). `
        + `Charges use the rates of ${d.rates_as_of}${d.rates_assumed ? "; some trades are older, so their rates are assumed" : ""}. Estimates, not a contract note.`
        + (d.actions_missing ? " The corporate-action list is missing, so splits and bonuses are not allowed for." : " Splits, bonuses and renamed companies are allowed for; demergers and rights are not.")),
      ...[monthly(d), yearly(d), openLots(d)].flat(Infinity));
  } });
  return [back(), ...header("Trade book", "What your trades turned over, what charges took and how long you held. Read on this computer and not saved."), h("div", { class: "controls" }, file),
    h("p", { class: "dim" }, "A CSV with the columns symbol, trade_date, trade_type (buy or sell), quantity and price. Zerodha's tradebook export has them. One download covers about a year, so choose all your files together: a sale in one is then matched to a purchase in another."), out];
}

const figure = (v) => Number(v.toPrecision(4)).toLocaleString("en-IN", { maximumFractionDigits: 4 });
// A stock id handed over in the address (#/limits/NSE:TCS); anything else is ignored.
const handed = (arg) => (/^[A-Z]+:[A-Z0-9&-]{1,30}$/.test(arg || "") ? arg : "");
export async function limits(arg) {
  const d = await get("/api/limits");
  let rules = d.rules, now = d.now;
  const list = h("div", { class: "list" }), said = h("p", { class: "dim", role: "status" });
  const save = async (next) => {
    const res = await post("/api/limits", { rules: next });
    if (!res?.ok) { said.textContent = await why(res); return false; }
    ({ rules, now } = await res.json());
    said.textContent = "Saved. Checked after the next evening refresh.";
    draw();
    return true;
  };
  const draw = () => list.replaceChildren(...(rules.length ? rules.map((r, at) => h("div", { class: "filing holding limit" },
    h("strong", {}, r.id), h("span", {}, ` ${d.measures[r.measure]} ${"above" in r ? "above" : "below"} ${r.above ?? r.below}`),
    h("span", { class: "dim" }, now[at]?.value == null ? " · now: no data" : ` · now ${figure(now[at].value)} (${now[at].as_of})`), now[at]?.crossed ? [" ", h("span", { class: "badge" }, "crossed now"), " "] : "",
    h("button", { type: "button", class: "plain", "aria-label": `Remove limit ${at + 1}, ${r.id}`, onclick: () => save(rules.filter((_, i) => i !== at)) }, "Remove")))
    : [h("div", { class: "empty" }, "No limits set.")]));
  const id = h("input", { "aria-label": "Stock", placeholder: "NSE:TCS or INFY", required: true, value: handed(arg) });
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

// Oldest first, as written. The chance is in percent, as it was typed.
const journalRows = (entries) => [["number", "written", "decision", "expectation", "sessions", "chance_percent", "result"],
  ...[...entries].sort((a, b) => a.number - b.number).map((e) => [e.number, e.written, e.decision, e.expectation, e.sessions,
    e.chance == null ? "" : Math.round(e.chance * 100), e.came_true == null ? (e.due ? "ready to mark" : "open") : e.came_true ? "came true" : "did not come true"])];

export async function journal(arg) {
  let d = await get("/api/journal");
  const list = h("div", { class: "list" }), top = h("div"), said = h("p", { class: "dim", role: "status" });
  const csv = h("p", {}, h("button", { type: "button", onclick: () => download("decision-journal.csv", journalRows(d.entries),
    csvHead("Your decision journal, kept on this computer", new Date().toLocaleDateString("en-CA"))) }, "Download as CSV"));
  const send = async (path, body, done) => {
    const res = await post(path, body);
    if (!res?.ok) { said.textContent = await why(res); return false; }
    d = await res.json();
    said.textContent = done;
    draw();
    return true;
  };
  const entry = (e) => h("div", { class: "filing" }, h("strong", {}, `${e.number}. ${e.written}`), " ",
    h("span", { class: "badge" }, e.came_true == null ? (e.due ? "Ready to mark" : `Look after ${e.sessions} sessions`) : e.came_true ? "Came true" : "Did not come true"),
    h("p", {}, `Did: ${e.decision}`), h("p", {}, `Expected: ${e.expectation}`, e.chance == null ? "" : ` (your chance ${pct(e.chance, 0)})`),
    e.due && e.came_true == null ? h("p", {}, [["It came true", true], ["It did not", false]].map(([label, v]) => [h("button", { type: "button", "aria-label": `${label}: entry ${e.number}`,
      onclick: () => send("/api/journal/mark", { number: e.number, came_true: v }, `Entry ${e.number} marked.`) }, label), " "])) : "");
  const draw = () => {
    const s = d.score;
    csv.hidden = !d.entries.length;
    // Calibration: stated against observed, by bucket. Below 20 marked entries only the count is shown.
    top.replaceChildren(...(!s?.marked ? [] : s.too_few ? [h("p", { class: "dim" }, `${s.marked} marked. Figures appear at 20.`)]
      : [h("div", { class: "grid" }, stat("Came true", pct(s.share_true, 0), `${s.marked} marked`),
        stat("Brier score", s.brier == null ? "–" : s.brier.toFixed(3), `over ${s.with_chance} with a chance; 0 is perfect, always 50% gives 0.250`)),
      s.buckets.length ? h("div", { class: "list" }, s.buckets.map((b) => h("div", { class: "filing" }, h("strong", {}, `You said ${b.said}`),
        ` · ${b.n} entries · average stated ${pct(b.mean_chance, 0)} · came true ${pct(b.came_true, 0)}`))) : ""]));
    list.replaceChildren(...(d.entries.length ? d.entries.map(entry) : [h("div", { class: "empty" }, "Nothing written yet.")]));
  };
  const field = (label, control) => h("label", { style: "display:flex;flex-direction:column;flex:1 1 260px;min-width:0" }, label, control);
  const decision = h("input", { required: true, maxlength: 500, value: handed(arg) && `${handed(arg)}: ` }), expectation = h("input", { required: true, maxlength: 500 });
  const sessions = h("input", { type: "number", min: 1, max: 750, value: 20, required: true }), chance = h("input", { type: "number", min: 0, max: 100, placeholder: "optional" });
  const form = h("form", { class: "controls", onsubmit: async (e) => { e.preventDefault();
    const body = { decision: decision.value, expectation: expectation.value, sessions: Number(sessions.value), chance: chance.value === "" ? null : Number(chance.value) };
    if (await send("/api/journal", body, "Written. It cannot be edited.")) { decision.value = ""; expectation.value = ""; chance.value = ""; } } },
    field("What you decided", decision), field("What you expect", expectation), field("Look after (sessions)", sessions), field("Your chance it comes true (%)", chance),
    h("button", { class: "primary" }, "Write it down"));
  draw();
  return [back(), ...header("Decision journal", "Write what you decided and what you expect. Entries cannot be edited; you mark each one yourself when its time has passed. Kept only on this computer."),
    d.problem ? card(`${d.problem}. Nothing can be added until the file is restored from a backup.`) : [form, said, top, csv, list]].flat();
}
