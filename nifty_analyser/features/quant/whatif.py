"""Add, trim or swap, and see the mix's figures before and after (T-272). Both sides are full recalculations."""
from __future__ import annotations

from nifty_analyser.features.quant.mix_view import mix_risk

SHOWN = ("amount", "typical_move", "typical_move_rupees", "effective_bets")


def apply(holdings: dict[str, float], changes: dict[str, float]) -> dict[str, float]:
    """`changes`: rupees added (negative to take out). A holding that reaches zero or less is gone."""
    out = dict(holdings)
    for i, v in changes.items():
        out[i] = out.get(i, 0.0) + v
    return {i: v for i, v in out.items() if v > 0}


def _summary(m: dict) -> dict | None:
    if not m.get("used"):
        return None
    loss = m.get("loss_95")
    return {k: m[k] for k in SHOWN} | {"loss_95_rupees": loss["rupees"] if loss else None, "left_out": m["left_out"]}


def compare(holdings: dict[str, float], changes: dict[str, float], values: dict, forecasts: dict) -> dict:
    after = apply(holdings, changes)
    return {"before": _summary(mix_risk(holdings, values, forecasts)), "after": _summary(mix_risk(after, values, forecasts)) if after else None}
