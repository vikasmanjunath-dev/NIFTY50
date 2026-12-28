// Quant Lens panels on the stock page (T-233). Every value carries its class, sample size and date. Text goes in with textContent (ui.js h).
import { pct, h, download, csvHead } from "./ui.js";
import { trackRecord } from "./explain.js";

const signedPct = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${pct(Math.abs(v))}`;
const rupeesCrore = (v) => `₹${Math.round(v / 1e7).toLocaleString("en-IN")} cr`;
const SIGNED = /^(return_|from_|vs_|drawdown|max_drawdown|worst_)/;
export const show = (key, v) => (v == null ? "–" : key === "traded_value" ? rupeesCrore(v) : key === "relative_volume" ? `${v.toFixed(2)}×` : SIGNED.test(key) ? signedPct(v) : pct(v));

const PANELS = [["move", "How much it moves"], ["loss", "Past losses"], ["trend", "Trend and position"], ["activity", "Trading activity"]];
const COMPANY = [["pe", "Price to earnings", (v) => v.toFixed(1)], ["dividend_yield", "Dividend yield, past year", pct], ["margin", "Profit margin, latest quarter", pct],
  ["revenue_yoy", "Revenue on a year earlier", signedPct], ["profit_yoy", "Profit on a year earlier", signedPct]];

const value = (key, label, kind, shown, basis, says, not, record = trackRecord(key)) => h("div", { class: "card stat" }, h("small", {}, label), h("b", {}, shown),
  h("small", {}, `${kind} · ${basis}`), h("details", {}, h("summary", {}, "What this means"), h("small", {}, `${says} ${not}`), h("small", { class: "dim" }, ` Record: ${record}`)));

export function quantSection(q, measures) {
  if (!q) return "";
  const out = [h("h2", {}, "Numbers on this stock")];
  const loss = [["var95_1d", 1], ["var95_5d", 5]].filter(([k]) => q[k]);
  if (loss.length || q.beta) {
    out.push(h("div", { class: "grid" },
      loss.map(([k, days]) => value(k, `Loss passed 1 time in 20, ${days} day${days > 1 ? "s" : ""}`, "FORECAST", pct(q[k].loss), `${(q[k].method ? q[k].method === "historical_250" : days > 1) ? "last 250 sessions" : "recent sessions weighted most"}, to ${q.as_of}`,
        "A fall larger than this has been expected about once in twenty such periods.", "It is not the most that can be lost.",
        q[k].past_breach_rate == null ? undefined : `Held-back test on Nifty 500 stocks of this size: passed ${pct(q[k].past_breach_rate)} of the time against 5% aimed.`)),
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
export const quantMix500 = (held) => fetch("/api/quant/mix500", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ holdings: Object.fromEntries(held) }) }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
export function mix500Section(m) {
  if (!m?.used?.length) return "";
  const basis = `${inr(m.amount)} in ${m.used.length} stocks, prices to ${m.as_of}`;
  return [h("h2", {}, "Whole mix, including stocks outside the Nifty 50"),
    h("p", { class: "dim" }, `From past price swings only, so it differs from the Nifty 50 model figures. In the 2025 check, falls past the 1-in-20 line came ${pct(m.breach_rate, 1)} of the time against 5% aimed for. It is not yet tested on held-back data and used today's index members, which is likely to flatter it.`),
    h("div", { class: "grid" },
      value("mix500_swing", `Typical ${m.horizon_days}-day swing`, "FORECAST", `±${inr(m.typical_move_rupees)}`, `${pct(m.typical_move)} of ${basis}`,
        "One standard deviation of the mix over five sessions.", "Moves can be far larger."),
      value("mix500_loss", `Loss passed 1 time in 20, ${m.horizon_days} days`, "FORECAST", `−${inr(m.loss_95_rupees)}`, `${pct(m.loss_95)} of ${basis}`,
        "A fall larger than this has been expected about once in twenty such weeks.", "It is not the most that can be lost.")),
    m.left_out.length ? h("p", { class: "dim" }, `Not included, for lack of price history: ${m.left_out.join(", ")}.`) : ""];
}
export const quantMix = (held) => fetch("/api/quant/mix", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ holdings: Object.fromEntries(held) }) }).then((r) => (r.ok ? r.json() : null)).catch(() => null);

// What changed since the last saved forecast (T-280).
export const quantChanges = (held) => fetch("/api/quant/changes", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ holdings: Object.fromEntries(held) }) }).then((r) => (r.ok ? r.json() : null)).catch(() => null);

export function changesSection(c, name) {
  if (!c?.covers) return "";
  const t = c.thresholds, say = {
    mix: (x) => [`Your mix ${x.move > 0 ? "rose" : "fell"} ${pct(Math.abs(x.move))}`, `${inr(x.rupees)} at today's amounts`],
    move: (x) => [`${name(x.id)} ${x.move > 0 ? "rose" : "fell"} ${pct(Math.abs(x.move))}`, `its usual day is ${pct(x.usual)}; ${inr(x.rupees)}`],
    forecast: (x) => [`${name(x.id)} is now expected to swing ${x.after > x.before ? "more" : "less"}`, `5-day forecast ${pct(x.before)} to ${pct(x.after)} a year`],
  };
  return [h("h2", {}, `What changed on ${c.as_of}`), h("div", { class: "list" }, c.items.length ? c.items.map((x) => {
    const [what, detail] = say[x.kind](x);
    return h("div", { class: "filing" }, h("strong", {}, what), ` · ${detail}`);
  }) : h("div", { class: "filing" }, "Nothing passed the thresholds below.")),
  c.covers < 0.999 ? h("p", { class: "dim" }, `This covers ${pct(c.covers, 0)} of your money; the rest has no figures here.`) : "",
  h("p", { class: "dim" }, `Listed: a stock's day ${t.move_times_usual} times its usual move, the mix moving ${pct(t.mix_move, 0)}, or a forecast ${pct(t.forecast_shift, 0)} different from ${c.compared_with || "an earlier day (none is saved yet)"}.`)];
}

const inr = (v) => `₹${Math.round(Math.abs(v)).toLocaleString("en-IN")}`;

export function mixSection(m, name) {
  if (!m?.used?.length) return "";
  const basis = `from ${m.as_of}`;
  return [h("h2", {}, "Numbers on this mix"), h("div", { class: "grid" },
    value("mix_swing", `Typical ${m.horizon_days}-day swing, level-corrected`, "FORECAST", `±${inr(m.typical_move_rupees)}`, `${pct(m.typical_move)} of ${inr(m.amount)}, ${basis}`,
      "One standard deviation of the mix over five sessions, raised to match past outcomes. The uncorrected figure ran about a fifth low in testing.", "Moves can be far larger."),
    m.loss_95 ? value("mix_loss", `Loss passed 1 time in 20, ${m.horizon_days} days`, "FORECAST", `−${inr(m.loss_95.rupees)}`, `${pct(m.loss_95.loss)} of ${inr(m.amount)}, ${basis}`,
      "A fall larger than this has been expected about once in twenty such weeks.", "It is not the most that can be lost.") : "",
    value("effective_bets", "Effective number of bets", "ESTIMATE", m.effective_bets.toFixed(1), `${m.used.length} holdings, ${basis}`,
      "How many equal, independent holdings would spread risk as these do.", "A higher number is not a safer mix in a market-wide fall."),
    m.shocks.map((s) => value("shock", `If the Nifty fell ${pct(-s.index_move, 0)}`, "ESTIMATE", `−${inr(s.rupees)}`, `from each holding's beta, ${basis}`,
      "What this mix would tend to lose alongside such a fall.", "A real fall can differ widely, holding by holding."))),
  !m.shocks.length && m.beta_covers <= 0.99 ? h("p", { class: "dim" }, `No market-fall figures: beta is known for only ${pct(m.beta_covers, 0)} of this money.`) : "",
  m.overlap ? [h("h3", {}, "Hidden overlap"), h("div", { class: "grid" },
    value("overlap", "Ordinary days: two holdings both fell", "FACT", pct(m.overlap.calm, 0), `of ${m.overlap.calm_days} days, averaged over pairs`,
      "Unrelated stocks would do this about a quarter of the time.", "It counts falls, not their size."),
    value("overlap", "Market's worst tenth of days: both fell", "FACT", pct(m.overlap.stress, 0), `of ${m.overlap.stress_days} days, averaged over pairs`,
      "Whether spreading money still helped when the market fell hard.", "A later fall can behave differently."))] : "",
  Object.keys(m.sector_shocks || {}).length ? [h("h3", {}, "If one sector fell 5% in a day"), h("div", { class: "grid" }, Object.entries(m.sector_shocks).map(([s, x]) =>
    value("sector_shock", s, "ESTIMATE", `${x.rupees < 0 ? "−" : "+"}${inr(x.rupees)}`, `${signedPct(x.move)}; 9 in 10 between ${signedPct(x.low)} and ${signedPct(x.high)}, past year`,
      "What your mix has tended to do when that sector moved.", "It describes co-movement, not cause.")))] : "",
  m.day ? [h("h3", {}, `Why the mix moved on ${m.as_of}`), h("div", { class: "grid" },
    [["total", "The whole move"], ["market", "Came with the market"], ["sector", "Came with the sectors"], ["own", "The stocks' own"]].map(([k, label]) =>
      value("day_parts", label, "ESTIMATE", `${m.day.rupees[k] < 0 ? "−" : "+"}${inr(m.day.rupees[k])}`, `${signedPct(m.day[k])}, at today's amounts, ${pct(m.day.covers, 0)} of the mix`,
        "Market is beta times the index move; sector is what peers did beyond that; the rest is the stock's own.", "It splits the move by arithmetic. It does not say what caused it.")))] : "",
  m.replays?.length ? [h("h3", {}, "The same mix in past falls"), h("div", { class: "grid" }, m.replays.map((r) => value("replay", r.label, "FACT",
    `${r.rupees < 0 ? "−" : "+"}${inr(r.rupees)}`, `${signedPct(r.move)} on the ${pct(r.covers, 0)} of money that traded then`,
    "Today's amounts moved by each stock's price change over that period.", r.without.length ? `Not trading then: ${r.without.map(name).join(", ")}.` : "A later fall can be worse.")))] : "",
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

// Every stock side by side (T-235). Name order until the reader chooses a column; missing values stay at the bottom.
export const sortRows = (rows, column, down) => [...rows].sort((a, b) => {
  if (column < 0) return a.symbol.localeCompare(b.symbol) * (down ? -1 : 1);
  const [x, y] = [a.values[column], b.values[column]];
  return x == null || y == null ? (x == null) - (y == null) : (x - y) * (down ? -1 : 1);
});
const cell = (key, v) => (v == null ? "–" : key === "beta" ? v.toFixed(2) : key === "pe" ? v.toFixed(1) : SIGNED.test(key) ? signedPct(v) : pct(v));
export const screenRows = (t, rows) => [["stock", ...t.columns.map((c) => c.key), "as_of"], ...rows.map((r) => [r.symbol, ...r.values, t.as_of])];

export function screenSection(t) {
  if (!t?.rows?.length) return "";
  let column = -1, down = false;
  const body = h("tbody", {}), head = h("tr", {});
  const draw = () => {
    const rows = sortRows(t.rows, column, down);
    body.replaceChildren(...rows.map((r) => h("tr", {}, h("th", { scope: "row" }, h("a", { href: `#/stock/${encodeURIComponent(r.id)}` }, r.symbol)),
      r.values.map((v, i) => h("td", {}, cell(t.columns[i].key, v))))));
    head.replaceChildren(...[{ label: "Stock" }, ...t.columns].map((c, i) => h("th", { scope: "col", "aria-sort": i - 1 === column ? (down ? "descending" : "ascending") : "none" },
      h("button", { type: "button", class: "plain", onclick: () => { down = column === i - 1 ? !down : false; column = i - 1; draw(); } }, c.label),
      c.kind ? h("small", { class: "dim" }, ` ${c.kind}`) : "")));
  };
  draw();
  return [h("h2", {}, "All stocks side by side"), h("p", { class: "dim" }, `As of ${t.as_of}. In name order until you choose a column. Not a ranking of what to buy or sell.`),
    h("p", {}, h("button", { type: "button", onclick: () => download(`stocks-${t.as_of}.csv`, screenRows(t, sortRows(t.rows, column, down)), csvHead("Measured figures from NSE prices and filings", t.as_of)) }, "Table as CSV")),
    h("div", { class: "card" }, h("table", {}, h("thead", {}, head), body))];
}

// What buying and selling costs (T-275). The arithmetic is the server's; the table date is shown with it.
export function chargesSection() {
  const field = (label, value) => h("input", { type: "number", min: "0", step: "any", value, "aria-label": label, placeholder: label });
  const amount = field("Rupees per trade", "100000"), trips = field("Times a year", "4");
  const out = h("div", { role: "status" });
  let latest = 0;
  const update = async () => {
    const mine = ++latest;
    const c = await fetch(`/api/quant/charges?amount=${Number(amount.value)}&round_trips=${Number(trips.value)}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (mine !== latest) return;
    out.replaceChildren(...(c ? [h("p", {}, `Buying and later selling costs about ₹${c.total.toLocaleString("en-IN")} each time, ₹${c.per_year.toLocaleString("en-IN")} a year (${pct(c.share_of_amount, 2)} of the amount).`),
      h("details", {}, h("summary", {}, "Each charge"), Object.entries(c.lines).map(([k, v]) => h("div", { class: "dim" }, `${k}: ₹${v}`))),
      h("p", { class: "dim" }, `Rates as read on ${c.as_of}: ${c.source}. Spread, price impact and tax on gains are not included.`)]
      : [h("p", {}, "Enter a positive amount and a number of times a year.")]));
  };
  for (const el of [amount, trips]) el.addEventListener("input", update);
  update();
  return [h("h2", {}, "What trading this costs"), h("div", { class: "card" },
    h("div", { class: "controls" }, h("label", {}, "Amount ₹ ", amount), h("label", {}, "Times a year ", trips)), out)];
}

// Try a change without making it (T-272): rupees to add, or negative to take out, of up to two stocks.
export function whatIfSection(held, symbols) {
  if (!held.length) return "";
  const names = [...symbols].sort((a, b) => a[1].localeCompare(b[1]));
  const row = (i) => [h("select", { "aria-label": `Stock ${i}` }, names.map(([id, s]) => h("option", { value: id }, s))),
    h("input", { type: "number", step: "any", "aria-label": `Rupees to add or take out ${i}`, placeholder: i === 1 ? "Add ₹ (− to take out)" : "Second change (optional)" })];
  const rows = [row(1), row(2)], out = h("div", { role: "status" });
  const figures = [["amount", "Money", inr], ["typical_move_rupees", "Typical 5-day swing", inr], ["loss_95_rupees", "Loss passed 1 time in 20", (v) => (v == null ? "–" : inr(v))], ["effective_bets", "Effective bets", (v) => v.toFixed(1)]];
  const run = async (e) => {
    e.preventDefault();
    const changes = {};
    for (const [pick, amount] of rows) if (Number(amount.value)) changes[pick.value] = (changes[pick.value] || 0) + Number(amount.value);
    const res = Object.keys(changes).length ? await fetch("/api/quant/whatif", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ holdings: Object.fromEntries(held), changes }) }).catch(() => null) : null;
    const d = res?.ok ? await res.json() : null;
    const diff = (k, show) => { const a = d.before[k], b = d.after[k];
      if (a == null || b == null) return "–";
      const size = show(Math.abs(b - a));      // no sign on a difference that prints as zero
      return `${size === show(0) ? "" : b > a ? "+" : "−"}${size}`; };
    out.replaceChildren(...(d?.before && d.after ? [h("div", { tabindex: "0", role: "region", "aria-label": "Now and proposed", style: "overflow-x:auto" }, h("table", { style: "width:100%;font-size:0.8em;overflow-wrap:anywhere" },
      h("thead", {}, h("tr", {}, ["Measure", "Now", "Proposed", "Difference"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, figures.map(([k, label, show]) => h("tr", {}, h("th", { scope: "row" }, label), h("td", {}, show(d.before[k])), h("td", {}, show(d.after[k])), h("td", {}, diff(k, show))))))),
      d.after.left_out?.length ? h("p", { class: "dim" }, `Not included, for lack of data: ${d.after.left_out.map((id) => symbols.get(id) || id).join(", ")}.`) : ""]
      : [h("p", {}, "Enter an amount that leaves something in the mix.")]));
  };
  return [h("h3", {}, "Try a change"), h("form", { class: "card", onsubmit: run }, rows.map((r) => h("div", { class: "controls" }, r)),
    h("button", { class: "primary" }, "Compare"), out, h("p", { class: "dim" }, "Arithmetic on your amounts. Nothing is changed or saved."))];
}

// The Nifty 500 names (T-304): the same panels from price returns. Without --quant these routes are absent and nothing is shown.
const getJson = (url) => fetch(url, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
const TAP = "min-height:44px;min-width:44px";
const SIZE = { large: "Large", mid: "Mid", small: "Small" };
const flagWords = (flags) => (flags?.length ? flags.join(", ") : "");

export function quant500Screen() {
  const q = { segment: "", sort: "symbol", down: false, page: 0 };
  const box = h("div", {}), body = h("tbody", {}), head = h("tr", {}), count = h("p", { class: "dim", role: "status" }), note = h("p", { class: "dim" });
  let latest = 0, pages = 1;
  const params = () => new URLSearchParams({ segment: q.segment, sort: q.sort, down: q.down, page: q.page });
  const previous = h("button", { type: "button", style: TAP, onclick: () => { q.page--; draw(); } }, "Previous");
  const next = h("button", { type: "button", style: TAP, onclick: () => { q.page++; draw(); } }, "Next");
  async function draw() {
    const mine = ++latest;
    const d = await getJson(`/api/quant/500?${params()}`);
    if (mine !== latest) return;
    if (!d) { if (box.childElementCount) count.textContent = "The figures are not available right now."; return; }
    if (!box.childElementCount) box.append(...parts);
    pages = Math.max(1, Math.ceil(d.total / d.page_size));
    note.textContent = `As of ${d.as_of}. ${d.basis}. Loss figures are the size passed about 1 time in 20; a flag means they may understate what can happen. Not a ranking of what to buy or sell.`;
    count.textContent = `${d.total} stocks · page ${d.page + 1} of ${pages}`;
    previous.disabled = d.page === 0; next.disabled = d.page + 1 >= pages;
    const at = head.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    head.replaceChildren(...[{ key: "symbol", label: "Stock" }, ...d.columns].map((c) => h("th", { scope: "col", "aria-sort": c.key === q.sort ? (q.down ? "descending" : "ascending") : "none" },
      h("button", { type: "button", class: "plain", "data-key": c.key, onclick: () => { q.down = q.sort === c.key ? !q.down : false; q.sort = c.key; q.page = 0; draw(); } }, c.label),
      c.kind ? h("small", { class: "dim" }, ` ${c.kind}`) : "")), h("th", { scope: "col" }, "Flags"));
    if (at) head.querySelector(`[data-key="${at}"]`)?.focus();
    body.replaceChildren(...d.rows.map((r) => h("tr", {}, h("th", { scope: "row" }, h("a", { href: `#/m500/${encodeURIComponent(r.symbol)}` }, r.symbol)),
      r.values.map((v, i) => h("td", {}, cell(d.columns[i].key, v))), h("td", {}, flagWords(r.flags)))));
  }
  const size = h("select", { style: TAP, "aria-label": "Size for the figures table", onchange: (e) => { q.segment = e.target.value; q.page = 0; draw(); } },
    [["", "All sizes"], ...Object.entries(SIZE)].map(([v, t]) => h("option", { value: v }, t)));
  const csv = h("button", { type: "button", style: TAP, onclick: async () => {
    const res = await fetch(`/api/quant/500.csv?${params()}`).catch(() => null);
    if (!res?.ok) { count.textContent = "The export is not available right now."; return; }
    const a = document.createElement("a"); // the server already quotes every cell
    a.href = URL.createObjectURL(new Blob(["\ufeff" + await res.text()], { type: "text/csv" }));
    a.download = "nifty500-figures.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  } }, "Figures as CSV");
  const parts = [h("h2", {}, "Numbers on all 500 stocks"), note, h("p", { class: "controls" }, size, csv), count,
    h("div", { class: "card" }, h("table", {}, h("thead", {}, head), body)), h("p", { class: "links" }, previous, next)];
  draw();
  return box;
}

// How rare the latest move and volume are against the name's own earlier sessions (T-305).
function unusualCard(u, asOf) {
  if (!u) return "";
  return [h("h2", {}, "How unusual was the latest day"), h("div", { class: "card" },
    h("p", {}, `The move of ${signedPct(u.move)} was larger in size than ${pct(u.move_pct, 0)} of this stock's previous ${u.n} sessions, and than ${pct(u.move_rank, 0)} of the other index stocks' moves that day.`),
    u.volume_pct == null ? "" : h("p", {}, `Volume was higher than on ${pct(u.volume_pct, 0)} of those sessions.`),
    h("p", { class: "dim" }, `As of ${asOf}. It says how rare the day was, not what happens next.`))];
}

export function quant500Stock(symbol) {
  const box = h("div", {});
  Promise.all([getJson(`/api/quant/500/${encodeURIComponent(symbol)}`), getJson("/api/quant/measures")]).then(([d, m]) => {
    if (!d || !m) return;
    const flags = d.limits?.flags || [];
    box.append(...[
      flags.length ? h("div", { class: "card notice", role: "note" }, `This stock ${flags.join(" and is ")}: ${pct(d.limits.limit_day_share)} of the last ${d.limits.sessions} sessions closed at a limit, and a usual day trades ₹${d.limits.traded_value_crore} crore. Loss figures may understate what can happen.`) : "",
      unusualCard(d.unusual, d.as_of),
      quantSection(d, m.measures),
      d.var95_1d || d.var95_5d ? "" : h("p", { class: "dim" }, "No loss figure is shown for this stock."),
      h("p", { class: "dim" }, `${d.basis}.${d.history_from ? ` History is read from ${d.history_from}, after a day with an unreliable price.` : ""}`)].flat(Infinity).filter(Boolean));
  });
  return box;
}
