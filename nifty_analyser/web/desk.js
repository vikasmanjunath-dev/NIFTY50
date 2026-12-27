// Intraday desk: every card is data from /api/desk/{key}; this file only draws it. Server text goes in as text (ui.js h).
import { h, card, header, stat, download, csvHead, reach, readJson } from "./ui.js";
import { holdings } from "./portfolio.js";
import { term } from "./guide.js";
import { dataTable } from "./table.js";
import { watch } from "./common.js";
import { deskIndex, opened, write, lastSymbol, copyLink, complaint, bookHelp } from "./deskindex.js";

const api = async (path, body) => {
  const r = await reach(path, body ? { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" }, body: JSON.stringify(body) } : { cache: "no-store" });
  if (!r.ok) throw new Error(`The server returned ${r.status}. Restart it if this page was just added.`);
  return readJson(r);
};
const cell = (c) => (c && typeof c === "object" ? h("a", { href: c.href, ...(c.href.startsWith("https://") ? { target: "_blank", rel: "noopener noreferrer" } : {}) }, c.text) : c);
const plain = (c) => (c && typeof c === "object" ? c.text : c);

// widgets add the parts that need this browser: saved times, speech, timers.
export const widgets = {};

const howNodes = (how) => (how ? h("details", { class: "noprint" }, h("summary", {}, "How to read this"),
  h("dl", {}, how.columns.map(([name, means]) => [h("dt", {}, name), h("dd", {}, means)])), h("p", {}, h("strong", {}, "It cannot say: "), how.cannot)) : null);

// watched and held tickers, both kept only in this browser
const myNames = () => new Set([...watch, ...holdings.keys()].map((id) => id.replace("NSE:", "")));

// the desk's jargon, tapped for a definition, only where the card uses the word
const WORDS = ["Range", "Usual", "Regime", "Breadth", "Delivery"];
export const wordsUsed = (text) => WORDS.filter((w) => new RegExp(`\\b${w === "Delivery" ? "Deliver(y|ed)" : w}\\b`, "i").test(text));
function glossary(d) {
  const used = wordsUsed([d.title, d.about, ...d.tiles.map((t) => t[0]), ...d.tables.flatMap((t) => t.columns)].join(" "));
  return used.length ? h("p", { class: "noprint desk-words" }, "Words: ", used.map((w) => term(w.toLowerCase(), w))) : null;
}

export function cardNodes(d) {
  if (d.empty) return [card(h("p", {}, d.empty), d.next && h("p", { class: "dim" }, d.next.href ? h("a", { href: d.next.href }, d.next.text) : d.next.text)), howNodes(d.how)];
  return [
    d.asof ? h("p", { class: "dim" }, `As of ${d.asof}`) : null,
    d.tiles.length ? h("div", { class: "grid" }, d.tiles.map(([label, value, note]) => stat(label, value, note))) : null,
    d.tables.map((t) => [
      t.title ? h("h2", {}, t.title) : null,
      t.rows.length ? [dataTable(t.columns, t.rows, { label: t.title || d.title, names: myNames(), cell }),
        h("p", {}, h("button", { type: "button", onclick: () => download(`${d.key}.csv`, [t.columns, ...t.rows.map((r) => r.map(plain))], csvHead(d.source, d.asof)) }, "Download as CSV"))]
        : card("Nothing to list."),
    ]),
    d.widget && widgets[d.widget.kind] ? widgets[d.widget.kind](d.widget, d) : null,
    d.notes.map((n) => h("p", { class: "dim" }, n)),
    glossary(d),
    howNodes(d.how),
  ];
}

function control(p) {
  // the times arrive with the first answer; until then only the asked one is offered
  if (p.name === "at") return h("select", { name: "at" }, h("option", { value: "" }, "End of the session"), p.default ? h("option", { value: p.default, selected: true }, p.default) : null);
  if (p.type === "file") return h("input", { name: p.name, type: "file", accept: ".csv,.tsv,.txt" });
  if (p.type === "select") return h("select", { name: p.name }, p.options.map((o) => h("option", { value: o, selected: o === p.default }, o)));
  if (p.name === "symbol") return h("input", { name: p.name, type: "text", value: p.default || "", maxlength: "24", list: "desk-symbols", autocapitalize: "characters", autocomplete: "off",
    onchange: (e) => { e.target.value = e.target.value.trim().toUpperCase().replace(/^NSE:/, ""); } });
  return h("input", { name: p.name, type: p.type === "number" ? "text" : p.type, inputmode: p.type === "number" ? "decimal" : null, value: p.default || "", maxlength: "120" });
}

// E11: the reader's own square-off time and the session close, checked every 20 seconds while the page is open.
const KEY = "deskReminders";
const REMEMBER = ["most", "mute", "scan", "limit"];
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

// A23: the browser's own voice reads the shortlist; nothing leaves this computer.
widgets.speak = (w) => {
  if (!("speechSynthesis" in window) || !w.lines.length) return null;
  return h("p", {}, h("button", { type: "button", onclick: () => { speechSynthesis.cancel(); speechSynthesis.speak(new SpeechSynthesisUtterance(w.lines.join(". "))); } }, "Read the top items aloud"),
    " ", h("button", { type: "button", onclick: () => speechSynthesis.cancel() }, "Stop"));
};

// E9: walk a stored session bar by bar, take paper trades, and see them after charges. Nothing is sent or saved.
widgets.trainer = (w) => {
  let k = w.first, open = null;
  const trades = [];
  const now = h("p", { role: "status", class: "card" }), ledger = h("div", {}), shown = h("div", { class: "scroller card", tabindex: "0", role: "region", "aria-label": "Bars so far" });
  const net = (t, price) => (price - t.price) * t.way * w.qty - (t.price + price) * w.qty * w.rate;
  const last = () => w.bars[k - 1];
  const button = (label, onclick, cls) => h("button", { type: "button", class: cls, onclick }, label);
  // an order is given on a finished bar and fills at the next bar's open
  const advance = () => { k = Math.min(k + 1, w.bars.length); return last()[1]; };
  const act = (way) => () => { if (!open && k < w.bars.length) { const price = advance(); open = { way, price, at: last()[0] }; } draw(); };
  const step = button("Next bar", () => { k = Math.min(k + 1, w.bars.length); draw(); }, "primary");
  const up = button("Take a long", act(1)), down = button("Take a short", act(-1));
  const close = button("Close it", () => {
    const price = k < w.bars.length ? advance() : last()[4]; // after the last bar there is only its close
    trades.push([open.at, open.way > 0 ? "long" : "short", open.price, last()[0], price, net(open, price)]);
    open = null; draw();
  });
  const filed = h("p", { class: "dim" });
  const grid = (heads, rows) => h("table", {}, h("thead", {}, h("tr", {}, heads.map((c) => h("th", { scope: "col" }, c)))), h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c) => h("td", {}, c))))));
  function draw() {
    const [at, , , , price] = last(), done = k >= w.bars.length;
    step.disabled = done; up.disabled = down.disabled = !!open || done; close.disabled = !open;
    const out = w.news.filter(([t]) => t <= at); // nothing filed after the bar being looked at
    filed.textContent = out.length ? `Filed so far: ${out.map(([t, what]) => `${t} ${what}`).join("; ")}` : "";
    now.textContent = `Bar ending ${at}: close ${price.toFixed(2)}. ${open ? `Open ${open.way > 0 ? "long" : "short"} from ${open.price.toFixed(2)}; closed now it would leave ₹${net(open, price).toFixed(0)} after charges.` : "No open trade."}${done ? " The session is over." : ""}`;
    shown.replaceChildren(grid(["Bar ending", "Open", "High", "Low", "Close", "Volume"], w.bars.slice(Math.max(0, k - 8), k).reverse().map((b) => [b[0], b[1].toFixed(2), b[2].toFixed(2), b[3].toFixed(2), b[4].toFixed(2), b[5].toLocaleString("en-IN")])));
    ledger.replaceChildren(...(trades.length ? [h("p", {}, `${trades.length} closed, ₹${trades.reduce((a, t) => a + t[5], 0).toFixed(0)} after charges.`),
      h("div", { class: "scroller card" }, grid(["In", "Side", "Price", "Out", "Price", "After charges"], trades.map((t) => [t[0], t[1], t[2].toFixed(2), t[3], t[4].toFixed(2), `₹${t[5].toFixed(0)}`])))] : []));
  }
  draw();
  return h("div", {}, now, h("div", { class: "controls desk" }, step, up, down, close), shown, ledger, filed);
};

// The trade book chosen on one card, held in memory only, so the other card need not ask again. A reload forgets it.
let chosen = null;

export async function desk(arg) {
  const [key, query = ""] = (arg || "").split("?");
  let cards;
  try { cards = await api("/api/desk"); } catch (e) { if (e instanceof TypeError) throw e; return [...header("Intraday desk", ""), card(e.message)]; }
  const back = h("a", { href: "#/today" }, "‹ Today");
  const spec = cards.find((c) => c.key === key);
  if (!spec) {
    return [back, ...header("Intraday desk", "Tools over stored data. Nothing here is live, and nothing here says which way a price will go."), ...deskIndex(cards)];
  }
  opened(spec.key);
  const out = h("div", { "aria-live": "polite" });
  const given = new URLSearchParams(query);
  given.delete("holdings"); // amounts are typed or read from this browser, never taken from an address
  const mine = [...holdings].map(([id, amount]) => `${id.replace("NSE:", "")}:${amount}`).join(", ");
  const kept = (name) => { if (!REMEMBER.includes(name)) return null; try { return localStorage.getItem(`desk.${name}`); } catch { return null; } };
  const fields = spec.params.map((p) => [p, control({ ...p, default: given.get(p.name) ?? (p.name === "holdings" ? mine : lastSymbol(spec.key, p.name) ?? kept(p.name) ?? p.default) })]);
  const button = spec.params.length ? h("button", { class: "primary" }, "Show") : null;
  // each field carries its own message; nothing is sent while one is wrong
  const messages = new Map(fields.map(([p]) => [p.name, h("small", { class: "desk-wrong", id: `wrong-${p.name}` })]));
  const valid = () => fields.filter(([p, el]) => {
    const said = complaint(p, el.value);
    messages.get(p.name).textContent = said;
    el.setAttribute("aria-invalid", String(!!said));
    if (said) el.setAttribute("aria-describedby", `wrong-${p.name}`);
    return said;
  }).map(([, el]) => el);
  let latest = 0;
  // Replay cards: a banner that cannot be missed, the stored days either side, and the day's own bar times.
  const banner = h("div", {});
  const field = (name) => fields.find(([p]) => p.name === name)?.[1];
  const replayed = (r) => {
    if (!r) return banner.replaceChildren();
    const at = field("at"), i = r.days.indexOf(r.day);
    if (at) {
      const kept = r.times.includes(at.value) ? at.value : "";
      at.replaceChildren(h("option", { value: "" }, "End of the session"), ...r.times.map((t) => h("option", { value: t }, t)));
      at.value = kept;
    }
    const step = (label, to) => h("button", { type: "button", disabled: to == null, onclick: () => { field("day").value = to; run(); } }, label);
    banner.replaceChildren(h("div", { class: "card desk-replay", role: "note" }, h("strong", {}, `Replay of ${r.day}${at ? ` at ${r.at}` : ""}. Not live.`),
      h("p", { class: "noprint" }, step("‹ Previous day", r.days[i - 1]), " ", step("Next day ›", r.days[i + 1]))));
  };
  const run = async () => {
    const mine = ++latest;
    const entries = await Promise.all(fields.map(async ([p, el]) => {
      if (p.type !== "file") return [p.name, el.value];
      if (el.files[0]) chosen = { name: el.files[0].name, text: await el.files[0].text() };
      return [p.name, chosen?.text ?? ""];
    }));
    for (const [name, value] of entries) if (REMEMBER.includes(name)) { try { localStorage.setItem(`desk.${name}`, value); } catch { /* this visit only */ } }
    for (const [name, value] of entries) if (name === "symbol" && value.trim()) write("symbol", value.trim().toUpperCase());
    const q = new URLSearchParams(entries.filter(([, v]) => v !== ""));
    if (button) button.disabled = true;
    const loading = h("p", { role: "status" }, "Loading…"), since = Date.now();
    out.replaceChildren(card(loading));
    const tick = setInterval(() => { const s = Math.round((Date.now() - since) / 1000); if (s >= 3) loading.textContent = `Loading… ${s} seconds`; }, 1000);
    let nodes;
    const body = q.has("holdings") || q.has("book") ? Object.fromEntries(q) : null;
    let data;
    try { data = await api(body ? `/api/desk/${spec.key}` : `/api/desk/${spec.key}?${q}`, body); nodes = cardNodes(data); }
    catch (e) { nodes = [card(h("p", { role: "alert" }, e instanceof TypeError ? "The app's server did not answer." : e.message), h("button", { type: "button", class: "primary", onclick: run }, "Retry"))]; }
    finally { clearInterval(tick); }
    if (mine !== latest) return;
    if (data) replayed(data.replay);
    printed.textContent = fields.filter(([p, el]) => p.type !== "file" && p.name !== "holdings" && el.value).map(([p, el]) => `${p.label}: ${el.value}`).join(" · ");
    if (help.length) showHeld();
    out.replaceChildren(...nodes.flat(Infinity).filter(Boolean));
    if (button) button.disabled = false;
  };
  // on paper the form is hidden, so the inputs are listed; holdings and files are left out
  const printed = h("p", { class: "desk-print" });
  const help = spec.params.some((p) => p.type === "file") ? [bookHelp(api, download)] : [];
  const held = h("p", { class: "dim noprint", role: "status" });
  const showHeld = () => held.replaceChildren(...(chosen ? [`Using ${chosen.name}, chosen a moment ago. `, h("button", { type: "button", onclick: () => { chosen = null; for (const [p, el] of fields) if (p.type === "file") el.value = ""; showHeld(); run(); } }, "Forget it")] : []));
  if (help.length) { showHeld(); fields.find(([p]) => p.type === "file")[1].addEventListener("change", (e) => { held.replaceChildren(e.target.files[0] ? "Press Show to read it." : ""); }); }
  const form = h("form", { class: "controls desk", onsubmit: (e) => { e.preventDefault(); const wrong = valid(); if (wrong.length) wrong[0].focus(); else run(); } },
    fields.map(([p, el]) => h("label", {}, h("small", {}, p.required ? `${p.label} (needed)` : p.label), el, messages.get(p.name))), button);
  const names = fields.some(([p]) => p.name === "symbol") ? h("datalist", { id: "desk-symbols" }) : null;
  if (names) reach("/api/m500/symbols").then((r) => (r.ok ? r.json() : [])).then((list) => names.append(...list.map((s) => h("option", { value: s })))).catch(() => { /* typing still works */ });
  // an address or a remembered value may be incomplete: the server then says what is missing, as before
  run();
  return [names, h("a", { href: "#/desk" }, "‹ Intraday desk"), ...header(spec.title, spec.about), spec.params.length ? form : null, held, ...help, printed, banner, out, h("p", { class: "noprint" }, h("button", { type: "button", onclick: () => print() }, "Print this card")),
    copyLink(spec.key, () => fields.filter(([p]) => p.type !== "file").map(([p, el]) => [p.name, el.value])),
    h("footer", {}, `Source: ${spec.source}. Stored data, not live. Not investment advice.`)];
}
