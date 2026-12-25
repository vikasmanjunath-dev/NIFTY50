// Filings search and the question page.
import { h, card, download, header } from "./ui.js";
import { get, filingList } from "./common.js";
import { holdings } from "./portfolio.js";

const filingRows = (items) => [["symbol", "date", "category", "text", "url"], ...items.map((x) => [x.symbol, x.date, x.category, x.text, x.url || ""])];

// What is new for the holdings since this browser last showed this page. `seen` = {since: newest date shown, keys: filings of that date}.
const filingKey = (x) => `${x.symbol}|${x.date}|${x.text.slice(0, 80)}`;
export function newSince(items, seen) {
  const fresh = seen ? items.filter((x) => x.date > seen.since || (x.date === seen.since && !seen.keys.includes(filingKey(x)))) : [];
  const since = items.reduce((a, x) => (x.date > a ? x.date : a), seen?.since || "");
  const keys = items.filter((x) => x.date === since).map(filingKey);
  return { fresh, seen: { since, keys: [...new Set([...(seen?.since === since ? seen.keys : []), ...keys])] } };
}

async function sinceLastVisit() {
  if (!holdings.size) return "";
  const items = await get(`/api/filings?limit=100&instrument=${encodeURIComponent([...holdings.keys()].join(","))}`).catch(() => null);
  if (!items?.length) return "";
  let before = null;
  try { const v = JSON.parse(localStorage.getItem("filingsSeen")); if (typeof v?.since === "string" && Array.isArray(v.keys)) before = v; } catch { /* first visit */ }
  const { fresh, seen } = newSince(items, before);
  try { localStorage.setItem("filingsSeen", JSON.stringify(seen)); } catch { return ""; }
  if (!before) return h("p", { class: "dim" }, "From your next visit, new filings for your holdings are listed here.");
  return fresh.length ? [h("h2", {}, `New for your holdings since your last visit (${fresh.length})`), filingList(fresh), h("h2", {}, "All filings")]
    : h("p", { class: "dim" }, "No new filings for your holdings since your last visit.");
}

export async function filings() {
  const results = h("div", { "aria-live": "polite" });
  let timer, latest = 0, query = "", category = "", limit = 30;
  const categories = await get("/api/filings/categories");
  const run = async (q, more = false) => {
    limit = more ? Math.min(100, limit + 35) : 30;
    query = q;
    const mine = ++latest;
    const items = await get(`/api/filings?limit=${limit}&q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}`);
    if (mine === latest) results.replaceChildren(items.length ? h("p", {}, h("button", { type: "button", onclick: () => download("filings.csv", filingRows(items)) }, "Download these as CSV")) : "",
      filingList(items), items.length === limit && limit < 100
      ? h("p", {}, h("button", { type: "button", class: "primary", onclick: () => run(query, true) }, "Show more"))
      : items.length === 100 ? h("p", { class: "dim" }, "Showing the newest 100. Narrow the search for older ones.") : "");
  };
  const [, fresh] = await Promise.all([run(""), sinceLastVisit()]);
  return [...header("Filings", "Company announcements to the exchange, newest first"), fresh, h("div", { class: "controls" },
    h("input", { type: "search", placeholder: "e.g. INFY dividend", "aria-label": "Search filings",
      oninput: (e) => { clearTimeout(timer); timer = setTimeout(() => run(e.target.value), 250); } }),
    h("select", { "aria-label": "Category", onchange: (e) => { category = e.target.value; run(query); } },
      h("option", { value: "" }, "All categories"), categories.map((c) => h("option", { value: c }, c)))), results];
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
