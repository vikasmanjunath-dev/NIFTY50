// What the page modules share: the data call, the watchlist, and small pieces used on more than one page.
import { h, storedList, reach, readJson } from "./ui.js";

// Ids keep a renamed company's old ticker, so people can still search by it.
export const oldName = (id) => id.split(":").pop();
// Where a retired symbol's page is now, and the line saying so; null when the list has nothing for it.
export function renamed(typed, renames, rows, wider) {
  const old = String(typed).toUpperCase(), [now, on] = renames?.[old] || [];
  const row = rows.find((r) => r.symbol === (now || old) || oldName(r.id) === now);
  const to = row ? `#/stock/${encodeURIComponent(row.id)}` : wider.includes(now || old) ? `#/m500/${encodeURIComponent(now || old)}` : null;
  return to && { to, symbol: row?.symbol || now || old, line: now ? `renamed from ${old} on ${on}` : "" };
}
export const shortHistory = (x) => `Listed ${x.listed}, ${x.sessions} sessions on file. "Usual" figures rest on less than a year of trading, so treat them as weak.`;
// The last six stock pages opened in this browser, newest first.
export const recentStocks = () => storedList("recentStocks").filter((id) => typeof id === "string").slice(0, 6);
export const sawStock = (id) => setFlag("recentStocks", JSON.stringify([id, ...recentStocks().filter((x) => x !== id)].slice(0, 6)));
// The watchlist is a per-browser convenience; storage can be unavailable (private windows).
// Damaged browser storage must not leave the whole app blank.
export const watch = new Set(storedList("watch"));
function toggleWatch(id) {
  watch.has(id) ? watch.delete(id) : watch.add(id);
  try { localStorage.setItem("watch", JSON.stringify([...watch])); } catch { /* keep it for this visit only */ }
}
// Private notes, one per stock, kept only in this browser. Damaged storage reads as no notes.
export const readNotes = () => { try { const v = JSON.parse(localStorage.getItem("notes")); return v && typeof v === "object" && !Array.isArray(v) ? v : {}; } catch { return {}; } };
export function writeNote(id, text) {
  const all = readNotes();
  text.trim() ? all[id] = text.slice(0, 500) : delete all[id];
  try { localStorage.setItem("notes", JSON.stringify(all)); return true; } catch { return false; }
}
// Small flags kept in this browser; unavailable storage reads as unset.
export const flag = (name) => { try { return localStorage.getItem(name); } catch { return null; } };
export const setFlag = (name, value = "1") => { try { localStorage.setItem(name, value); } catch { /* this visit only */ } };
// The first-run list, or null. Someone who already had holdings before ever seeing it is not new.
export function firstSteps(saved, watched, held) {
  if (saved.firstRun === "done" || (!saved.firstRun && held > 0)) return null;
  return [["Star a stock in the list below", watched > 0, "#/today"], ["Add your holdings", held > 0, "#/portfolio"],
    ["Read what the numbers mean", saved.seenGuide === "1", "#/guide"], ["Save your list to a file", saved.backupSaved === "1", "#/summary"]];
}
// What is new for your names since the last visit. `seen` is what was stored then (null on a first visit: nothing to compare).
export function sinceLast(seen, dataDate, filings, events) {
  const now = { dataDate, keys: [...filings.map((f) => `f|${f.id}|${f.date}|${f.category}|${(f.text || "").slice(0, 60)}`),
    ...events.map((e) => `e|${e.id}|${e.date}|${e.kind}`)] };
  if (!seen || !Array.isArray(seen.keys)) return { now, lines: [] };
  const old = new Set(seen.keys), fresh = (i) => !old.has(now.keys[i]);
  const filed = filings.filter((_, i) => fresh(i)), dated = events.filter((_, i) => fresh(filings.length + i));
  const results = [...new Set(filed.filter((f) => /result/i.test(f.category)).map((f) => f.symbol))];
  return { now, lines: [
    dataDate && seen.dataDate && dataDate > seen.dataDate && `New market data: to ${dataDate}, was ${seen.dataDate}.`,
    results.length && `Results filings: ${results.join(", ")}.`,
    filed.length && `${filed.length} new filing${filed.length === 1 ? "" : "s"} from your names.`,
    ...dated.slice(0, 6).map((e) => `${e.symbol}: ${String(e.kind).replaceAll("_", " ")} on ${e.date}.`),
  ].filter(Boolean) };
}
// What this device last saw, as dates only: no old figure is ever shown as if it were current.
export const lastDataLine = (stored) => {
  try {
    const v = JSON.parse(stored);
    return /^\d{4}-\d{2}-\d{2}$/.test(v.to) && /^\d{4}-\d{2}-\d{2}$/.test(v.on)
      ? `The last figures this device showed were data to ${v.to}, seen on ${v.on}. They are not kept here, so they cannot go on looking current.` : "";
  } catch { return ""; }
};
// Named groups of watched stocks: {name: [ids]}. A stock sits in one group at most; the plain watchlist holds them all.
export const readGroups = () => {
  try {
    const v = JSON.parse(localStorage.getItem("groups"));
    return Object.fromEntries(Object.entries(v).filter(([n, ids]) => n && n.length <= 30 && Array.isArray(ids) && ids.length).slice(0, 8));
  } catch { return {}; }
};
export function moveToGroup(groups, id, name) {
  const to = name.trim().slice(0, 30);
  const out = Object.fromEntries(Object.entries(groups).map(([n, ids]) => [n, ids.filter((x) => x !== id)]).filter(([n, ids]) => ids.length || n === to));
  if (to && (Object.hasOwn(out, to) || Object.keys(out).length < 8)) out[to] = [...(Object.hasOwn(out, to) ? out[to] : []), id];
  return out;
}
export const saveGroups = (groups) => { try { localStorage.setItem("groups", JSON.stringify(groups)); return true; } catch { return false; } };
export const watchAlso = (id) => { if (!watch.has(id)) toggleWatch(id); };
export function star(id, after) {
  const b = h("button", { class: "star", type: "button" });
  const paint = () => { b.textContent = watch.has(id) ? "★" : "☆"; b.setAttribute("aria-pressed", watch.has(id));
    b.setAttribute("aria-label", watch.has(id) ? "Remove from watchlist" : "Add to watchlist"); };
  b.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); toggleWatch(id); paint(); after?.(); });
  paint();
  return b;
}
const notices = { HALTED: "Forecasts are withheld: the kill switch is on.", STALE: "Forecasts are withheld: the data is out of date. Run scripts/daily_refresh.py.",
  NO_DATA: "No forecasts yet. Run scripts/forecast_volatility.py." };
export const notice = (status) => notices[status] && h("div", { class: "card notice" }, notices[status]);

export async function get(path) {
  const res = await reach(path);
  if (!res.ok) throw new Error(res.status === 404 ? "Not found." : `The server returned ${res.status}.`);
  return readJson(res);
}
// Plain words for how far a chance is from even: most are close to it, and that should be visible.
// The long-term investor view (T-300): a choice kept in this browser that leaves intraday links and panels out.
export const longTerm = () => { try { return localStorage.getItem("longTerm") === "1"; } catch { return false; } };
export const setLongTerm = (on) => { try { localStorage.setItem("longTerm", on ? "1" : "0"); } catch { /* this visit only */ } };
export const strength = (p) => (p >= 0.7 ? "Strong call: busier than usual" : p <= 0.3 ? "Strong call: calmer than usual"
  : p >= 0.6 ? "Leaning busier" : p <= 0.4 ? "Leaning calmer" : "Close to even: weak call");

export const filingList = (items) => h("div", { class: "list" }, items.length ? items.map((x) => h("article", { class: "filing" },
  h("strong", {}, x.symbol), " ", h("span", { class: "badge" }, x.category), " ", x.guess ? h("span", { class: "dim" }, `guessed type: ${x.guess} · `) : "", h("span", { class: "dim" }, x.date),
  h("p", {}, x.text), x.url && h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, "Open document"))) : h("div", { class: "empty" }, "No filings found."));

// Company names by symbol; the published copy has none, and then search and headings work as before.
let namesAsked;
export const companyNames = () => (namesAsked ||= get("/api/names").catch(() => ({})));
