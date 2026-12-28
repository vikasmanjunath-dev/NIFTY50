// Shared building blocks: DOM helper, cards, charts, formatting and CSV export.
// All text is added as text nodes, never as markup: filing text from outside is untrusted.

// A true minus sign, as the signed figures use, and no "-0.0".
export const pct = (v, d = 1) => (v == null ? "–" : `${(v * 100).toFixed(d).replace(/^-(?=0(\.0+)?$)/, "").replace("-", "−")}%`);

// Browser storage may be unavailable or damaged; either way the answer is an empty list.
export const storedList = (key) => { try { const v = JSON.parse(localStorage.getItem(key)); return Array.isArray(v) ? v : []; } catch { return []; } };

// A page's filters kept in its address, so reload, back and a copied link restore them. Unknown keys and overlong values are dropped.
export function readView(arg, keys) {
  const given = new URLSearchParams(arg || "");
  return Object.fromEntries(keys.filter((k) => given.get(k) && given.get(k).length <= 80).map((k) => [k, given.get(k)]));
}
export function writeView(page, values) {
  const query = new URLSearchParams(Object.entries(values).filter(([, v]) => v !== "" && v !== 0 && v != null)).toString();
  history.replaceState(null, "", `#/${page}${query ? `/${encodeURIComponent(query)}` : ""}`);
}

export function h(tag, attrs = {}, ...children) {
  const svg = ["svg", "path", "line", "text", "polyline"].includes(tag);
  const el = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k.startsWith("aria-") && v != null) el.setAttribute(k, v); // "true"/"false" as text
    else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...children.flat(Infinity).filter((c) => c != null && c !== false));
  return el;
}

export const card = (...c) => h("div", { class: "card" }, ...c);

export const stat = (label, value, note) => h("div", { class: "card stat" }, h("small", {}, label), h("b", {}, value), h("small", {}, note || ""));

export const header = (title, sub) => [h("h1", {}, title), h("p", { class: "sub" }, sub)];

export function chart(series, labels, format) {
  const W = Math.max(300, Math.min(800, innerWidth - 68)), H = 240, L = 52, R = 8, T = 10, B = 22;
  const all = series.flatMap((s) => s.values);
  let lo = Math.min(...all), hi = Math.max(...all);
  const pad = (hi - lo || 1) * 0.08; lo -= pad; hi += pad;
  const x = (i) => L + (i / Math.max(labels.length - 1, 1)) * (W - L - R);
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const readout = h("div", { class: "readout" });
  const cursor = h("line", { class: "cursor", y1: T, y2: H - B, x1: -9, x2: -9 });
  let at = labels.length - 1;
  const show = (i) => {
    at = i;
    cursor.setAttribute("x1", x(i)); cursor.setAttribute("x2", x(i));
    readout.textContent = `${labels[i]} · ${series.map((s) => `${s.name ? s.name + " " : ""}${format(s.values[i])}`).join(" · ")}`;
  };
  const svg = h("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": series.map((s) => s.name || "Closing price").join(", ") },
    [0, 0.5, 1].map((f) => { const v = lo + f * (hi - lo); return [h("line", { class: "grid-line", x1: L, x2: W - R, y1: y(v), y2: y(v) }),
      h("text", { x: 0, y: y(v) + 4 }, format(v))]; }),
    series.map((s, k) => h("polyline", { class: k ? "line second" : "line", points: s.values.map((v, i) => `${x(i)},${y(v)}`).join(" ") })),
    h("text", { x: L, y: H - 4 }, labels[0]), h("text", { x: W - R, y: H - 4, "text-anchor": "end" }, labels.at(-1)), cursor);
  svg.addEventListener("pointermove", (e) => {
    const box = svg.getBoundingClientRect();
    const i = Math.round((((e.clientX - box.left) / box.width) * W - L) / (W - L - R) * (labels.length - 1));
    show(Math.max(0, Math.min(labels.length - 1, i)));
  });
  svg.setAttribute("tabindex", "0"); // arrow keys step through points; Home and End jump
  svg.addEventListener("keydown", (e) => {
    const to = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: labels.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    show(Math.max(0, Math.min(labels.length - 1, to)));
  });
  show(labels.length - 1);
  readout.setAttribute("role", "status");
  // The same figures as text, built when first opened: a chart alone gives a screen reader or a copy nothing to work with.
  const table = h("div", { class: "figures", tabindex: 0 });
  const figures = h("details", { ontoggle: () => { if (figures.open && !table.firstChild) table.append(h("table", {},
    h("thead", {}, h("tr", {}, ["When", ...series.map((s) => s.name || "Value")].map((c) => h("th", { scope: "col" }, c)))),
    h("tbody", {}, labels.map((l, i) => h("tr", {}, [l, ...series.map((s) => format(s.values[i]))].map((c) => h("td", {}, c))))))); } },
    h("summary", {}, "Show figures"), table);
  return h("div", {}, readout, svg, figures);
}

export const legend = (a, b) => h("div", { class: "legend" }, h("span", {}, h("i", { style: "background:var(--accent)" }), a),
  h("span", {}, h("i", { style: "background:var(--orange)" }), b));

// A chance at or above this counts as "busier than usual" everywhere: the meter, the Today headline and its wording.
export const BUSY = 0.6;
export const meter = (p) => h("span", { class: "meter" }, h("i", {}, h("b", { class: p >= BUSY ? "high" : "", style: `width:${p * 100}%` })), pct(p, 0));

export const range = (f) => (f && f.move_low_90 != null ? `${pct(f.move_low_90)} to +${pct(f.move_high_90)}` : "–");

// The leading byte-order mark tells Excel the file is UTF-8.
// Spreadsheet apps run cells that start with =, +, - or @ as formulas; prefix text cells so they stay text.
export const csvCell = (v) => { const s = String(v ?? ""); return `"${(typeof v === "string" && /^[=+\-@\t\r]/.test(s) ? "'" + s : s).replaceAll('"', '""')}"`; };

// Where the figures came from and what day they stand at, as the first rows of a file that will travel on its own.
export const csvHead = (source, asOf) => [["source", source], ["as_of", asOf || "not stated"], []];
// The exchange changed closing times on these days. A "usual" built from earlier sessions that reach back past one mixes both (docs/STATE.md).
const CLOSE_CHANGES = ["2026-08-03", "2026-12-07"];
export function regimeNote(day, sessions) {
  const since = (from) => { let n = 0; for (let t = Date.parse(from); t < Date.parse(day); t += 864e5) n += new Date(t).getUTCDay() % 6 ? 1 : 0; return n; };
  return CLOSE_CHANGES.some((c) => day >= c && since(c) < sessions)   // weekdays: holidays are not known here
    ? "Closing times changed: from 3 August to 4 December 2026 continuous trading in futures and options stocks ended at 15:15, and from 7 December it ends at 15:30. The usual volume here includes sessions under different times." : "";
}
export function download(name, rows, head = []) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + [...head, ...rows].map((r) => r.map(csvCell).join(",")).join("\n")], { type: "text/csv" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

// Breadth card: one bar per group (green share up, red share down, the rest flat or missing). The numbers sit in text beside the bar, so colour is never the only carrier.
// rows: [{label, up, down, total, facts}]; words: [word for up, word for down].
export function breadthCard(title, rows, words = ["up", "down"]) {
  return h("section", { class: "card breadth" }, h("h2", {}, title), rows.map((r) => {
    const n = Math.max(r.total, 1);
    return h("div", { class: "brow" }, h("strong", {}, r.label),
      h("div", { class: "advbar", role: "img", "aria-label": `${r.label}: ${r.up} ${words[0]}, ${r.down} ${words[1]} of ${r.total}` },
        h("i", { class: "up", style: `width:${(r.up / n) * 100}%` }), h("i", { class: "dn", style: `width:${(r.down / n) * 100}%` })),
      h("span", { class: "nums" }, h("b", {}, `${r.up} ${words[0]}`), " · ", h("b", {}, `${r.down} ${words[1]}`)), h("span", { class: "dim facts" }, r.facts));
  }));
}

// Every data call goes through these two, so a reader never sees the browser's own words ("Failed to fetch", "Unexpected token").
// A server that does not answer stays a TypeError: the router treats that as offline and looks again by itself.
export const reach = (path, init) => fetch(path, init).catch(() => { throw new TypeError("The app's server did not answer."); });
export const readJson = (res) => res.json().catch(() => { throw new Error("The server's reply could not be read. Try again."); });
// A page's own error card is for what the server said. A server that did not answer goes on to the router, which retries by itself.
export const pageError = (e) => { if (e instanceof TypeError) throw e; return { error: e.message }; };

// A plain text block for reporting a wrong figure. It is copied to the clipboard and goes nowhere by itself.
export const reportText = (r) => `Wrong figure\nPage: ${r.address}\nTitle: ${r.title || "-"}\nAs of: ${r.asOf || "-"}\nFigure: ${r.value || "(write which number is wrong)"}\nWhat it should be, and your source:\n`;
export function reportButton(context) {
  const said = h("div", { role: "status" });
  // Read on press: the text the reader had selected is the figure in question.
  let chosen = "";
  const button = h("button", { type: "button", onpointerdown: () => { chosen = String(getSelection()).trim().slice(0, 200); }, onclick: async () => {
    const text = reportText({ ...context(), value: chosen || String(getSelection()).trim().slice(0, 200) });
    try { await navigator.clipboard.writeText(text); said.textContent = "Copied. Paste it into your message; nothing was sent."; }
    catch { said.replaceChildren(h("textarea", { rows: 7, readonly: true, "aria-label": "Report text to copy", style: "width:100%;font:inherit" }, text)); }
  } }, "Report a wrong figure");
  return h("div", { class: "noprint" }, h("p", { class: "dim" }, "Select a number first to include it."), button, said);
}
