"""Risk of a set of holdings from the stored correlation, forecast volatilities and betas (T-234)."""
from __future__ import annotations

import numpy as np

SHOCKS = (-0.03, -0.05)


def mix_risk(holdings: dict[str, float], values: dict, forecasts: dict) -> dict:
    """`holdings`: rupees by instrument. `values`: quant.json. `forecasts`: the 5-day entry of volatility_latest.json.
    A holding without what is needed is listed in `left_out`, and every figure is for the rest."""
    mix = values["mix"]
    at = {n: k for k, n in enumerate(mix["names"])}
    vols = forecasts.get("forecasts", {})
    used = [i for i, rupees in holdings.items() if i in at and i in vols and rupees > 0]
    out = {"as_of": values["as_of"], "left_out": sorted(set(holdings) - set(used)), "used": used}
    if not used:
        return out
    money = np.array([holdings[i] for i in used], float)
    w = money / money.sum()
    horizon = mix["horizon_days"]
    s = np.array([vols[i]["forecast_vol_annualised"] for i in used]) * np.sqrt(horizon / 252) * mix["level_multiplier"]
    corr = np.array(mix["correlation"])[np.ix_([at[i] for i in used], [at[i] for i in used])]
    cov = corr * np.outer(s, s)
    variance = float(w @ cov @ w)
    share = w * (cov @ w) / variance
    pairs = sorted(((float(corr[a, b]), used[a], used[b]) for a in range(len(used)) for b in range(a + 1, len(used))), reverse=True)
    sectors: dict[str, float] = {}
    for i, weight in zip(used, w):
        sector = values["stocks"].get(i, {}).get("sector", "Other")
        sectors[sector] = sectors.get(sector, 0.0) + float(weight)
    betas = [values["stocks"].get(i, {}).get("beta", {}).get("value") for i in used]
    covered = float(sum(weight for weight, b in zip(w, betas) if b is not None))
    out |= {"amount": float(money.sum()), "horizon_days": horizon, "typical_move": float(np.sqrt(variance)),
            "typical_move_rupees": float(np.sqrt(variance) * money.sum()),
            "risk_share": {i: float(x) for i, x in zip(used, share)}, "effective_bets": float(1 / (share ** 2).sum()),
            "sector_weights": dict(sorted(sectors.items(), key=lambda kv: -kv[1])),
            "closest_pairs": [{"a": a, "b": b, "correlation": round(c, 2)} for c, a, b in pairs[:3]],
            "shocks": [], "beta_covers": covered}
    if covered > 0.99:
        beta = float(sum(weight * b for weight, b in zip(w, betas)))
        out["shocks"] = [{"index_move": x, "mix_move": beta * x, "rupees": beta * x * float(money.sum())} for x in SHOCKS]
    return out
