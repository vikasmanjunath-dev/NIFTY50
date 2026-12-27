// The desk's front page: finding a card. Local only, like desk.js.
import { h, card } from "./ui.js";

// words a reader might type that a card's title and description do not use
const ALSO = {
  cost: "charges fees brokerage stop, loss breakeven", sizer: "stop, loss quantity shares how many", checklist: "stock news risk",
  exposure: "portfolio holdings nifty beta", correlation: "portfolio diversification", factors: "portfolio style momentum size",
  mytrades: "trade book journal mistakes", execution: "trade book fill price slippage", trainer: "practice paper simulator",
  regime: "vix volatility", gap: "open fill", limits: "circuit", delivery: "accumulation volume", flags: "auditor pledge rating resign",
  digest: "news morning announcements", "results-calendar": "earnings dates", results: "earnings quarter", memory: "earnings reaction",
  shock: "crude oil rupee dollar", reminders: "alarm square off broker",
};

// Browser storage may be off or damaged: the desk then simply remembers nothing.
export const read = (key, fallback) => { try { return JSON.parse(localStorage.getItem(`desk.${key}`)) ?? fallback; } catch { return fallback; } };
export const write = (key, value) => { try { localStorage.setItem(`desk.${key}`, JSON.stringify(value)); } catch { /* this visit only */ } };

// The stock last looked at carries to the next card. Not on Red flags, where an empty box means every company.
export const lastSymbol = (key, name) => (name === "symbol" && key !== "flags" ? read("symbol", null) : null);

export const START = [["digest", "Before the open: what was filed since the last close."],
  ["checklist", "Before any trade in one stock: news, results meetings, usual range."],
  ["cost", "To see how far a trade must move just to cover charges."],
  ["sizer", "To turn the rupees you can lose into a number of shares."],
  ["trainer", "To practise on a stored day with real charges."]];

export function findCards(cards, typed) {
  const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
  return cards.filter((c) => { const text = `${c.title} ${c.about} ${c.use} ${ALSO[c.key] || ""}`.toLowerCase(); return words.every((w) => text.includes(w)); });
}

export const MOMENTS = ["Before the open", "During the session (replay)", "After the close", "My money", "Research and practice"];
export const byMoment = (cards) => MOMENTS.map((m) => [m, cards.filter((c) => c.when === m)]).filter(([, list]) => list.length);
// Where the reader was on the desk, kept for this tab only, used once on the way back.
const PLACE = "desk.place";
let typedNow = "";
const leave = () => { try { sessionStorage.setItem(PLACE, JSON.stringify({ q: typedNow, y: scrollY })); } catch { /* no place kept */ } };
function place() {
  try { const kept = JSON.parse(sessionStorage.getItem(PLACE)); sessionStorage.removeItem(PLACE); return kept; } catch { return null; }
}
const slug = (text) => `desk-${text.toLowerCase().replace(/[^a-z]+/g, "-")}`;

const tile = (c) => h("a", { class: "card", href: `#/desk/${c.key}`, onclick: () => leave() }, h("strong", {}, c.title), h("div", { class: "dim" }, c.use));
// stored keys that no longer name a card are dropped; order is the reader's
// An address that reopens a card with the same inputs. Holdings amounts and trade files never go into it.
export function linkFor(origin, key, entries) {
  const q = new URLSearchParams(entries.filter(([name, value]) => value !== "" && !["holdings", "book"].includes(name)));
  return `${origin}/#/desk/${key}${String(q) ? `?${q}` : ""}`;
}
export function copyLink(key, inputs) {
  const said = h("span", { class: "dim", role: "status" });
  return h("p", { class: "noprint" }, h("button", { type: "button", onclick: async () => {
    const link = linkFor(location.origin, key, inputs());
    try { await navigator.clipboard.writeText(link); said.textContent = " Copied. It works on this computer."; } catch { said.textContent = ` Copy this: ${link}`; }
  } }, "Copy link to this card"), said);
}

// What is wrong with a typed value, in the server's own terms; "" when it may be sent.
export function complaint(p, value) {
  const text = String(value).trim();
  if (!text) return p.required ? "Needed." : "";
  if (p.type !== "number") return "";
  const n = Number(text);
  if (!Number.isFinite(n)) return "A plain number, without commas or signs.";
  return n < (p.min ?? -Infinity) || n > (p.max ?? Infinity) ? `Between ${p.min} and ${p.max}.` : "";
}

// A made-up trade book in the columns the reader accepts, so the upload can be tried.
export const SAMPLE = `symbol,trade_date,trade_type,quantity,price,order_execution_time
INFY,2026-12-21,buy,10,1500.00,2026-12-21T09:32:00
INFY,2026-12-21,sell,10,1506.50,2026-12-21T10:05:00
TCS,2026-12-21,sell,5,3200.00,2026-12-21T11:10:00
TCS,2026-12-21,buy,5,3212.00,2026-12-21T13:40:00
INFY,2026-12-22,buy,20,1490.00,2026-12-22T09:20:00
INFY,2026-12-22,sell,20,1481.00,2026-12-22T09:48:00
`;
export const bookHelp = (save) => h("div", { class: "card noprint" },
  h("p", {}, "A CSV with the columns symbol, trade_date, trade_type (buy or sell), quantity and price. order_execution_time, if present, adds time-of-day figures."),
  h("p", { class: "dim" }, "The file is read by this app on your computer. It is not sent anywhere else and not saved."),
  h("p", {}, h("button", { type: "button", onclick: () => save("sample-trade-book.csv", SAMPLE.trim().split("\n").map((line) => line.split(","))) }, "Download a sample file")));

export const known = (cards, keys) => (Array.isArray(keys) ? keys : []).map((k) => cards.find((c) => c.key === k)).filter(Boolean);

// The five cards a new reader needs, until they hide the row.
export const addRecent = (keys, key) => [key, ...(Array.isArray(keys) ? keys : []).filter((k) => k !== key)].slice(0, 4);
export function opened(key) {
  write("recent", addRecent(read("recent", []), key));
  const today = istDay(), done = doneToday(read("routine", null), today);
  if (ROUTINE.some(([k]) => k === key) && !done.includes(key)) write("routine", { date: today, done: [...done, key] });
}

export const ROUTINE = [["digest", "Read the overnight digest"], ["results-calendar", "See who meets on results"], ["checklist", "Run the checklist for your names"]];
export const istDay = (at = new Date()) => at.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
export const doneToday = (kept, today) => (kept?.date === today && Array.isArray(kept.done) ? kept.done : []);

function routine() {
  const done = doneToday(read("routine", null), istDay());
  return [h("h2", {}, "Morning routine"), h("ul", { class: "card desk-start" }, ROUTINE.map(([key, what]) => h("li", {},
    h("a", { href: `#/desk/${key}`, onclick: () => leave() }, what), h("span", { class: "dim desk-tick" }, done.includes(key) ? " Done today" : " Not yet today"))))];
}

function grid(cards, redraw) {
  const pins = read("pins", []);
  return h("div", { class: "grid" }, cards.map((c) => {
    const on = pins.includes(c.key);
    return h("div", { class: "desk-tile" }, tile(c), h("button", { type: "button", "aria-pressed": String(on), "aria-label": `Pin ${c.title}`, "data-pin": c.key,
      onclick: (e) => {
        const box = e.target.closest("section")?.dataset.name;
        write("pins", on ? pins.filter((k) => k !== c.key) : [...pins, c.key]);
        redraw();
        document.querySelector(`section[data-name="${box}"] [data-pin="${c.key}"], [data-pin="${c.key}"]`)?.focus(); // the list was redrawn
      } }, on ? "Pinned" : "Pin"));
  }));
}

function startRow(cards, redraw) {
  if (read("start", "") === "hidden") return [];
  const rows = START.map(([key, when]) => [cards.find((c) => c.key === key), when]).filter(([c]) => c);
  return [h("h2", {}, "Start here"),
    h("ul", { class: "card desk-start" }, rows.map(([c, when]) => h("li", {}, h("a", { href: `#/desk/${c.key}` }, c.title), h("span", { class: "dim" }, ` ${when}`)))),
    h("p", {}, h("button", { type: "button", onclick: () => { write("start", "hidden"); redraw(); } }, "Hide this"))];
}

// Said once; the button brings it back.
function explainer() {
  const text = h("div", { class: "card notice" }, h("p", {}, "These cards work on data stored on this computer, so nothing here is live."),
    h("p", {}, "They describe what was filed and how far prices have moved. None says which way a price will go."),
    h("p", {}, "New here? Use the Start here cards, or search for what you need."),
    h("button", { type: "button", onclick: () => { write("seen", true); text.hidden = true; about.focus(); } }, "Got it"));
  const about = h("button", { type: "button", onclick: () => { text.hidden = !text.hidden; } }, "What is this?");
  text.hidden = read("seen", false) === true;
  return [h("p", {}, about), text];
}

export function deskIndex(cards) {
  const list = h("div", {});
  const count = h("p", { class: "dim", role: "status" });
  const search = h("input", { type: "search", placeholder: "Find a card, for example charges", "aria-label": "Find a card", autocomplete: "off" });
  const clear = () => { search.value = ""; draw(); search.focus(); };
  function draw() {
    const typed = typedNow = search.value.trim(), found = findCards(cards, typed);
    count.textContent = typed ? `${found.length} of ${cards.length} cards` : "";
    if (!found.length) return list.replaceChildren(card("No card matches that. ", h("button", { type: "button", onclick: clear }, "Clear the search")));
    const groups = byMoment(found);
    // buttons, not anchors: the address after # names the page
    const jump = h("p", { class: "links" }, groups.map(([name]) => h("button", { type: "button", onclick: () => { const to = document.getElementById(slug(name)); to.focus(); to.scrollIntoView(); } }, name)));
    const top = typed ? [] : [...startRow(cards, draw), ...routine()];
    const section = (name, inside) => h("section", { "data-name": name }, h("h2", { id: slug(name), tabindex: "-1" }, name), grid(inside, draw));
    const pinned = typed ? [] : known(cards, read("pins", []));
    const recent = typed ? [] : known(cards, read("recent", []));
    list.replaceChildren(...top, ...(recent.length ? [section("Used recently", recent)] : []), ...(pinned.length ? [section("Pinned", pinned)] : []), jump, ...groups.map(([name, inside]) => section(name, inside)));
  }
  search.addEventListener("input", draw);
  const kept = place();
  if (kept?.q) search.value = kept.q;
  draw();
  if (kept?.y) setTimeout(() => setTimeout(() => scrollTo(0, kept.y), 0), 0); // after the router's own scroll to the top
  return [...explainer(), h("div", { class: "controls" }, search), count, list];
}
