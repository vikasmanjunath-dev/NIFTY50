// Filings search and the question page.
import { h, card, download, header, readView, writeView, csvHead } from "./ui.js";
import { get, filingList, watch } from "./common.js";
import { holdings } from "./portfolio.js";

const filingRows = (items) => [["symbol", "date", "category", "text", "url"], ...items.map((x) => [x.symbol, x.date, x.category, x.text, x.url || ""])];

// What is new for your stocks (held or starred) since this browser last showed this page. `seen` = {since: newest date shown, keys: filings of that date, ids: stocks then followed}.
const filingKey = (x) => `${x.symbol}|${x.date}|${x.text.slice(0, 80)}`;
export function newSince(items, seen) {
  const fresh = seen ? items.filter((x) => x.date > seen.since || (x.date === seen.since && !seen.keys.includes(filingKey(x)))) : [];
  const since = items.reduce((a, x) => (x.date > a ? x.date : a), seen?.since || "");
  const keys = items.filter((x) => x.date === since).map(filingKey);
  return { fresh, seen: { since, keys: [...new Set([...(seen?.since === since ? seen.keys : []), ...keys])] } };
}

// The stocks filings cover, holdings before stars.
export const myIds = (held, starred, covered) => [...new Set([...held, ...starred])].filter((id) => covered.has(id));
// A stock followed only since the last visit brings no backlog: its filings on file are not counted as new.
export const sinceMine = (items, before, ids) => {
  const { fresh, seen } = newSince(items, before), known = new Set(before?.ids || ids);
  return { fresh: fresh.filter((x) => known.has(x.id)), seen: { ...seen, ids } };
};

async function sinceLastVisit(ids) {
  if (!ids.length) return "";
  const items = await get(`/api/filings?limit=100&instrument=${encodeURIComponent(ids.join(","))}`).catch(() => null);
  if (!items?.length) return "";
  let before = null;
  try { const v = JSON.parse(localStorage.getItem("filingsSeen")); if (typeof v?.since === "string" && Array.isArray(v.keys)) before = v; } catch { /* first visit */ }
  if (before && !Array.isArray(before.ids)) before.ids = [...holdings.keys()]; // saved when only holdings counted
  const { fresh, seen } = sinceMine(items, before, ids);
  try { localStorage.setItem("filingsSeen", JSON.stringify(seen)); } catch { return ""; }
  if (!before) return h("p", { class: "dim" }, "From your next visit, new filings for your stocks are listed here.");
  return fresh.length ? [h("h2", {}, `New for your stocks since your last visit (${fresh.length})`), filingList(fresh), h("h2", {}, "All filings")]
    : h("p", { class: "dim" }, "No new filings for your stocks since your last visit.");
}

const MAX_SAVED = 10;
// Stored searches are untrusted (storage can be edited or damaged): keep only well-formed ones.
export function readSearches(text) {
  try {
    return JSON.parse(text).filter((s) => typeof s?.name === "string" && s.name && typeof s.q === "string" && typeof s.category === "string"
      && typeof s.seen?.since === "string" && Array.isArray(s.seen.keys)).slice(0, MAX_SAVED);
  } catch { return []; }
}
const searchUrl = (q, category, limit, ids) => `/api/filings?limit=${limit}&q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}`
  + (ids ? `&instrument=${encodeURIComponent(ids.join(","))}` : "");

// Saved searches with the count of filings newer than the last time each was opened. `now` gives the search on screen.
function savedSearches(now, open) {
  let saved = readSearches((() => { try { return localStorage.getItem("searches"); } catch { return null; } })());
  const counts = new Map(), list = h("div", { class: "list" }), said = h("p", { class: "dim", role: "status" });
  const keep = () => { try { localStorage.setItem("searches", JSON.stringify(saved)); } catch { said.textContent = "This browser did not let the search be saved."; } };
  const row = (s) => {
    const n = counts.get(s);
    const name = h("input", { value: s.name, maxlength: 60, "aria-label": `Name of search ${s.name}`, onchange: (e) => { s.name = e.target.value.trim() || s.name; keep(); draw(); } });
    return h("div", { class: "filing controls" }, name, h("span", { class: "dim" }, [s.q || "any words", s.category].filter(Boolean).join(" · ")),
      n ? h("span", { class: "badge" }, `${n >= 100 ? "100 or more" : n} new`) : "",
      h("button", { type: "button", "aria-label": `Open search ${s.name}`, onclick: async () => {
        const items = await open(s.q, s.category);
        if (items) { s.seen = newSince(items, null).seen; counts.set(s, 0); keep(); draw(); }
      } }, "Open"),
      h("button", { type: "button", "aria-label": `Delete search ${s.name}`, onclick: () => { saved = saved.filter((x) => x !== s); keep(); draw(); } }, "Delete"));
  };
  const draw = () => list.replaceChildren(...saved.map(row));
  const save = h("button", { type: "button", onclick: async () => {
    const { q, category } = now();
    if (!q.trim() && !category) { said.textContent = "Type words or pick a category first."; return; }
    if (saved.some((s) => s.q === q && s.category === category)) { said.textContent = "That search is already saved."; return; }
    if (saved.length >= MAX_SAVED) { said.textContent = `Ten searches are saved; delete one first.`; return; }
    const items = await get(searchUrl(q, category, 100)).catch(() => null);
    if (!items) { said.textContent = "Could not save: the filings did not load."; return; }
    saved = [...saved, { name: (q.trim() || category).slice(0, 60), q, category, seen: newSince(items, null).seen }];
    said.textContent = "Saved."; keep(); draw();
  } }, "Save this search");
  draw();
  for (const s of saved) get(searchUrl(s.q, s.category, 100)).then((items) => { counts.set(s, newSince(items, s.seen).fresh.length); draw(); }).catch(() => {});
  return h("div", {}, h("p", {}, save), said, list);
}

export async function filings(arg) {
  const results = h("div", { "aria-live": "polite" });
  const given = readView(arg, ["q", "category", "mine"]);
  let timer, latest = 0, query = "", category = "", limit = 30;
  const [categories, overview] = await Promise.all([get("/api/filings/categories"), watch.size || holdings.size ? get("/api/overview").catch(() => null) : null]);
  const ids = myIds(holdings.keys(), watch, new Set((overview?.rows || []).map((r) => r.id)));
  const only = h("input", { type: "checkbox", checked: given.mine === "1" && ids.length > 0, onchange: () => run(query) });
  const run = async (q, more = false) => {
    limit = more ? Math.min(100, limit + 35) : 30;
    query = q;
    const mine = ++latest;
    if (latest > 1) writeView("filings", { q, category, mine: only.checked ? "1" : "" });
    const items = await get(searchUrl(q, category, limit, only.checked && ids));
    if (mine === latest) results.replaceChildren(items.length ? h("p", {}, h("button", { type: "button", onclick: () => download("filings.csv", filingRows(items), csvHead("Company announcements to NSE; newest shown", items[0].date)) }, "Download these as CSV")) : "",
      filingList(items), items.length === limit && limit < 100
      ? h("p", {}, h("button", { type: "button", class: "primary", onclick: () => run(query, true) }, "Show more"))
      : items.length === 100 ? h("p", { class: "dim" }, "Showing the newest 100. Narrow the search for older ones.") : "");
    return items;
  };
  category = categories.includes(given.category) ? given.category : "";
  const search = h("input", { type: "search", value: given.q || "", placeholder: "e.g. INFY dividend", "aria-label": "Search filings",
    oninput: (e) => { clearTimeout(timer); timer = setTimeout(() => run(e.target.value), 250); } });
  const pick = h("select", { "aria-label": "Category", onchange: (e) => { category = e.target.value; run(query); } },
    h("option", { value: "" }, "All categories"), categories.map((c) => h("option", { value: c, selected: c === category }, c)));
  const kept = savedSearches(() => ({ q: search.value, category }), (q, c) => {
    clearTimeout(timer);
    search.value = q; pick.value = c; category = c;
    only.checked = false; // a saved search counts filings from all companies, so it opens that way
    return run(q).catch(() => null);
  });
  const [, fresh] = await Promise.all([run(given.q || ""), sinceLastVisit(ids)]);
  return [...header("Filings", "Company announcements to the exchange, newest first"), fresh, h("div", { class: "controls" }, search, pick, ids.length ? h("label", {}, only, " My stocks only") : ""), kept, results];
}

const outcomes = { OK: "Answer checked against the filings below", ABSTAIN: "The filings found do not answer this",
  BLOCKED: "The draft answer failed the checks, so it is withheld", DEGRADED: "The language model is unavailable; showing filings only",
  EMPTY: "No matching filings", REFUSED: "This company is not covered" };

const ASK_OFF = "Question answering is off. Restart the server with: python3 scripts/serve.py --evidence --explain (needs Ollama).";
const ASK_EXAMPLES = ["What is the latest dividend record date?", "Which period did the last results cover?", "How much was the last dividend declared?"];

export async function ask() {
  const data = await get("/api/overview");
  const out = h("div", { "aria-live": "polite" });
  const who = h("select", { "aria-label": "Company" }, h("option", { value: "" }, "All companies"),
    [...data.rows].sort((a, b) => a.symbol.localeCompare(b.symbol)).map((r) => h("option", { value: r.id }, r.symbol)));
  const question = h("input", { type: "search", placeholder: "e.g. What is the latest dividend record date?", "aria-label": "Question",
    minlength: "2", maxlength: "300", required: true });
  const button = h("button", { class: "primary" }, "Ask");
  const form = h("form", { class: "controls ask", onsubmit: async (e) => {
    e.preventDefault();
    if (button.disabled || question.value.trim().length < 2) return;
    button.disabled = true;
    out.replaceChildren(card("Reading the filings… a local model can take up to a minute."));
    try {
      const res = await fetch("/v3/explain", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: question.value.trim(), instrument_id: who.value || null }) });
      if (res.status === 404 || res.status === 405) {
        out.replaceChildren(card(ASK_OFF));
      } else if (!res.ok) {
        out.replaceChildren(card(`The server returned ${res.status}.`));
      } else {
        const d = await res.json();
        // Same order as the model saw them (newest first, documents/llm.py), so "[1]" in the answer is source [1] here.
        const items = [...(d.evidence?.pack?.evidence_items || [])].sort((a, b) => String(b.publication_time).localeCompare(String(a.publication_time)));
        out.replaceChildren(h("div", { class: "card" }, h("span", { class: `badge ${d.status === "OK" ? "OK" : "STALE"}` }, outcomes[d.status] || d.status),
          d.answer && h("p", { class: "answer" }, d.answer), d.answer_source === "digest" && h("p", { class: "dim" }, "Summary assembled from the filings, not written by the model.")),
          items.length ? h("h2", {}, "Sources") : "",
          items.length ? h("div", { class: "list" }, items.map((x, i) => h("article", { class: "filing" }, h("strong", {}, `[${i + 1}] ${x.instrument_id.split(":")[1]}`), " ",
            h("span", { class: "badge" }, x.category), " ", h("span", { class: "dim" }, String(x.publication_time).slice(0, 10)), h("p", {}, x.claim_span.slice(0, 400))))) : "");
      }
    } catch { out.replaceChildren(card("The server cannot be reached.")); }
    button.disabled = false;
  } }, who, question, button);
  // Say it is off before anyone types: the route answers 404 when the server was started without it.
  const off = await fetch("/v3/explain").then((r) => r.status === 404, () => false);
  if (off) { button.disabled = question.disabled = who.disabled = true; out.replaceChildren(card(ASK_OFF, " The ", h("a", { href: "#/filings" }, "Filings search"), " works without it.")); }
  const examples = off ? "" : h("div", { class: "controls" }, ASK_EXAMPLES.map((text) => h("button", { type: "button", onclick: () => { question.value = text; (who.value ? question : who).focus(); } }, text)),
    h("span", { class: "dim" }, "These examples are about one company: choose it first."));
  return [...header("Ask", "Questions answered only from company filings, by a model running on this computer"), form, examples, out,
    h("footer", {}, "Checks confirm the answer is supported by the filings shown; they cannot guarantee it is complete. Read the source before acting.")];
}
