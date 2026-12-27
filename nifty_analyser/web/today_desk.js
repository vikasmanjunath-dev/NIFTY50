// "Before you trade" on Today. Local only, like the desk it links to.
import { h, card } from "./ui.js";
import { get } from "./common.js";

const GROUPS = [["Before the open", [["Overnight digest", "digest"], ["Results meetings", "results-calendar"], ["Check one stock", "checklist"]]],
  ["Money", [["Cost to win", "cost"], ["Position size", "sizer"]]], ["Everything", [["All desk cards", ""]]]];
const tile = (card_, label) => card_?.tiles?.find(([name]) => name === label)?.[1];

export async function fill(box) {
  await get("/api/desk"); // no desk, no block
  const said = h("p", {}, "Counting what was filed…");
  box.replaceChildren(h("h2", {}, "Before you trade"), card(said, GROUPS.map(([title, list]) => h("p", { class: "links" }, h("strong", {}, `${title} `),
    list.map(([label, key]) => h("a", { href: `#/desk${key ? `/${key}` : ""}` }, label))))));
  const [digest, meetings] = await Promise.all(["digest", "results-calendar?days=1"].map((path) => get(`/api/desk/${path}`).catch(() => null)));
  const shown = tile(digest, "Shown"), today = meetings?.tables?.[0]?.rows.length ?? 0;
  said.textContent = [shown == null ? "The overnight digest is not available." : `Digest of ${digest.asof}: ${shown} item(s).`,
    meetings ? `Results meetings today: ${today}.` : ""].join(" ");
}
