// Position-size arithmetic for a chosen rupee risk. Local only: the hosted export removes this file.
import { card, h, pct } from "./ui.js";

// `spread` is the next-day high-to-low band's upper figure as log(high/low); `multiple` scales it to the move you allow for.
export function sizeFor({ risk, multiple, price, spread, capital }) {
  if (![risk, multiple, price, spread].every((v) => Number.isFinite(v) && v > 0)) return null;
  const perShare = price * Math.expm1(spread) * multiple;
  let shares = Math.floor(risk / perShare + 1e-9); // floating point must not cost a whole share
  const capped = Number.isFinite(capital) && capital > 0 && shares * price > capital;
  if (capped) shares = Math.floor(capital / price + 1e-9);
  return { perShare, shares, value: shares * price, atRisk: shares * perShare, capped, gapLoss: shares * price * 0.05 };
}

// Share of past sessions whose opening gap alone, either way, was wider than `distance` (a fraction of price).
export const gapShare = (gaps, distance) => (gaps?.length ? gaps.filter((g) => g > distance).length / gaps.length : null);

const rupees = (v) => `₹${Math.round(v).toLocaleString("en-IN")}`;

export function sizeCard(price, spread, asOf, gaps) {
  const field = (label, value, step, hint) => h("input", { type: "number", min: "0", step, value, "aria-label": label, title: label, placeholder: hint });
  const risk = field("Rupees you are prepared to lose", "", "any", "e.g. 5000"), multiple = field("Times the likely spread", "1", "0.25", "1"),
    capital = field("Most to invest (optional)", "", "any", "optional");
  const out = h("p", { role: "status" }, "Enter the amount you are prepared to lose.");
  const update = () => {
    const r = sizeFor({ risk: Number(risk.value), multiple: Number(multiple.value), price, spread, capital: Number(capital.value) });
    out.textContent = !r ? "Enter the amount you are prepared to lose."
      : `${r.shares} shares (${rupees(r.value)}). A move of ${rupees(r.perShare)} a share would lose about ${rupees(r.atRisk)}.${r.capped ? " Limited by your investment cap." : ""} A 5% gap against you would lose about ${rupees(r.gapLoss)}.`;
    const share = r && gapShare(gaps, r.perShare / price);
    if (share != null) out.textContent += ` In the past year the opening gap alone was wider than this distance on ${pct(share)} of days.`;
  };
  for (const el of [risk, multiple, capital]) el.addEventListener("input", update);
  return card(h("div", { class: "controls" }, h("label", {}, "Risk ₹ ", risk), h("label", {}, "× spread ", multiple), h("label", {}, "Cap ₹ ", capital)), out,
    h("p", { class: "dim" }, `Arithmetic only, from the ${asOf} close of ${rupees(price)} and a wide-day spread of ${pct(Math.expm1(spread))}. Not a recommendation to trade. Prices can jump past any level, so you can lose more than you enter.`));
}
