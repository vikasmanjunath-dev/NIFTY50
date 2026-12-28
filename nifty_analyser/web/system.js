// System page, and the appearance choice (applied as soon as the app loads).
import { pct, h, card, stat, header } from "./ui.js";
import { holdings, saveHoldings } from "./portfolio.js";
import { get } from "./common.js";

// Light, dark, or whatever the device says.
const THEMES = [["auto", "Match this device"], ["light", "Light"], ["dark", "Dark"]];
const savedTheme = () => { try { return localStorage.getItem("theme"); } catch { return null; } };
function applyTheme(choice) {
  if (choice === "light" || choice === "dark") document.documentElement.dataset.theme = choice;
  else delete document.documentElement.dataset.theme;
}
applyTheme(savedTheme());
const appearance = () => h("select", { "aria-label": "Appearance", onchange: (e) => { applyTheme(e.target.value);
  try { localStorage.setItem("theme", e.target.value); } catch { /* this visit only */ } } },
  THEMES.map(([v, t]) => h("option", { value: v, selected: (savedTheme() || "auto") === v }, `Appearance: ${t}`)));

// Text size: the whole page scales, so spacing and touch targets grow with the letters.
const SIZES = [["normal", "Normal"], ["large", "Large"], ["larger", "Larger"]];
const savedSize = () => { try { return localStorage.getItem("textSize"); } catch { return null; } };
function applySize(choice) {
  if (choice === "large" || choice === "larger") document.documentElement.dataset.text = choice;
  else delete document.documentElement.dataset.text;
}
applySize(savedSize());
const textSize = () => h("select", { "aria-label": "Text size", onchange: (e) => { applySize(e.target.value);
  try { localStorage.setItem("textSize", e.target.value); } catch { /* this visit only */ } } },
  SIZES.map(([v, t]) => h("option", { value: v, selected: (savedSize() || "normal") === v }, `Text: ${t}`)));

function refreshCard() {
  const status = h("p", { class: "dim" }, "Fetches the latest prices and filings dates, then rebuilds the forecasts. Takes a few minutes.");
  const button = h("button", { class: "primary", type: "button" }, "Refresh data now");
  const follow = async () => {
    const s = await get("/api/refresh").catch(() => null);
    if (!button.isConnected) return;
    if (!s) { status.textContent = "Lost contact with the server."; button.disabled = false; return; }
    button.disabled = s.running;
    if (s.running) { status.textContent = "Refreshing…"; setTimeout(follow, 3000); }
    else if (s.ok != null) status.textContent = s.ok ? "Done. Open Today to see the new forecasts." : `Refresh failed: ${s.message}`;
  };
  button.addEventListener("click", async () => {
    button.disabled = true;
    const res = await fetch("/api/refresh", { method: "POST", headers: { "X-Requested-With": "nifty-web" } }).catch(() => null);
    if (!res || (!res.ok && res.status !== 409)) { status.textContent = "Could not start the refresh."; button.disabled = false; return; }
    setTimeout(follow, 500);
  });
  setTimeout(follow, 0);
  return card(button, status);
}

// Two presses, so one stray tap removes nothing. Holdings are cleared here; the journal by this computer's server.
function wipeCard() {
  const said = h("p", { class: "dim", role: "status" });
  let armed = false;
  const button = h("button", { type: "button", onclick: async () => {
    if (!armed) { armed = true; button.textContent = "Press again to remove it all"; said.textContent = "This cannot be undone."; return; }
    armed = false; button.textContent = "Remove my holdings and journal"; button.disabled = true;
    holdings.clear(); saveHoldings();
    try { for (const key of ["deskReminders", "desk.most", "desk.mute", "desk.scan", "desk.limit", "lastVisit", "filingsSeen", "desk.start", "desk.pins", "desk.recent", "desk.symbol", "desk.seen", "desk.routine", "recentStocks"]) localStorage.removeItem(key); } catch { /* storage off: nothing was kept */ }
    try { localStorage.removeItem("notes"); } catch { /* storage unavailable */ }
    const res = await fetch("/api/wipe", { method: "POST", headers: { "X-Requested-With": "nifty-web" } }).catch(() => null);
    const out = res?.ok ? await res.json() : null;
    button.disabled = false;
    said.textContent = !out ? "Holdings removed from this browser. The journal was not removed: the app's server did not answer."
      : `Holdings removed from this browser. ${out.removed} journal, trade or limit file${out.removed === 1 ? "" : "s"} removed.`
        + (out.failed.length ? ` Could not remove: ${out.failed.join(", ")}.` : "") + (out.backup_unreachable ? " The backup folder is not reachable, so copies there remain." : "");
  }, onblur: () => { armed = false; button.textContent = "Remove my holdings and journal"; } }, "Remove my holdings and journal");
  return h("div", { class: "card" }, h("p", {}, "Removes your holdings and private notes from this browser, and your decision journal, trade files and limits from this computer, including backup copies. Your watchlist and the forecast records stay."), button, said);
}

// Read-only: says which record fails its chain, and whether the backup is recent. Nothing is repaired or written.
export function recordLines(d) {
  const bad = d.ledgers.filter((l) => !l.ok), b = d.backup;
  return [!d.ledgers.length ? "No records are stored yet." : bad.length ? `${bad.length} of ${d.ledgers.length} records do not verify: ${bad.map((l) => `${l.name} (from entry ${l.first_bad_entry})`).join(", ")}. See docs/OPERATIONS.md before changing anything.`
    : `All ${d.ledgers.length} records verify.`,
  !b.set ? "No backup folder is set, so there is no second copy." : !b.reachable ? "The backup folder is not reachable." : b.newest_days == null ? "The backup folder holds no copy yet."
    : `The newest backup is ${b.newest_days === 0 ? "from today" : `${b.newest_days} day${b.newest_days === 1 ? "" : "s"} old`}.`];
}
function checkCard() {
  const said = h("div", { role: "status" });
  const button = h("button", { type: "button", onclick: async () => {
    button.disabled = true;
    said.replaceChildren(h("p", { class: "dim" }, "Checking…"));
    const d = await get("/api/records/check").catch(() => null);
    said.replaceChildren(...(d ? recordLines(d).map((t) => h("p", {}, t)) : [h("p", {}, "The check could not run. Is the app's server running?")]));
    button.disabled = false;
  } }, "Check records now");
  return h("div", { class: "card" }, button, said);
}

// A UTC stamp as this computer's own time, written year first like every other date in the app.
const localStamp = (t) => new Date(`${t}Z`).toLocaleString("sv-SE").slice(0, 16);

// The failed steps of a run, each named once; the ones a deadline stopped are said once for all, not once each.
function stepNames(failed) {
  const late = "skipped after deadline: ", names = [...new Set(failed)];
  const skipped = names.filter((x) => x.startsWith(late)).map((x) => x.slice(late.length));
  return [...names.filter((x) => !x.startsWith(late)), ...(skipped.length ? [`${late}${skipped.join(", ")}`] : [])].join(", ");
}

// " · took 3 min" from a run's two stamps; nothing when either is missing or unreadable.
function runLength(r) {
  const s = (Date.parse(r.finished) - Date.parse(r.started)) / 1000;
  return Number.isFinite(s) && s >= 0 ? ` · took ${s < 90 ? `${Math.round(s)} s` : `${Math.round(s / 60)} min`}` : "";
}

// Facts about this computer, added after the page. The published copy has none of these routes, so nothing shows there.
function computerCards() {
  const box = h("div", {});
  const add = (title, ...body) => box.append(h("h2", {}, title), ...body);
  Promise.all(["/api/disk", "/api/datacheck", "/api/version"].map((u) => get(u).catch(() => null))).then(([space, check, v]) => {
    if (space?.folders) add("Disk", space.free_gb < space.warn_gb ? h("div", { class: "card notice" }, `Only ${space.free_gb} GB free. The evening refresh will not start under ${space.min_gb} GB.`) : "",
      h("div", { class: "card" }, h("p", {}, `${space.free_gb} GB free`), space.folders.map(([name, gb]) => h("div", { class: "dim" }, `data/${name}: ${gb} GB`))));
    if (check?.files) {
      const gone = check.files.filter((f) => !f.present);
      add("Data folder check", h("details", { class: "card", open: gone.length > 0 }, h("summary", {}, gone.length ? `${gone.length} of ${check.files.length} files missing` : `All ${check.files.length} expected files are there`),
        check.files.map((f) => h("div", { class: "filing" }, h("strong", {}, f.name), " ", h("span", { class: `badge ${f.present ? "OK" : "STALE"}` }, f.present ? "present" : "missing"),
          h("div", { class: "dim" }, f.present ? `${f.file}, ${f.age_days} day${f.age_days === 1 ? "" : "s"} old` : `${f.file}. Make it with: ${f.command}`)))));
    }
    if (v?.code) add("Version", h("p", { class: "dim" }, `Code ${v.code} · pages ${v.pages} · data to ${v.data_date}`));
  });
  return box;
}

// Exchange holidays the calendar and the stale warnings skip. The published copy has no such route: the block stays away.
function holidaysCard() {
  const box = h("div"), said = h("p", { class: "dim", role: "status" });
  const draw = (dates) => {
    const save = async (next) => {
      const res = await fetch("/api/holidays", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "nifty-web" }, body: JSON.stringify({ dates: next }) }).catch(() => null);
      if (!res?.ok) { said.textContent = (res && (await res.json().catch(() => null))?.detail) || "The app's server did not accept it."; return; }
      said.textContent = "Saved.";
      draw((await res.json()).dates);
    };
    const day = h("input", { type: "date", required: true, "aria-label": "Holiday date" });
    box.replaceChildren(h("h2", {}, "Exchange holidays"), h("p", { class: "dim" }, "Days NSE is shut, from its published list. They are skipped when counting missed sessions."),
      h("form", { class: "controls", onsubmit: (e) => { e.preventDefault(); save([...dates, day.value]); } }, day, h("button", { class: "primary" }, "Add holiday")), said,
      h("div", { class: "list" }, dates.length ? dates.map((d) => h("div", { class: "filing holding" }, h("strong", {}, d),
        h("button", { type: "button", class: "plain", "aria-label": `Remove holiday ${d}`, onclick: () => save(dates.filter((x) => x !== d)) }, "Remove"))) : h("div", { class: "empty" }, "No holidays entered.")));
  };
  get("/api/holidays").then((r) => draw(r.dates)).catch(() => {});
  return box;
}

function stepTimes(b) {
  if (!b || !b.runs) return card("No timed weekday run yet, so the usual run time is not established.");
  return h("div", { class: "card" }, h("p", {}, b.established ? `95th percentile of the last ${b.runs} weekday runs: ${Math.round(b.total_p95_min)} min (limit ${b.budget_min}).`
    : `Not established: ${b.runs} of ${b.needed} timed weekday runs. Figures so far only.`),
    h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Step"), h("th", {}, "p95 seconds"))),
      h("tbody", {}, Object.entries(b.steps_p95).slice(0, 8).map(([k, v]) => h("tr", {}, h("td", { style: "overflow-wrap:anywhere" }, k), h("td", {}, v.toFixed(1)))))));
}

export async function system() {
  const d = await get("/api/system");
  return [...header("System", "Health and records"),
    h("div", { class: "grid" }, h("div", { class: "card stat" }, h("small", {}, "Serving state"), h("b", {}, h("span", { class: `badge ${d.health.state}` }, d.health.state)),
      h("small", {}, (d.health.reasons || []).join("; ") || "No active alerts")),
      stat("Forecasts", d.forecast_status, ""), d.public ? "" : stat("Audit log", d.audit_ok ? "Intact" : "BROKEN", `${d.audit_entries} entries`)),
    h("h2", {}, "Appearance"), h("div", { class: "controls" }, appearance(), textSize()),
    holidaysCard(),
    h("h2", {}, "Data sources"), h("div", { class: "list" }, d.sources.map((s) => h("div", { class: "filing" },
      h("strong", {}, s.source), " ", h("span", { class: `badge ${s.late ? "STALE" : "OK"}` }, s.newest == null ? "missing" : s.late ? "behind" : "current"),
      h("div", { class: "dim" }, s.newest == null ? `Get it with: ${s.refresh_with}` : `newest ${s.newest}, ${s.age_days} day${s.age_days === 1 ? "" : "s"} ago${s.behind?.length ? ` · ${s.behind.length} stocks older than that: ${s.behind.join(", ")}` : ""}${s.late ? ` · update with: ${s.refresh_with}` : ""}`)))),
    h("h2", {}, "Oddities in recent prices"), d.anomalies == null ? h("p", { class: "dim" }, "Could not read the price store.")
      : h("div", { class: "card" }, h("p", {}, d.anomalies.length ? `${d.anomalies.length} in the last 30 sessions` : "None in the last 30 sessions"),
        d.anomalies.slice(0, 8).map((x) => h("div", { class: "dim" }, `${x.date} · ${x.stock.split(":").pop()} · ${x.kind}`))),
    d.missed.length ? h("div", { class: "card notice" }, `No forecast was saved for ${d.missed.length} trading day${d.missed.length === 1 ? "" : "s"}: ${d.missed.join(", ")}. Gaps cannot be filled afterwards.`) : "",
    h("h2", {}, "Update"), refreshCard(),
    d.public ? "" : d.runs.length ? h("div", { class: "list" }, d.runs.map((r) => h("div", { class: "filing" }, h("span", { class: `badge ${r.ok ? "OK" : "RED"}` }, r.ok ? "ok" : "failed"),
      ` ${String(r.started).replace("T", " ")}`, runLength(r), r.failed?.length ? h("span", { class: "dim" }, ` · ${stepNames(r.failed)}`) : ""))) : h("p", { class: "dim" }, "No refresh has been logged yet."),
    d.public ? "" : [h("h2", {}, "Update run time"), stepTimes(d.budget)],
    d.public ? "" : [h("h2", {}, "Recent activity"), h("div", { class: "list" }, d.recent.length ? d.recent.map((e) => h("div", { class: "filing" },
      h("strong", {}, e.kind.replaceAll("_", " ")), h("span", { class: "dim" }, ` · ${new Date(`${e.time}Z`).toLocaleString("en-IN")}`))) : h("div", { class: "empty" }, "Nothing logged yet."))],
    h("h2", {}, "Forward records"), h("div", { class: "list" }, Object.entries(d.ledger_entries).map(([k, v]) =>
      h("div", { class: "filing" }, h("strong", {}, k.replaceAll("_", " ")), ` · ${v} entries`))),
    h("p", {}, h("a", { href: "/api/backup", download: "" }, "Download a backup of these records")),
    h("h2", {}, "Records"), checkCard(), h("h2", {}, "Your data"), wipeCard(), h("p", {}, h("a", { href: "#/trades" }, "Trade book"), " · ", h("a", { href: "#/limits" }, "Your limits"), " · ", h("a", { href: "#/journal" }, "Decision journal")),
    h("h2", {}, "Forward scorecard"), Object.keys(d.scorecard).length ? h("div", { class: "grid" }, Object.entries(d.scorecard).map(([n, s]) =>
      stat(`${n}-day, new data only`, s.auc == null ? "–" : s.auc.toFixed(3),
        `AUC (0.5 is chance) · ${pct(s.accuracy, 0)} right of ${s.n} from ${s.dates || 1} date${(s.dates || 1) === 1 ? "" : "s"}${s.coverage_90 == null ? "" : ` · ${pct(s.coverage_90, 0)} in range`}`)))
      : card("No forecast has matured yet. Scores appear once each forecast's horizon has passed."),
    h("p", {}, h("a", { href: "#/record" }, "Compare with the baseline on the live record"))];
}
