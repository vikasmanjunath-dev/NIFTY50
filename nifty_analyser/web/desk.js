// Intraday desk: every card is data from /api/desk/{key}; this file only draws it. Server text goes in as text (ui.js h).
import { h, card, header, stat, download, reach, readJson } from "./ui.js";
import { holdings } from "./portfolio.js";

const api = async (path, body) => {
  const r = await reach(path, body ? { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" }, body: JSON.stringify(body) } : { cache: "no-store" });
  if (!r.ok) throw new Error(`The server returned ${r.status}. Restart it if this page was just added.`);
  return readJson(r);
};
const cell = (c) => (c && typeof c === "object" ? h("a", { href: c.href, ...(c.href.startsWith("https://") ? { target: "_blank", rel: "noopener noreferrer" } : {}) }, c.text) : c);
const plain = (c) => (c && typeof c === "object" ? c.text : c);

// widgets add the parts that need this browser: saved times, speech, timers.
export const widgets = {};

export function cardNodes(d) {
  if (d.empty) return [card(d.empty)];
  return [
    d.asof ? h("p", { class: "dim" }, `As of ${d.asof}`) : null,
    d.tiles.length ? h("div", { class: "grid" }, d.tiles.map(([label, value, note]) => stat(label, value, note))) : null,
    d.tables.map((t) => [
      t.title ? h("h2", {}, t.title) : null,
      t.rows.length ? [h("div", { class: "scroller card", tabindex: "0", role: "region", "aria-label": t.title || d.title },
        h("table", { class: "stack" }, h("thead", {}, h("tr", {}, t.columns.map((c) => h("th", { scope: "col" }, c)))),
          h("tbody", {}, t.rows.map((r) => h("tr", {}, r.map((c, i) => h("td", { "data-label": t.columns[i] }, cell(c)))))))),
        h("p", {}, h("button", { type: "button", onclick: () => download(`${d.key}.csv`, [t.columns, ...t.rows.map((r) => r.map(plain))]) }, "Download as CSV"))]
        : card("Nothing to list."),
    ]),
    d.widget && widgets[d.widget.kind] ? widgets[d.widget.kind](d.widget, d) : null,
    d.notes.map((n) => h("p", { class: "dim" }, n)),
  ];
}

function control(p) {
  if (p.type === "file") return h("input", { name: p.name, type: "file", accept: ".csv,.tsv,.txt" });
  if (p.type === "select") return h("select", { name: p.name }, p.options.map((o) => h("option", { value: o, selected: o === p.default }, o)));
  return h("input", { name: p.name, type: p.type === "number" ? "text" : p.type, inputmode: p.type === "number" ? "decimal" : null, value: p.default || "", maxlength: "120" });
}

// E11: the reader's own square-off time and the session close, checked every 20 seconds while the page is open.
const KEY = "deskReminders";
export const dueReminders = (now, times, lead) => times.filter(([, at]) => {
  const [h_, m] = at.split(":").map(Number), [nh, nm] = now.split(":").map(Number), left = h_ * 60 + m - nh * 60 - nm;
  return left >= 0 && left <= lead;
});
let timer;
widgets.reminders = (w) => {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch { /* first visit */ }
  const off = h("input", { type: "time", value: saved.off || "", "aria-label": "Your broker's square-off time" });
  const lead = h("input", { type: "text", inputmode: "numeric", value: saved.lead || "15", "aria-label": "Minutes before" });
  const note = h("p", { role: "status", class: "card notice" });
  const check = () => {
    if (!note.isConnected && timer) return;
    const now = new Date().toLocaleTimeString("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit" });
    const due = w.weekend ? [] : dueReminders(now, [["Your square-off time", off.value], ["The regular session closes", w.close]].filter(([, t]) => t), Number(lead.value) || 15);
    note.textContent = due.length ? due.map(([what, at]) => `${what}: ${at}. It is ${now}.`).join(" ") : "No reminder due now.";
  };
  const keep = () => { try { localStorage.setItem(KEY, JSON.stringify({ off: off.value, lead: lead.value })); } catch { /* this visit only */ } check(); };
  off.addEventListener("change", keep);
  lead.addEventListener("change", keep);
  clearInterval(timer);
  timer = setInterval(check, 20000);
  setTimeout(check, 0);
  return h("div", {}, h("div", { class: "controls desk" }, h("label", {}, h("small", {}, "Your square-off time"), off), h("label", {}, h("small", {}, "Minutes before"), lead)), note);
};

export async function desk(arg) {
  const [key, query = ""] = (arg || "").split("?");
  let cards;
  try { cards = await api("/api/desk"); } catch (e) { if (e instanceof TypeError) throw e; return [...header("Intraday desk", ""), card(e.message)]; }
  const back = h("a", { href: "#/today" }, "‹ Today");
  const spec = cards.find((c) => c.key === key);
  if (!spec) {
    const groups = [...new Set(cards.map((c) => c.group))];
    return [back, ...header("Intraday desk", "Tools over stored data. Nothing here is live, and nothing here says which way a price will go."),
      ...groups.map((g) => [h("h2", {}, g), h("div", { class: "grid" }, cards.filter((c) => c.group === g).map((c) =>
        h("a", { class: "card", href: `#/desk/${c.key}` }, h("strong", {}, c.title), h("div", { class: "dim" }, c.about))))])];
  }
  const out = h("div", { "aria-live": "polite" });
  const given = new URLSearchParams(query);
  given.delete("holdings"); // amounts are typed or read from this browser, never taken from an address
  const mine = [...holdings].map(([id, amount]) => `${id.replace("NSE:", "")}:${amount}`).join(", ");
  const fields = spec.params.map((p) => [p, control({ ...p, default: given.get(p.name) ?? (p.name === "holdings" ? mine : p.default) })]);
  const button = spec.params.length ? h("button", { class: "primary" }, "Show") : null;
  let latest = 0;
  const run = async () => {
    const mine = ++latest;
    const entries = await Promise.all(fields.map(async ([p, el]) => [p.name, p.type === "file" ? await el.files[0]?.text() ?? "" : el.value]));
    const q = new URLSearchParams(entries.filter(([, v]) => v !== ""));
    if (button) button.disabled = true;
    out.replaceChildren(card("Loading…"));
    let nodes;
    const body = q.has("holdings") || q.has("book") ? Object.fromEntries(q) : null;
    try { nodes = cardNodes(await api(body ? `/api/desk/${spec.key}` : `/api/desk/${spec.key}?${q}`, body)); } catch (e) { nodes = [card(e.message)]; }
    if (mine !== latest) return;
    out.replaceChildren(...nodes.flat(Infinity).filter(Boolean));
    if (button) button.disabled = false;
  };
  const form = h("form", { class: "controls desk", onsubmit: (e) => { e.preventDefault(); run(); } },
    fields.map(([p, el]) => h("label", {}, h("small", {}, p.label), el)), button);
  run();
  return [h("a", { href: "#/desk" }, "‹ Intraday desk"), ...header(spec.title, spec.about), spec.params.length ? form : null, out,
    h("footer", {}, `Source: ${spec.source}. Stored data, not live. Not investment advice.`)];
}
