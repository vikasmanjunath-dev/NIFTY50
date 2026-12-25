// Quant Lens panels on the stock page (T-233). Every value carries its class, sample size and date. Text goes in with textContent (ui.js h).
import { pct, h } from "./ui.js";
import { trackRecord } from "./explain.js";

const signedPct = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${pct(Math.abs(v))}`;
const rupeesCrore = (v) => `₹${Math.round(v / 1e7).toLocaleString("en-IN")} cr`;
const SIGNED = /^(return_|from_|vs_|drawdown|max_drawdown|worst_)/;
export const show = (key, v) => (v == null ? "–" : key === "traded_value" ? rupeesCrore(v) : key === "relative_volume" ? `${v.toFixed(2)}×` : SIGNED.test(key) ? signedPct(v) : pct(v));

const PANELS = [["move", "How much it moves"], ["loss", "Past losses"], ["trend", "Trend and position"], ["activity", "Trading activity"]];
const COMPANY = [["pe", "Price to earnings", (v) => v.toFixed(1)], ["dividend_yield", "Dividend yield, past year", pct], ["margin", "Profit margin, latest quarter", pct],
  ["revenue_yoy", "Revenue on a year earlier", signedPct], ["profit_yoy", "Profit on a year earlier", signedPct]];

const value = (key, label, kind, shown, basis, says, not) => h("div", { class: "card stat" }, h("small", {}, label), h("b", {}, shown),
  h("small", {}, `${kind} · ${basis}`), h("details", {}, h("summary", {}, "What this means"), h("small", {}, `${says} ${not}`), h("small", { class: "dim" }, ` Record: ${trackRecord(key)}`)));

export function quantSection(q, measures) {
  if (!q) return "";
  const out = [h("h2", {}, "Numbers on this stock")];
  const loss = [["var95_1d", 1], ["var95_5d", 5]].filter(([k]) => q[k]);
  if (loss.length || q.beta) {
    out.push(h("div", { class: "grid" },
      loss.map(([k, days]) => value(k, `Loss passed 1 time in 20, ${days} day${days > 1 ? "s" : ""}`, "FORECAST", pct(q[k].loss), `${days > 1 ? "last 250 sessions" : "recent sessions weighted most"}, to ${q.as_of}`,
        "A fall larger than this has been expected about once in twenty such periods.", "It is not the most that can be lost.")),
      q.beta ? value("beta", "Beta against the Nifty", "ESTIMATE", q.beta.value.toFixed(2), `1 year to ${q.as_of}, pulled toward 1`,
        "How far this stock has tended to move when the index moved 1%.", "It does not say what the index will do.") : ""));
  }
  for (const [panel, title] of PANELS) {
    const cells = measures.filter((m) => m.panel === panel && q.facts?.[m.key]?.value != null).map((m) => {
      const f = q.facts[m.key];
      return value(m.key, m.label, m.kind, show(m.key, f.value), f.date ? `on ${f.date}` : `${f.n} sessions to ${f.as_of}`, m.says, m.does_not_say);
    });
    if (cells.length) out.push(h("h3", {}, title), h("div", { class: "grid" }, cells));
  }
  const company = COMPANY.filter(([k]) => q.company?.[k] != null || q.company_missing?.[k]);
  if (company.length) out.push(h("h3", {}, "Company"), h("div", { class: "grid" }, company.map(([k, label, format]) =>
    (q.company[k] != null ? value(k, label, "FACT", format(q.company[k]), `filed results, ${q.as_of}`, "From filed quarters and NSE's list of dividends, bonuses and splits.", "It does not say whether the price is fair.")
      : h("div", { class: "card stat" }, h("small", {}, label), h("b", {}, "–"), h("small", {}, `not shown: ${q.company_missing[k]}`))))));
  const events = Object.entries(q.events || {});
  if (events.length) out.push(h("h3", {}, "Around past events"), h("div", { class: "grid" }, events.map(([kind, e]) => (e.reason
    ? h("div", { class: "card stat" }, h("small", {}, `Around ${kind}`), h("b", {}, "–"), h("small", {}, `not shown: ${e.reason}`))
    : value("event_move", `Around ${kind}`, "FACT", `±${pct(e.median)}`, `${e.n} events; middle move likely ${pct(e.low)} to ${pct(e.high)}; any two days ±${pct(e.usual)}`,
      "The middle size of the two-day move at these events.", "It does not say which way, or how large the next one will be.")))));
  out.push(h("p", { class: "dim" }, "Descriptions and measured estimates, not advice."));
  return out;
}

// Mix panel (T-234). Holdings go to this computer's server in the request body.
export const quantMix = (held) => fetch("/api/quant/mix", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ holdings: Object.fromEntries(held) }) }).then((r) => (r.ok ? r.json() : null)).catch(() => null);

const inr = (v) => `₹${Math.round(Math.abs(v)).toLocaleString("en-IN")}`;

export function mixSection(m, name) {
  if (!m?.used?.length) return "";
  const basis = `from ${m.as_of}`;
  return [h("h2", {}, "Numbers on this mix"), h("div", { class: "grid" },
    value("mix_swing", `Typical ${m.horizon_days}-day swing, level-corrected`, "FORECAST", `±${inr(m.typical_move_rupees)}`, `${pct(m.typical_move)} of ${inr(m.amount)}, ${basis}`,
      "One standard deviation of the mix over five sessions, raised to match past outcomes. The uncorrected figure ran about a fifth low in testing.", "Moves can be far larger."),
    value("effective_bets", "Effective number of bets", "ESTIMATE", m.effective_bets.toFixed(1), `${m.used.length} holdings, ${basis}`,
      "How many equal, independent holdings would spread risk as these do.", "A higher number is not a safer mix in a market-wide fall."),
    m.shocks.map((s) => value("shock", `If the Nifty fell ${pct(-s.index_move, 0)}`, "ESTIMATE", `−${inr(s.rupees)}`, `from each holding's beta, ${basis}`,
      "What this mix would tend to lose alongside such a fall.", "A real fall can differ widely, holding by holding."))),
  h("h3", {}, "By sector"), h("div", { class: "list" }, Object.entries(m.sector_weights).map(([s, w]) => h("div", { class: "filing" }, h("strong", {}, s), ` · ${pct(w, 0)} of money`))),
  m.left_out.length ? h("p", { class: "dim" }, `Not included, for lack of data: ${m.left_out.map(name).join(", ")}.`) : "",
  h("p", { class: "dim" }, "Descriptions and measured estimates, not advice.")];
}

// Scoreboard of claims on forecasts saved in time (T-257). "Not yet" is shown as such, never as a pass.
const STATE = { kept: ["Held", "OK"], broken: ["Did not hold", "STALE"], not_yet: ["Too early to say", ""] };
export function promiseSection(p) {
  if (!p?.claims?.length) return "";
  return [h("h2", {}, "What it claimed, and whether it held"), h("div", { class: "list" }, p.claims.map((c) => h("div", { class: "filing" },
    h("strong", {}, c.claim), " ", h("span", { class: `badge ${STATE[c.state][1]}` }, STATE[c.state][0]),
    h("p", { class: "dim" }, c.state === "not_yet" ? `${c.n_dates} of ${c.dates_needed} saved dates needed`
      : `observed ${c.observed} against ${c.promised} promised, 90% interval ${c.low} to ${c.high}, ${c.n_dates} dates`)))),
  h("p", { class: "dim" }, `Forecasts saved before the outcome only. As of ${p.as_of}.`)];
}
