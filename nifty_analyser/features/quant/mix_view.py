"""Risk of a set of holdings from the stored correlation, forecast volatilities and betas (T-234)."""
from __future__ import annotations

import numpy as np

from nifty_analyser.features.quant.attribution import mix_parts
from nifty_analyser.features.quant.mix import loss_figure
from nifty_analyser.features.quant.shocks import sector_shock
from nifty_analyser.features.quant.stress_corr import overlap

SHOCKS = (-0.03, -0.05)
# Past falls to replay: label -> (last close before, last close of the fall), so the move is buy-and-hold between them.
EPISODES = {"the 2008 fall (January to October)": ("2008-01-08", "2008-10-27"), "the 2020 fall (February to March)": ("2020-02-19", "2020-03-23"),
            "4 June 2024, election count": ("2024-06-03", "2024-06-04")}


def episode_moves(returns, names, at_least: float = 0.9) -> dict[str, dict[str, float]]:
    """`returns`: daily log returns by date and stock. A stock needs `at_least` of the window's sessions, or it has no figure."""
    out = {}
    for label, (start, end) in EPISODES.items():
        window = returns.loc[(returns.index > start) & (returns.index <= end)]
        have = window.notna().sum()
        out[label] = {n: round(float(np.expm1(window[n].sum())), 4) for n in names
                      if n in window and len(window) and have[n] >= at_least * len(window)}
    return out


def replays(holdings: dict[str, float], episodes: dict) -> list[dict]:
    """What today's money in each holding would have done. Only holdings that traded then are counted, and the rest are named."""
    out = []
    for label, moves in episodes.items():
        had = {i: v for i, v in holdings.items() if i in moves and v > 0}
        money = sum(had.values())
        if not money:
            continue
        change = sum(v * moves[i] for i, v in had.items())
        out.append({"label": label, "move": change / money, "rupees": change, "covers": money / sum(holdings.values()),
                    "without": sorted(set(holdings) - set(had))})
    return out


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
    out_sectors = [s for s, _ in sorted(sectors.items(), key=lambda kv: -kv[1])]
    betas = [values["stocks"].get(i, {}).get("beta", {}).get("value") for i in used]
    covered = float(sum(weight for weight, b in zip(w, betas) if b is not None))
    loss = loss_figure(float(np.sqrt(variance)), mix["loss_k"], float(money.sum())) if "loss_k" in mix else None
    out |= {"amount": float(money.sum()), "horizon_days": horizon, "typical_move": float(np.sqrt(variance)),
            "typical_move_rupees": float(np.sqrt(variance) * money.sum()),
            "risk_share": {i: float(x) for i, x in zip(used, share)}, "effective_bets": float(1 / (share ** 2).sum()),
            "sector_weights": dict(sorted(sectors.items(), key=lambda kv: -kv[1])),
            "closest_pairs": [{"a": a, "b": b, "correlation": round(c, 2)} for c, a, b in pairs[:3]],
            "shocks": [], "beta_covers": covered, "loss_95": loss,
            "overlap": overlap(used, values.get("stress", {})),
            "sector_shocks": {s: shock for s in out_sectors if (shock := sector_shock({i: holdings[i] for i in used}, values.get("sector_slopes", {}), s, -0.05))},
            "replays": replays({i: holdings[i] for i in used}, values.get("episodes", {})),
            "day": mix_parts({i: holdings[i] for i in used}, {i: s["today"] for i, s in values["stocks"].items() if "today" in s})}
    if covered > 0.99:
        beta = float(sum(weight * b for weight, b in zip(w, betas)))
        out["shocks"] = [{"index_move": x, "mix_move": beta * x, "rupees": beta * x * float(money.sum())} for x in SHOCKS]
    return out
