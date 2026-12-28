"""Adjusted bars for every stock that was ever in the liquidity universe or is an index member today, with segment,
sector, limit-day and quarantine flags: data/processed/bars500.parquet (T-129, T-130, T-132, T-133).

Exits 1 when fewer than 95% of index members have a bar on the latest date (T-134)."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.data.timestamps import write_text_atomic
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.data.adjust import adjust, events, factors, rename_dated
from nifty_analyser.data.bhav500 import load
from nifty_analyser.data.universe500 import is_fund, limit_day, liquid_universe, members

NEEDED = 0.95


def build() -> pd.DataFrame:
    raw = load(DATA_RAW_DIR / "bhav500")
    changes = pd.read_csv(DATA_RAW_DIR / "symbol_changes.csv", skipinitialspace=True)
    changes.columns = [c.strip() for c in changes.columns]
    changes = pd.DataFrame({"old": changes["OLD SYMBOL"].str.strip(), "new": changes["NEW SYMBOL"].str.strip(),
                            "effective": pd.to_datetime(changes["EFFECTIVE DATE"].str.strip(), format="%d-%b-%Y", errors="coerce")}).dropna()
    raw_actions = json.loads((DATA_RAW_DIR / "corporate_actions.json").read_text())
    bars = rename_dated(raw, changes, "event_time").drop_duplicates(["symbol", "event_time"], keep="first")   # EQ sorts before a same-day BE
    table = factors(raw_actions).assign(event_time=lambda f: f.ex_date.dt.tz_localize("Asia/Kolkata"))
    table = rename_dated(table, changes, "event_time").drop(columns="event_time").drop_duplicates()
    marked = events(raw_actions)
    bars = adjust(bars, table, marked)
    now = members(DATA_RAW_DIR / "index_lists")
    etf = set(pd.read_csv(DATA_RAW_DIR / "etf_list.csv", skipinitialspace=True).rename(columns=str.strip)["Symbol"].str.strip())
    listed = pd.read_csv(DATA_RAW_DIR / "equity_list.csv", skipinitialspace=True).rename(columns=str.strip)
    isin = dict(zip(listed.SYMBOL.str.strip(), listed["ISIN NUMBER"].str.strip()))
    funds = {s for s in bars.symbol.unique() if is_fund(s, etf, isin)}
    liquid = liquid_universe(bars[~bars.symbol.isin(funds)]).stack()
    liquid = liquid[liquid].index
    bars = bars[bars.symbol.isin(set(liquid.get_level_values("symbol")) | set(now.symbol))].copy()
    bars["in_universe"] = pd.MultiIndex.from_arrays([bars.event_time, bars.symbol]).isin(liquid)
    bars["limit_day"] = limit_day(bars)
    return bars.merge(now[["symbol", "segment", "sector"]], on="symbol", how="left")


def coverage(bars: pd.DataFrame, symbols) -> tuple[float, list[str]]:
    have = set(bars[bars.event_time == bars.event_time.max()].symbol)
    missing = sorted(set(symbols) - have)
    return 1 - len(missing) / len(set(symbols)), missing


def main() -> int:
    bars = build()
    out = DATA_PROCESSED_DIR / "bars500.parquet"
    tmp = out.with_suffix(".tmp")
    bars.to_parquet(tmp, index=False, compression="zstd")
    tmp.replace(out)
    write_text_atomic(DATA_PROCESSED_DIR / "suspect500.csv", bars[bars.suspect][["symbol", "event_time", "ret", "segment"]].to_csv(index=False))   # quarantined days
    now = members(DATA_RAW_DIR / "index_lists")
    share, missing = coverage(bars, now.symbol)
    print(f"rows {len(bars)} stocks {bars.symbol.nunique()} latest {bars.event_time.max().date()} suspect {int(bars.suspect.sum())} big {int(bars.big_move.sum())} "
          f"limit days {int(bars.limit_day.sum())} coverage {share:.1%} missing {missing[:10]}")
    return 0 if share >= NEEDED else 1


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
