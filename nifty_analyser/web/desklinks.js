// Links into the desk from other pages. Local only: where this file is absent the pages simply have no links.
import { h } from "./ui.js";

const row = (title, links) => [h("h2", {}, title), h("p", { class: "links noprint" }, links.map(([label, key, query]) => h("a", { href: `#/desk/${key}${query || ""}` }, label)))];
export const stockTools = (symbol) => row(`Tools for ${symbol}`, [["Before you trade", "checklist"], ["Why did it move?", "why"], ["Last results days", "memory"],
  ["Gap card", "gap"], ["Peers that move too", "sympathy"]].map(([label, key]) => [label, key, `?symbol=${encodeURIComponent(symbol)}`]));
export const mixTools = () => row("Desk tools for your holdings", [["What a 1% market move means", "exposure"], ["Holdings that move as one", "correlation"],
  ["What your holdings lean on", "factors"], ["Your patterns", "mytrades"]]);
