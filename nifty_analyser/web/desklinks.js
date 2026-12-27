// Links into the desk from other pages. Local only: where this file is absent the pages simply have no links.
import { h } from "./ui.js";

const row = (title, links) => [h("h2", {}, title), h("p", { class: "links noprint" }, links.map(([label, key, query]) => h("a", { href: `#/desk/${key}${query || ""}` }, label)))];
export const stockTools = (symbol) => row(`Tools for ${symbol}`, [["Before you trade", "checklist"], ["Why did it move?", "why"], ["Last results days", "memory"],
  ["Gap card", "gap"], ["Peers that move too", "sympathy"]].map(([label, key]) => [label, key, `?symbol=${encodeURIComponent(symbol)}`]));
export const mixTools = () => row("Desk tools for your holdings", [["What a 1% market move means", "exposure"], ["Holdings that move as one", "correlation"],
  ["What your holdings lean on", "factors"], ["Your patterns", "mytrades"]]);

// "Which tool answers my question?" for the guide page.
export const QUESTIONS = [["What was filed overnight?", "digest"], ["Should I know anything before trading this company?", "checklist"],
  ["Who reports results soon?", "results-calendar"], ["Why did this stock move?", "why"], ["How much can one day's move cost me?", "sizer"],
  ["What do charges take?", "cost"], ["Which of my holdings move together?", "correlation"], ["What does a market fall mean for my money?", "exposure"],
  ["Is the pattern I noticed just luck?", "eventstudy"], ["What habits show in my trade book?", "mytrades"], ["How can I practise without money?", "trainer"]];
export const questionTable = () => [h("h2", {}, "Which tool answers my question?"),
  h("div", { class: "list" }, QUESTIONS.map(([question, key]) => h("a", { class: "filing", href: `#/desk/${key}` }, question)))];
