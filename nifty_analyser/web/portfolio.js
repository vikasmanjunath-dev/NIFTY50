// The portfolio workbench (T-277): holdings, their risk, and trying a change. Holdings stay in this browser.
import { pct, h, card, stat, header, meter, download, storedList, csvHead, reach, readJson } from "./ui.js";
import { quantMix, quantMix500, mix500Section, mixSection, whatIfSection, quantChanges, changesSection } from "./quant.js";

// They are sent only to this local server to compute risk.
// KR9.3, holdout: this method's standardised 5-day moves were 1.23 against 1.00, so say so wherever its figure is shown.
export const swingNote = (horizon) => (horizon === 5 ? "; in testing this method ran about a fifth low" : "");

export const holdings = new Map(storedList("holdings").filter((x) => Array.isArray(x) && x[1] > 0 && x[1] < 1e12));
// Amounts go in the request body, never the address: addresses are written to the server's log.
async function portfolioRisk(held, horizon) {
  const res = await reach("/api/portfolio", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" },
    body: JSON.stringify({ holdings: held.map(([i, a]) => `${i}:${a}`).join(","), horizon: Number(horizon) }) });
  if (!res.ok) throw new Error(`The server returned ${res.status}.`);
  return readJson(res);
}
export const saveHoldings = () => { try { localStorage.setItem("holdings", JSON.stringify([...holdings])); } catch { /* this visit only */ } };
export const rupees = (v) => `${Math.round(v) < 0 ? "−" : ""}₹${Math.abs(Math.round(v)).toLocaleString("en-IN")}`;

// Lines like "INFY, 1,00,000" or "TCS 50000"; `bySymbol` maps SYMBOL -> id. Lines it cannot read are returned, not guessed.
function parseHoldings(text, bySymbol) {
  const found = new Map(), skipped = [], unclear = [];
  for (const line of text.split("\n").map((l) => l.trim()).filter(Boolean)) {
    // commas only where they group thousands (or lakhs): "INFY,10,1500" is a quantity and a price, not ₹1,01,500
    // "INFY,10,150" reads like symbol, quantity, price as much as like ₹10,150: refused, with the reason
    if (/^[^\s,;:]+,₹?\d+(,\d+)+(\.\d+)?$/.test(line)) { unclear.push(line); continue; }
    const m = line.match(/^([A-Za-z0-9&-]+)[\s,:;]+₹?\s*((?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d+)?)$/);
    const id = m && bySymbol.get(m[1].toUpperCase()), amount = m && Number(m[2].replaceAll(",", ""));
    if (id && amount > 0 && amount < 1e12) found.set(id, (found.get(id) || 0) + amount);
    else skipped.push(line);
  }
  return { found, skipped, unclear };
}

// Watched stocks not yet held, each at the same amount; existing holdings are never changed.
const fromWatchlist = (watched, held, known, amount) => [...watched].filter((id) => known.has(id) && !held.has(id)).map((id) => [id, amount]);

// Saved stocks a holdings file does not mention, likely sold. Only stocks the file reader can recognise (`known`) are named.
const notInFile = (held, inFile, known) => [...held.keys()].filter((id) => known.has(id) && !(id in inFile));

// Saved holdings this app has no figures for (a stock that left the index): said on the page, never dropped quietly.
function worstDays(days) {
  if (!days?.length) return [h("h2", {}, "Your mix on the market's worst stored days"), card("No index history is stored, so this cannot be shown.")];
  return [h("h2", {}, "Your mix on the market's worst stored days"),
    h("p", { class: "dim" }, `Today's amounts applied to the index's ${days.length} largest one-day falls in the stored history. It says what happened then, not what will.`),
    h("div", { class: "list" }, days.map((x) => h("div", { class: "filing" }, h("strong", {}, x.date), ` · index ${pct(x.index_move)} · your mix `,
      h("b", {}, x.rupees == null ? "no prices" : `${x.rupees < 0 ? "−" : "+"}${rupees(Math.abs(x.rupees))}`),
      h("span", { class: "dim" }, x.missing.length ? ` on ${rupees(x.covered)} covered; no price that day: ${x.missing.join(", ")}` : ` on ${rupees(x.covered)}`))))];
}

// Money by sector, largest first, and the biggest single holding. A stock with no sector on file is shown as such.
function weights(held, sectorOf) {
  const total = held.reduce((s, [, v]) => s + v, 0), by = new Map();
  for (const [id, v] of held) { const name = sectorOf.get(id) || "Sector not known"; by.set(name, (by.get(name) || 0) + v); }
  const top = held.reduce((a, b) => (b[1] > a[1] ? b : a), held[0]);
  return { sectors: [...by].sort((a, b) => b[1] - a[1]).map(([name, v]) => [name, v, v / total]), top: top && [top[0], top[1] / total] };
}

const usualTrading = (held) => fetch("/api/holdings/usual-trading", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" },
  body: JSON.stringify({ holdings: Object.fromEntries(held) }) }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
function tradingSection(u) {
  if (!u?.rows.length) return [];
  return [h("h2", {}, "Days of usual trading"), h("p", { class: "dim" }, "Your amount beside what normally changes hands in a day (median of the stored sessions). It is not a promise you can sell that much at any price or time."),
    h("div", { class: "card" }, h("table", {}, h("thead", {}, h("tr", {}, ["Stock", "Of a usual day", "Sessions"].map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", {}, u.rows.map((r) => h("tr", {}, [r.symbol, usualShare(r.share), `${r.sessions} to ${r.to}`].map((c) => h("td", {}, c)))))))];
}
const usualShare = (share) => (share < 0.0001 ? "under 0.01%" : pct(share, 2));

function uncovered(held, symbols) {
  const gone = [...held.keys()].filter((id) => !symbols.has(id)).map((id) => id.split(":").pop());
  return gone.length ? `Not in the Nifty 50, so left out of the Nifty 50 figures on this page: ${gone.join(", ")}.` : "";
}

export async function portfolio({ get, state, notice, watch, oldName }) {
  const data = await get("/api/overview");
  const symbols = new Map(data.rows.map((r) => [r.id, r.symbol]));
  const sectorOf = new Map(data.rows.map((r) => [r.id, r.sector])), spread = h("div", {}), trading = h("div", {});
  let asked = 0;
  const rows = h("div", { class: "list" }), result = h("div", { "aria-live": "polite" }), lens = h("div", {}), news = h("div", {}), wide = h("div", {});
  let latest = 0;
  const analyse = async () => {
    const mine = ++latest;
    const held = [...holdings].filter(([id]) => symbols.has(id));
    lens.replaceChildren();
    news.replaceChildren();
    wide.replaceChildren();
    if (held.length < holdings.size) quantMix500([...holdings]).then((m) => { if (mine === latest) wide.replaceChildren(...[mix500Section(m)].flat(Infinity).filter(Boolean)); });
    if (!held.length) return result.replaceChildren(card("Add a stock and the amount you hold to see its risk."));
    quantChanges(held).then((c) => { if (mine === latest) news.replaceChildren(...[changesSection(c, (id) => symbols.get(id) || id)].flat(Infinity).filter(Boolean)); });
    quantMix(held).then((m) => { if (mine === latest) lens.replaceChildren(...[mixSection(m, (id) => symbols.get(id) || id), m?.used?.length ? whatIfSection(held, symbols) : ""].flat(Infinity).filter(Boolean)); });
    const d = await portfolioRisk(held, state.horizon);
    if (mine !== latest) return;
    if (d.status !== "OK") return result.replaceChildren(notice(d.status) || card("No forecast available."));
    result.replaceChildren(h("div", { class: "grid" },
      stat("Expected volatility (yearly)", pct(d.volatility), `usual for this mix: ${pct(d.usual_volatility)}`),
      stat(`Typical ${d.horizon}-day swing`, `±${rupees(d.typical_move)}`, `on ${rupees(d.total)}${swingNote(d.horizon)}`),
      stat("Rough 1-in-10 swing", `±${rupees(d.large_move)}`, d.large_move_held ? `held ${pct(d.large_move_held, 0)} of the time in a later-period check; extremes can be far larger` : "assumes a bell curve; real extremes can be larger"),
      stat("Diversification saves", pct(d.undiversified - d.volatility), "volatility, versus moving in lockstep")),
      h("p", {}, h("button", { type: "button", class: "primary", onclick: () => download(`portfolio-risk-${d.data_date}.csv`,
        [["symbol", "money_share", "risk_share", "volatility", "mix_without_it"], ...d.parts.map((p) => [p.symbol, p.weight, p.risk_share, p.volatility, p.without]),
          [], ["total_rupees", d.total], ["mix_volatility", d.volatility], ["typical_swing_rupees", d.typical_move], ["horizon_days", d.horizon]], csvHead("Model estimate from your amounts and NSE prices", d.data_date)) }, "Export CSV")),
      h("h2", {}, "Where the risk comes from"), h("div", { class: "list" }, d.parts.map((p) => h("div", { class: "row" },
        h("strong", {}, p.symbol), meter(Math.max(0, Math.min(1, p.risk_share))), h("span", {}, `${pct(p.weight, 0)} of money`),
        h("span", { class: "dim" }, `${pct(p.volatility)} volatility`,
          p.without != null ? ` · mix without it: ${pct(p.without)}` : "")))),
      ...(d.linked.length ? [h("h2", {}, "Moves together"), h("div", { class: "list" }, d.linked.map((x) => h("div", { class: "filing" },
        h("strong", {}, `${x.a} and ${x.b}`), ` · correlation ${x.correlation.toFixed(2)} over the past year`)))] : []),
      ...worstDays(d.worst_days));
  };
  const refresh = () => analyse().catch((err) => result.replaceChildren(card(err.message)));
  const change = (id, input) => {
    const v = Number(input.value);
    if (!(v > 0 && v < 1e12)) { input.value = holdings.get(id); return; }
    holdings.set(id, v); saveHoldings(); size([...holdings].filter(([i]) => symbols.has(i))); refresh();
  };
  const remove = (id, at) => {
    holdings.delete(id); saveHoldings(); draw();
    const left = rows.querySelectorAll("button");
    (left[Math.min(at, left.length - 1)] || pick).focus(); // the removed button is gone: keep the keyboard in the list
  };
  const omitted = h("p", { class: "dim" }), stale = h("div", { role: "status" });
  // What depends on the amounts, redone when one is changed.
  const size = (held) => {
    const w = weights(held, sectorOf);
    spread.replaceChildren(...(held.length ? [h("h2", {}, "How the money is spread"), h("p", { class: "dim" }, `Largest single holding: ${symbols.get(w.top[0])}, ${pct(w.top[1], 0)} of the money.`),
      h("div", { class: "card" }, h("table", {}, h("thead", {}, h("tr", {}, ["Sector", "Rupees", "Share"].map((c) => h("th", { scope: "col" }, c)))),
        h("tbody", {}, w.sectors.map(([name, v, share]) => h("tr", {}, [name, rupees(v), pct(share, 0)].map((c) => h("td", {}, c)))))))] : []));
    const turn = ++asked;
    trading.replaceChildren();
    if (held.length) usualTrading(held).then((u) => { if (turn === asked) trading.replaceChildren(...tradingSection(u)); });
  };
  const draw = () => {
    const held = [...holdings].filter(([id]) => symbols.has(id));
    jumps.hidden = !held.length;
    rows.replaceChildren(...held.map(([id, amount], at) => h("div", { class: "filing holding" },
      h("strong", {}, symbols.get(id)),
      h("input", { type: "number", min: "1", max: "999999999999", step: "any", value: amount, "aria-label": `Rupees in ${symbols.get(id)}`, onchange: (e) => change(id, e.target) }),
      h("button", { type: "button", class: "plain", "aria-label": `Remove ${symbols.get(id)}`, onclick: () => remove(id, at) }, "Remove"))));
    omitted.textContent = uncovered(holdings, symbols);
    stale.replaceChildren(); // any change to the list withdraws the offer made for the last file
    size(held);
    refresh();
  };
  // The page is long once the figures load: one button per part, found when pressed because they arrive later.
  const jumps = h("div", { class: "jumps noprint", role: "group", "aria-label": "Jump to a section" },
    [["Holdings", "Holdings"], ["Risk", "Where the risk"], ["This mix", "Numbers on this mix"], ["Past falls", "The same mix"], ["Try a change", "Try a change"]].map(([label, title]) =>
      h("button", { type: "button", onclick: (e) => {
        const head = [...e.target.closest("main").querySelectorAll("h2, h3")].find((x) => x.textContent.startsWith(title));
        if (!head) return;
        head.tabIndex = -1; head.scrollIntoView(); head.focus({ preventScroll: true });
      } }, label)));
  const pick = h("select", { "aria-label": "Stock" }, [...symbols].sort((a, b) => a[1].localeCompare(b[1])).map(([id, s]) => h("option", { value: id }, s)));
  const amount = h("input", { type: "number", min: "1", max: "999999999999", step: "any", placeholder: "Amount in ₹", "aria-label": "Amount in rupees", required: true });
  const form = h("form", { class: "controls", onsubmit: (e) => { e.preventDefault(); const v = Number(amount.value);
    if (v > 0 && v < 1e12) { holdings.set(pick.value, v); saveHoldings(); amount.value = ""; draw(); } } }, pick, amount, h("button", { class: "primary" }, "Add"));
  const seg = h("div", { class: "segmented", role: "group", "aria-label": "Horizon" }, ["5", "20"].map((n) =>
    h("button", { type: "button", "aria-pressed": state.horizon === n, onclick: (e) => { state.horizon = n;
      for (const b of seg.children) b.setAttribute("aria-pressed", b === e.target); refresh(); } }, `${n} days`)));
  const fill = h("button", { type: "button", onclick: () => {
    const added = fromWatchlist(watch, holdings, symbols, Number(amount.value) > 0 ? Number(amount.value) : 10000);
    for (const [id, value] of added) holdings.set(id, value);
    if (added.length) { saveHoldings(); draw(); }
    filled.textContent = added.length ? `${added.length} added at ${rupees(added[0][1])} each. Change any amount in the list below.` : "No watched stocks left to add.";
  } }, "Add my watchlist");
  const filled = h("p", { class: "dim", role: "status" });
  const box = h("textarea", { rows: "4", "aria-label": "Holdings to import", placeholder: "One per line, e.g.\nINFY, 100000\nTCS, 50000" });
  const report = h("p", { class: "dim", role: "status" });
  const importer = h("details", {}, h("summary", {}, "Paste a list"), box, h("button", { type: "button", class: "primary", onclick: () => {
    const { found, skipped, unclear } = parseHoldings(box.value, new Map([...data.rows.flatMap((r) => (r.aliases || []).map((a) => [a, r.id])),
      ...[...symbols].flatMap(([id, s]) => [[oldName(id), id], [s, id]])]));
    for (const [id, amount] of found) holdings.set(id, amount); // replaces that stock's amount
    stale.replaceChildren();
    if (found.size) { saveHoldings(); draw(); }
    report.textContent = `${found.size} added.${skipped.length ? ` Not understood or not covered: ${skipped.slice(0, 5).join("; ")}` : ""}`
      + (unclear.length ? ` Not added, it could be a quantity and a price or one amount: ${unclear.slice(0, 5).join("; ")}. For an amount, put a space after the stock: "INFY, 10,150".` : "");
  } }, "Import"), report);
  const offerRemoval = (inFile, unread) => {
    const gone = notInFile(holdings, inFile, symbols);
    if (!gone.length) return stale.replaceChildren();
    const names = gone.map((id) => symbols.get(id)).join(", ");
    stale.replaceChildren(h("p", {}, `Saved but not in this file: ${names}.${unread ? " Some lines of the file were not read, so check that these are not among them." : ""}`),
      h("button", { type: "button", onclick: () => {
        for (const id of gone) holdings.delete(id);
        saveHoldings(); draw(); pick.focus();
        report.textContent = `Removed ${names}.`;
      } }, "Remove these"));
  };
  const upload = h("input", { type: "file", accept: ".csv,text/csv", "aria-label": "Broker holdings file (CSV)", onchange: async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const res = await fetch("/api/holdings/parse", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: await file.text() }) }).catch(() => null);
    const out = res?.ok ? await res.json() : null;
    e.target.value = "";
    stale.replaceChildren();
    if (!out) { report.textContent = "That file could not be read."; return; }
    const found = Object.entries(out.holdings).filter(([id]) => symbols.has(id));
    for (const [id, amount] of found) holdings.set(id, amount);
    if (found.length) { saveHoldings(); draw(); offerRemoval(out.holdings, out.unread.length); }
    report.textContent = `${found.length} read from the file.${out.unread.length ? ` ${out.unread.length} line(s) not read: ${out.unread.slice(0, 5).map((u) => `line ${u.line} (${u.why})`).join(", ")}` : ""}${out.actions_missing ? ". The corporate actions file is missing, so rows that give only an ISIN may not be recognised." : ""}`;
  } });
  importer.append(h("p", { class: "dim" }, "Or choose your broker's holdings file. It is read by this app on your computer and not saved."), upload, stale);
  draw();
  const tools = holdings.size ? await import("./desklinks.js").then((m) => m.mixTools()).catch(() => []) : []; // not in the published copy
  return [...header("Portfolio", "How much could your mix of stocks swing? Direction is not predicted."), notice(data.status), jumps, form, h("p", {}, fill), filled, importer, seg,
    h("p", {}, h("a", { href: "#/report" }, "Printable monthly report")), h("h2", {}, "Holdings"), rows, omitted, wide, spread, trading, news, result, lens, ...tools, h("footer", {}, `${data.disclaimer} Amounts are saved only in this browser.`)];
}

// A one to two page record of the mix, for printing (T-294). Figures are those of the Portfolio page; filings are the last 31 days.
export async function report({ get, state, notice }) {
  const data = await get("/api/overview");
  const back = h("a", { href: "#/portfolio", class: "noprint" }, "‹ Portfolio");
  const known = new Set(data.rows.map((r) => r.id));
  const omitted = uncovered(holdings, known);
  const held = [...holdings].filter(([id]) => known.has(id));
  if (!held.length) return [back, ...header("Monthly mix report", ""), card("Add holdings on the Portfolio page to print a report.")];
  const ids = encodeURIComponent(held.map(([i]) => i).join(","));
  const [d, filed] = await Promise.all([get(`/api/portfolio?horizon=${state.horizon}&holdings=${encodeURIComponent(held.map(([i, a]) => `${i}:${a}`).join(","))}`),
    get(`/api/filings?limit=100&instrument=${ids}`).catch(() => null)]);
  if (d.status !== "OK") return [back, ...header("Monthly mix report", ""), notice(d.status) || card("No forecast available.")];
  const from = new Date(Date.parse(d.data_date) - 31 * 864e5).toISOString().slice(0, 10);
  const month = (filed || []).filter((x) => x.date.slice(0, 10) >= from);
  // The box scrolls sideways on a narrow screen; it takes focus so that the keyboard can scroll it.
  const table = (head, rows) => h("div", { class: "card", tabindex: "0", role: "region", "aria-label": `Table: ${head[0]}` }, h("table", {}, h("thead", {}, h("tr", {}, head.map((c) => h("th", {}, c)))), h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c) => h("td", {}, c)))))));
  return [back, h("div", { class: "report" }, ...header("Monthly mix report", `Market data to ${d.data_date} · ${rupees(d.total)} in ${d.parts.length} stocks`),
    h("button", { type: "button", class: "primary noprint", onclick: () => print() }, "Print or save as PDF"),
    h("h2", {}, "The mix"), table(["Figure", "Value"], [["Expected volatility (yearly)", `${pct(d.volatility)} (usual for this mix ${pct(d.usual_volatility)})`],
      [`Typical ${d.horizon}-day swing`, `±${rupees(d.typical_move)}${swingNote(d.horizon)}`], ["Rough 1-in-10 swing", `±${rupees(d.large_move)}`],
      ["Volatility saved by diversification", pct(d.undiversified - d.volatility)]]),
    omitted ? h("p", { class: "dim" }, omitted) : "",
    h("h2", {}, "Each holding"), table(["Stock", "Share of money", "Share of risk", "Volatility"], d.parts.map((p) => [p.symbol, pct(p.weight, 0), pct(p.risk_share, 0), pct(p.volatility)])),
    h("h2", {}, `Filings since ${from}`), !filed ? h("p", {}, "Filings could not be loaded.") : month.length ? [table(["Date", "Stock", "Type"], month.slice(0, 25).map((x) => [x.date.slice(0, 10), x.symbol, x.category])),
      month.length > 25 || filed.length === 100 ? h("p", { class: "dim" }, `Showing the newest ${Math.min(25, month.length)}; there are more on the Filings page.`) : ""] : h("p", {}, "None on file."),
    h("footer", {}, data.disclaimer))];
}
