// Nifty 500 pages: descriptions of what happened, never a cause or a direction call. Server text goes in with textContent (ui.js h).
import { pct, h, card, stat, header } from "./ui.js";

const api = async (path) => {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw new Error(r.status === 503 ? "Nifty 500 data has not been built yet." : "Not available.");
  return r.json();
};
const signed = (v, d = 1) => (v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${(Math.abs(v) * 100).toFixed(d)}%`);
const times = (v) => (v == null ? "–" : `${v.toFixed(1)}×`);
const LABEL = { large: "Large", mid: "Mid", small: "Small" };
const TAP = "min-height:44px;min-width:44px"; // touch targets of at least 44 px
const link = (sym) => `#/m500/${encodeURIComponent(sym)}`;
const back = () => h("a", { href: "#/today" }, "‹ Today");

const row = (r) => h("a", { class: "row", href: link(r.symbol) }, h("strong", {}, r.symbol),
  h("span", { class: "dim" }, `${LABEL[r.segment] || ""} · ${r.sector || "no sector"}`), h("span", {}, signed(r.ret)),
  h("span", { class: "dim" }, `${times(r.rel_volume)} volume`));

function screener(day) {
  const q = { segment: "", sector: "", sort: "surprise", page: 0 };
  let latest = 0; // a slow answer to an older choice must not overwrite a newer one
  const out = h("div", { class: "list" }), pager = h("p", { class: "links" }), count = h("p", { class: "dim", role: "status" });
  const select = (label, key, options) => h("label", { style: "display:flex;flex-direction:column;max-width:100%" }, `${label} `, h("select", { style: TAP, onchange: (e) => { q[key] = e.target.value; q.page = 0; draw(); } },
    ...options.map(([v, t]) => h("option", { value: v }, t))));
  const query = () => new URLSearchParams({ segment: q.segment, sector: q.sector, sort: q.sort, page: q.page }).toString();
  async function draw() {
    const mine = ++latest;
    const d = await api(`/api/m500/screen?${query()}`).catch((e) => ({ rows: [], total: 0, page: 0, page_size: 50, sectors: [], error: e.message }));
    if (mine !== latest) return;
    if (d.error) { out.replaceChildren(card(d.error)); return; }
    out.replaceChildren(...(d.rows.length ? d.rows.map(row) : [card("No stocks match.")]));
    count.textContent = `${d.total} stocks · page ${d.page + 1} of ${Math.max(1, Math.ceil(d.total / d.page_size))}`;
    pager.replaceChildren(
      h("button", { type: "button", style: TAP, disabled: q.page === 0, onclick: () => { q.page--; draw(); } }, "Previous"),
      h("button", { type: "button", style: TAP, disabled: (q.page + 1) * d.page_size >= d.total, onclick: () => { q.page++; draw(); } }, "Next"),
      h("button", { type: "button", style: TAP, onclick: async () => {
        const res = await fetch(`/api/m500/screen.csv?${new URLSearchParams({ segment: q.segment, sector: q.sector, sort: q.sort })}`).catch(() => null);
        if (!res || !res.ok) { count.textContent = "The export is not available right now."; return; }
        const a = document.createElement("a"); // the server already quotes every cell, so the text is saved as it came
        a.href = URL.createObjectURL(new Blob(["\ufeff" + await res.text()], { type: "text/csv" }));
        a.download = "nifty500-screen.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      } }, "Export CSV"));
    if (!screener.sectors) { screener.sectors = d.sectors; sectorBox.replaceChildren(...[["", "All sectors"], ...d.sectors.map((s) => [s, s])].map(([v, t]) => h("option", { value: v }, t))); }
  }
  const sectorBox = h("select", { style: TAP, onchange: (e) => { q.sector = e.target.value; q.page = 0; draw(); } }, h("option", { value: "" }, "All sectors"));
  const controls = h("div", { class: "links", style: "display:flex;flex-wrap:wrap;gap:8px 16px" },
    select("Size", "segment", [["", "All"], ["large", "Large"], ["mid", "Mid"], ["small", "Small"]]),
    h("label", { style: "display:flex;flex-direction:column;max-width:100%" }, "Sector ", sectorBox),
    select("Sort by", "sort", [["surprise", "Size of move versus usual"], ["ret", "Move"], ["rel_volume", "Volume versus usual"], ["own_part", "Own move"],
      ["dist_52w_high", "Distance from 52-week high"], ["delivery_pct", "Delivery share"], ["symbol", "Name"]]));
  draw();
  return [h("h2", {}, "Screener"), controls, count, out, pager];
}

const compact = (v) => (v == null ? "–" : v >= 1e7 ? `${(v / 1e7).toFixed(1)} cr` : v >= 1e5 ? `${(v / 1e5).toFixed(1)} lakh` : v.toFixed(0));
function briefCard(b) {
  if (!b || !b.in_play.length) return null;
  const line = (r) => h("a", { class: "filing", style: "display:block;padding:10px 0", href: link(r.symbol) }, h("strong", {}, `${r.symbol} `), `${LABEL[r.segment] || ""} · own move ${signed(r.own)}`,
    r.volume_z != null && r.volume_z >= 2 ? ` · volume ${r.volume_z.toFixed(1)} spreads above the day's usual` : "", h("br"),
    h("span", { class: "dim" }, [r.usual_range ? `A usual day spans ${pct(r.usual_range.median)} (middle half ${pct(r.usual_range.low)} to ${pct(r.usual_range.high)}, last ${r.usual_range.n} days)` : "",
      r.usual_volume ? ` · usual volume ${compact(r.usual_volume.median)} shares` : "", r.meeting_next_day ? " · a board meeting is announced for the next weekday" : "",
      r.limit_day ? " · closed at a price limit" : ""].join("")));
  return [h("h2", {}, `Before ${b.next_weekday}`), h("p", { class: "dim" }, b.note), h("div", { class: "list" }, b.in_play.map(line)),
    b.unverified.length ? h("p", { class: "dim" }, `Left out because the move is too large to trust yet (likely a split, bonus or demerger not in the data): ${b.unverified.map((u) => `${u.symbol} ${signed(u.ret)}`).join(", ")}.`) : null];
}

export async function markets() {
  const d = await api("/api/m500/day").catch((e) => ({ error: e.message }));
  const brief = await api("/api/m500/brief").catch(() => null);
  if (d.error) return [back(), ...header("Nifty 500", "Every stock in the index"), card(d.error)];
  const tiles = d.segments.map((s) => stat(`${LABEL[s.segment]} caps`, `${s.down} fell · ${s.up} rose`,
    `of ${s.stocks} · median ${signed(s.median_ret)} · spread ${pct(s.dispersion)} · ${s.at_52w_high} at a 52-week high, ${s.at_52w_low} at a low`));
  return [back(), ...header("Nifty 500", `What happened on ${d.date}`), d.age_days > 3 ? h("div", { class: "card notice", role: "status" }, `These figures are ${d.age_days} days old. Run the daily refresh.`) : null,
    h("div", { class: "grid" }, tiles), h("p", { class: "links" }, h("a", { href: "#/intraday" }, "Intraday: where stocks stand now")), ...(briefCard(brief) || []),
    d.counted < d.tracked ? h("p", { class: "dim" }, `Counts ${d.counted} of the ${d.tracked} stocks tracked. The other ${d.tracked - d.counted} trade too thinly (outside the 750 most traded stocks over the past six months) and are left out of these figures.`) : "",
    h("h2", {}, "Biggest rises"), h("div", { class: "list" }, d.gainers.map(row)),
    h("h2", {}, "Biggest falls"), h("div", { class: "list" }, d.losers.map(row)),
    h("h2", {}, "Unusually large moves"), d.unusual.length ? h("div", { class: "list" }, d.unusual.map((u) =>
      h("a", { class: "filing", href: link(u.symbol) }, u.text, u.board_meeting ? " A board meeting was held that day." : "", u.filings?.length ? ` Filed that day: ${u.filings.join("; ")}.` : ""))) : card("None today."),
    ...screener(d), h("footer", {}, d.note, " Describes the day; it does not forecast, explain or recommend."),
    h("footer", {}, "Large = Nifty 100, mid = Midcap 150, small = Smallcap 250, by today's official lists.")];
}

export async function m500(symbol) {
  const d = await api(`/api/m500/stock/${encodeURIComponent(symbol)}`).catch((e) => ({ error: e.message }));
  if (d.error) return [h("a", { href: "#/markets" }, "‹ Nifty 500"), h("h1", {}, "Not found"), card(d.error)];
  const l = d.latest;
  const f = d.forecast;
  return [h("a", { href: "#/markets" }, "‹ Nifty 500"), h("h1", {}, d.symbol), h("p", { class: "sub" }, `${LABEL[d.segment] || "Unsized"} cap · ${d.sector || "no sector"} · ${d.date}`),
    d.warning ? h("div", { class: "card notice", role: "note" }, d.warning) : null,
    l.limit_day ? h("div", { class: "card notice", role: "note" }, "The close was at a price limit, so the day's range understates the move.") : null,
    h("h2", {}, "The day's move"),
    h("div", { class: "grid" }, stat("Move", signed(l.ret, 2), `close ${l.close}`), stat("Market part", signed(l.market_part, 2), "the average stock that day"),
      stat("Sector part", signed(l.sector_part, 2), `${d.sector} versus the market`), stat("Own part", signed(l.own_part, 2), "what is left")),
    h("h2", {}, "How it traded"),
    h("div", { class: "grid" }, stat("Versus usual move", times(l.surprise == null ? null : Math.abs(l.surprise)), "of its own last 60 days"), stat("Opening gap", signed(l.gap, 2), "yesterday's close to the open"),
      stat("Open to close", signed(l.intraday, 2), "inside the day"), stat("Volume", times(l.rel_volume), "of its usual"), stat("Trades", times(l.rel_trades), "of its usual"),
      stat("Close versus VWAP", signed(l.close_vs_vwap, 2), "average traded price"), stat("Delivery", l.delivery_pct == null ? "–" : `${l.delivery_pct.toFixed(0)}%`,
        l.delivery_vs_usual == null ? "" : `${l.delivery_vs_usual > 0 ? "+" : "−"}${Math.abs(l.delivery_vs_usual).toFixed(0)} points versus usual`),
      stat("52-week high", signed(l.dist_52w_high), "distance below it"), stat("52-week low", signed(l.dist_52w_low), "distance above it")),
    f ? [h("h2", {}, "Forecast: size of moves, not direction"), h("div", { class: "grid" }, stat("Busy week", pct(f.prob_above_usual, 0), "chance the next 5 days move more than usual"),
      stat("90% range, 5 days", `${pct(f.move_low_90)} to +${pct(f.move_high_90)}`, "expected price move"))] : null,
    h("h2", {}, "Last 10 days"), h("div", { class: "list" }, d.series.slice(-10).reverse().map((s) =>
      h("div", { class: "filing" }, h("strong", {}, s.date), ` · ${signed(s.ret, 2)} · ${times(s.rel_volume)} volume`))),
    h("footer", {}, "Describes what happened. Research output, not investment advice.")];
}
