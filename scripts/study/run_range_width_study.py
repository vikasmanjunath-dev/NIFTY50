"""T-038: the 20-day 90% range held 85% in the replayed year. Rule, written before the first run:
select on dates whose outcome ended before 2025-11-01; a candidate qualifies if its 90% coverage is closer to 90% than the
current method and its tail pinball loss is no more than 0.5% worse; take the qualifier with the lowest loss, then adopt it
only if it also beats the current method on both counts from 2025-11-01 (one look). Run after run_vol_forecast_v2.py."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_PROCESSED_DIR, REPORTS_DIR
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.models.ranges import adaptive_ranges, pinball, walk_forward_ranges

H, SPLIT = 20, "2025-11-01"
if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    bars = load_universe_bars().sort_values(["instrument_id", "event_time"])
    g = bars.groupby("instrument_id")
    bars["ret"] = np.log(g.close.shift(-H) / bars.close)
    bars["end"] = g.event_time.shift(-H)
    d = pd.read_parquet(DATA_PROCESSED_DIR / f"vol_oos_h{H}.parquet").merge(
        bars[["instrument_id", "event_time", "ret", "end"]], on=["instrument_id", "event_time"]).dropna(subset=["ret", "r"])
    d = d.sort_values("event_time").reset_index(drop=True)
    dates, ret, scale = d.event_time.to_numpy(), d.ret.to_numpy(), np.exp(d.r.to_numpy())
    uniq = np.unique(dates)


    def rolling(window):
        z, out = ret / scale, np.full((len(ret), 4), np.nan)
        for i in range(250, len(uniq)):
            past = z[(dates < uniq[i - H]) & (dates >= uniq[max(0, i - H - window)])]
            now = dates == uniq[i]
            out[now] = np.outer(scale[now], np.quantile(past, (0.05, 0.25, 0.75, 0.95)))
        return out


    candidates = {"current: all history": walk_forward_ranges(dates, ret, scale, H), "last 500 days": rolling(500),
                  "last 250 days": rolling(250), "adaptive": adaptive_ranges(dates, ret, scale, H)[0],
                  "all history, 3%-97%": walk_forward_ranges(dates, ret, scale, H, levels=(0.03, 0.25, 0.75, 0.97))}
    cut = pd.Timestamp(SPLIT, tz="Asia/Kolkata")
    parts = {"select": (d.end < cut).to_numpy(), "confirm": (d.event_time >= cut).to_numpy()}


    def measure(q, m):
        m = m & ~np.isnan(q[:, 0])
        return {"n": int(m.sum()), "coverage_90": round(float(((ret >= q[:, 0]) & (ret <= q[:, 3]))[m].mean()), 4),
                "tail_loss_bps": round(1e4 * (pinball(ret[m], q[m, 0], 0.05) + pinball(ret[m], q[m, 3], 0.95)), 3)}


    out = {name: {part: measure(q, m) for part, m in parts.items()} for name, q in candidates.items()}
    base = out["current: all history"]
    gap = lambda r: abs(r["coverage_90"] - 0.9)
    passing = [n for n, r in out.items() if gap(r["select"]) < gap(base["select"]) and r["select"]["tail_loss_bps"] <= 1.005 * base["select"]["tail_loss_bps"]]
    best = min(passing, key=lambda n: out[n]["select"]["tail_loss_bps"], default=None)
    adopt = bool(best and gap(out[best]["confirm"]) < gap(base["confirm"]) and out[best]["confirm"]["tail_loss_bps"] <= base["confirm"]["tail_loss_bps"])
    result = {"horizon_days": H, "split": SPLIT, "candidates": out, "selected": best, "adopt": adopt}
    (REPORTS_DIR / "range_width_study.json").write_text(json.dumps(result, indent=1))
    for name, r in out.items():
        print(f"{name:22s}", *(f"{p}: cov={v['coverage_90']:.3f} loss={v['tail_loss_bps']}" for p, v in r.items()))
    print("selected:", best, "| adopt:", adopt)
