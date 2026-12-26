"""Which multiple of mix volatility gives the 5-day loss passed 1 time in 20 (T-270). Rule: docs/QUANT_RULE.md.
Writes reports/mixvar_study.json. Run: python3 scripts/run_mixvar_study.py"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.eval.mix_risk import past_multiplier
from nifty_analyser.eval.var_backtest import block_interval
from nifty_analyser.features.quant.mix import past_quantile

spec = importlib.util.spec_from_file_location("cov_study", ROOT / "scripts" / "run_cov_study.py")
cov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cov)
H, LEVEL = 5, 0.05


def judge(days: dict, window: tuple[str, str]) -> dict:
    """`days`: date -> (realised move of each mix, {method: forecast volatility}), from run_cov_study.per_date."""
    dates = pd.DatetimeIndex(sorted(days))
    raw = pd.Series([float(np.mean((days[d][0] / days[d][1]["ewma"]) ** 2)) for d in dates], index=dates)
    mult = past_multiplier(raw, H)
    z = [days[d][0] / (days[d][1]["ewma"] * mult[d]) if np.isfinite(mult[d]) else np.array([]) for d in dates]
    first = int(mult.notna().argmax())
    quant = pd.Series(np.nan, index=dates)
    quant.iloc[first:] = past_quantile(z[first:], dates[first:], H).to_numpy()
    fixed = lambda k: pd.Series(k, index=dates)
    methods = {"normal_uncorrected": ("sample_250", fixed(1.0), fixed(1.645)), "normal": ("ewma", mult, fixed(1.645)),
               "student5": ("ewma", mult, fixed(1.561)), "past_quantile": ("ewma", mult, quant)}
    out = {}
    for name, (kind, level, k) in methods.items():
        rate, pinball = {}, {}
        for d in dates[(dates >= window[0]) & (dates <= window[1])]:
            q = -k[d] * level[d] * days[d][1][kind]
            if not np.isfinite(q).all():
                continue
            move = days[d][0]
            rate[d] = float(np.mean(move < q))
            pinball[d] = float(np.mean((LEVEL - (move < q)) * (move - q)))
        r = pd.Series(rate)
        lo, hi = block_interval(r.to_numpy(), block=H, level=0.90)
        out[name] = {"breach_rate": round(float(r.mean()), 4), "interval_90": [round(lo, 4), round(hi, 4)], "dates": len(r),
                     "pinball_bp": round(float(np.mean(list(pinball.values()))) * 1e4, 3), "k_latest": round(float(k.dropna().iloc[-1]), 3)}
    good = [n for n, m in out.items() if n != "normal_uncorrected" and m["interval_90"][0] <= LEVEL <= m["interval_90"][1]]
    return {"methods": out, "adopted": min(good, key=lambda n: out[n]["pinball_bp"]) if good else None}


def main() -> None:
    vol, sectors = cov.load(H)
    end = cov.loss.WINDOWS["confirm"][1]
    r = cov.loss.load_returns()                                                # stops before the holdout
    result = judge(cov.per_date(r, vol.loc[:end], sectors), cov.loss.WINDOWS["confirm"])
    report = {"rule_sha256": hashlib.sha256((ROOT / "docs" / "QUANT_RULE.md").read_bytes()).hexdigest(), "data_end": str(r.index.max().date())} | result
    (ROOT / "reports" / "mixvar_study.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
