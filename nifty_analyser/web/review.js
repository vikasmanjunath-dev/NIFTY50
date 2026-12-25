// Claims that came due in the past week, and how they turned out (T-260). Only forecasts saved before the outcome.
import { card, h, header, pct, stat } from "./ui.js";

export function reviewNodes(d) {
  const head = header("Past week", d.from ? `Forecasts that came due from ${d.from} to ${d.to}` : "Forecasts that came due in the past week");
  if (!d.groups?.length) return [...head, card("Nothing came due in the past week. A 5-day forecast is checked five sessions after it was saved.")];
  return [...head, ...d.groups.map((g) => [h("h2", {}, `${g.horizon}-day forecasts`), h("div", { class: "grid" },
    stat("Price stayed inside its 9-in-10 range", g.inside == null ? "–" : pct(g.inside, 0), `${g.n} forecasts from ${g.dates} date(s); 90% is the aim`),
    stat("Busier than usual happened", pct(g.happened, 0), `the forecasts said ${pct(g.said, 0)} on average`))]),
  h("p", { class: "dim" }, "One week is too short to judge a model: stocks move together. The Model page keeps the running record.")].flat(Infinity);
}
