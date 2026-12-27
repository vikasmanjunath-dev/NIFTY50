// The desk's front page: finding a card. Local only, like desk.js.
import { h, card } from "./ui.js";

// words a reader might type that a card's title and description do not use
const ALSO = {
  cost: "charges fees brokerage stop loss breakeven", sizer: "stop loss quantity shares how many", checklist: "stock news risk",
  exposure: "portfolio holdings nifty beta", correlation: "portfolio diversification", factors: "portfolio style momentum size",
  mytrades: "trade book journal mistakes", execution: "trade book fill price slippage", trainer: "practice paper simulator",
  regime: "vix volatility", gap: "open fill", limits: "circuit", delivery: "accumulation volume", flags: "auditor pledge rating resign",
  digest: "news morning announcements", "results-calendar": "earnings dates", results: "earnings quarter", memory: "earnings reaction",
  shock: "crude oil rupee dollar", reminders: "alarm square off broker",
};

export function findCards(cards, typed) {
  const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
  return cards.filter((c) => { const text = `${c.title} ${c.about} ${ALSO[c.key] || ""}`.toLowerCase(); return words.every((w) => text.includes(w)); });
}

const tile = (c) => h("a", { class: "card", href: `#/desk/${c.key}` }, h("strong", {}, c.title), h("div", { class: "dim" }, c.about));
const grid = (cards) => h("div", { class: "grid" }, cards.map(tile));

export function deskIndex(cards) {
  const list = h("div", {});
  const count = h("p", { class: "dim", role: "status" });
  const search = h("input", { type: "search", placeholder: "Find a card, for example charges", "aria-label": "Find a card", autocomplete: "off" });
  const clear = () => { search.value = ""; draw(); search.focus(); };
  function draw() {
    const typed = search.value.trim(), found = findCards(cards, typed);
    count.textContent = typed ? `${found.length} of ${cards.length} cards` : "";
    if (!found.length) return list.replaceChildren(card("No card matches that. ", h("button", { type: "button", onclick: clear }, "Clear the search")));
    const groups = [...new Set(found.map((c) => c.group))];
    list.replaceChildren(...groups.flatMap((g) => [h("h2", {}, g), grid(found.filter((c) => c.group === g))]));
  }
  search.addEventListener("input", draw);
  draw();
  return [h("div", { class: "controls" }, search), count, list];
}
