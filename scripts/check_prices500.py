"""Compare 2,000 sampled stock-days of our adjusted returns with Yahoo's split-adjusted, dividend-unadjusted closes
(T-131, KR6.3, K-6). Writes reports/price_check500.json."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data.adjust import factors
from nifty_analyser.data.universe500 import members

STOCKS, DAYS, TOLERANCE = 100, 20, 0.005


def fetch(symbol: str, tries: int = 4) -> pd.DataFrame:
    """Yahoo rate-limits bursts; wait and ask again so a skip means the symbol has no data, not that we asked too fast."""
    theirs = pd.DataFrame()
    for attempt in range(tries):
        try:
            theirs = yf.Ticker(f"{symbol}.NS").history(start="2020-01-01", auto_adjust=False)
        except Exception:
            theirs = pd.DataFrame()
        if len(theirs) >= 2:
            break
        time.sleep(3 * (attempt + 1))
    return theirs


def main() -> int:
    rng = np.random.default_rng(500)
    bars = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "ret", "suspect"])
    names = sorted(members(DATA_RAW_DIR / "index_lists").symbol)
    acted = factors(json.loads((DATA_RAW_DIR / "corporate_actions.json").read_text()))
    split = sorted(set(acted.symbol) & set(names))
    picked = list(rng.choice(split, min(40, len(split)), replace=False))
    picked += list(rng.choice([n for n in names if n not in picked], STOCKS - len(picked), replace=False))
    rows, skipped, skipped_unaligned = [], [], 0
    for symbol in picked:
        theirs = fetch(symbol)
        if len(theirs) < 2:
            skipped.append(symbol)
            continue
        theirs = theirs[theirs.Volume > 0]   # a bar with no volume is a carried-forward price, not a trade
        ret = theirs.Close.pct_change()
        ret.index = ret.index.tz_localize(None).normalize()
        gap_ok = pd.Series(theirs.index.tz_localize(None).normalize(), index=ret.index)   # their previous bar's date
        gap_ok = gap_ok.shift(1)
        ours = bars[bars.symbol == symbol].dropna(subset=["ret"]).copy()
        ours["date"] = ours.event_time.dt.tz_localize(None).dt.normalize()
        ours = ours[ours.date.isin(ret.dropna().index)]
        # compare only where both sides' return spans the same two sessions (a missing bar on their side widens their return)
        prev_ours = bars[bars.symbol == symbol].sort_values("event_time").assign(d=lambda f: f.event_time.dt.tz_localize(None).dt.normalize())
        prev_ours = pd.Series(prev_ours.d.shift(1).to_numpy(), index=prev_ours.d.to_numpy())
        aligned = [bool(gap_ok.get(d) == prev_ours.get(d)) for d in ours.date]
        skipped_unaligned += int((~np.array(aligned, dtype=bool)).sum())
        ours = ours[aligned]
        take = ours.iloc[rng.choice(len(ours), min(DAYS, len(ours)), replace=False)] if len(ours) else ours
        action_days = ours[ours.date.isin(acted[acted.symbol == symbol].ex_date)]   # the days adjustment can get wrong
        for r in pd.concat([take, action_days]).drop_duplicates("date").itertuples():
            rows.append({"symbol": symbol, "date": str(r.date.date()), "ours": float(r.ret), "theirs": float(ret[r.date]),
                         "action_day": bool(r.date in set(action_days.date)), "suspect": bool(r.suspect)})
    frame = pd.DataFrame(rows)
    agree = (frame.ours - frame.theirs).abs() <= TOLERANCE
    report = {"stock_days": len(frame), "stocks": int(frame.symbol.nunique()), "skipped": skipped, "excluded_unaligned_days": skipped_unaligned,
              "agree": round(float(agree.mean()), 4), "action_days": int(frame.action_day.sum()),
              "action_days_agree": round(float(agree[frame.action_day].mean()), 4) if frame.action_day.any() else None,
              "target": 0.99, "passes": bool(agree.mean() >= 0.99),
              "worst": frame[~agree].assign(gap=lambda f: (f.ours - f.theirs).abs()).nlargest(20, "gap").drop(columns="gap").to_dict("records")}
    (PROJECT_ROOT / "reports" / "price_check500.json").write_text(json.dumps(report, indent=1))
    print({k: v for k, v in report.items() if k != "worst"})
    return 0 if report["passes"] else 1


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
