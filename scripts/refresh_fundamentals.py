"""Add quarterly results published since the last run (NSE integrated filings). Existing rows are never changed.
Run: python3 scripts/refresh_fundamentals.py [NSE:TCS ...]"""
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.fundamentals import cross_validate_eps_against_yfinance, ingest_new_quarters
from nifty_analyser.data.instrument_master import get_instrument, ingestible_instrument_ids

PATHS = [DATA_RAW_DIR / "fundamentals_nifty50.parquet", DATA_RAW_DIR / "insurance_fundamentals_nifty50.parquet"]


RETRY_AFTER_SECONDS = 30


def quarters_on_file(paths) -> dict[str, set]:
    """Quarter ends already stored with usable figures, per instrument."""
    have: dict[str, set] = {}
    for path in paths:
        if path.exists():
            frame = pd.read_parquet(path)
            for iid, end in frame.loc[frame.quality_flag != "FAIL", ["instrument_id", "event_time"]].itertuples(index=False):
                have.setdefault(iid, set()).add(pd.Timestamp(end).tz_localize(None).normalize())
    return have


def implausible(old: pd.DataFrame, new: pd.DataFrame, times: float = 2.0) -> list[str]:
    """New quarters whose revenue is over ``times`` (or under 1/``times``) the quarter before: worth a look."""
    out = []
    both = pd.concat([old, new], ignore_index=True)
    both["end"] = pd.to_datetime(both.event_time, utc=True)
    for iid, g in both[both.quality_flag != "FAIL"].groupby("instrument_id"):
        g = g.sort_values("end")
        ratio = g.revenue.astype(float) / g.revenue.astype(float).shift(1)
        fresh = g.end.isin(pd.to_datetime(new.loc[new.instrument_id == iid, "event_time"], utc=True))
        for row, value in zip(g[fresh].itertuples(), ratio[fresh]):
            if value > times or value < 1 / times:
                out.append(f"{iid} quarter to {str(row.event_time)[:10]}: revenue x{value:.1f} on the quarter before")
    return out


def up_to_date(have: set, today: pd.Timestamp) -> bool:
    """True if every quarter since integrated filing began, up to the last one that has ended, is on file."""
    last = today.normalize() - pd.offsets.QuarterEnd(1, startingMonth=3)
    ends = pd.date_range("2024-12-31", last, freq=pd.offsets.QuarterEnd(startingMonth=3))
    return len(ends) > 0 and set(ends) <= have


def collect(ids, have) -> tuple[list, dict[str, str]]:
    """New usable rows per company, and why each company that could not be read failed."""
    parts, failed = [], {}
    for iid in ids:
        try:
            new = ingest_new_quarters(iid, have.get(iid, set()))
            new = new[new.quality_flag != "FAIL"]
            if len(new):
                parts.append(cross_validate_eps_against_yfinance(new, get_instrument(iid)))
        except Exception as exc:  # noqa: BLE001
            failed[iid] = str(exc)
    return parts, failed


def run(ids=None) -> int:
    have = quarters_on_file(PATHS)
    if not ids:                                  # nothing can be new for a company with no quarter missing
        today = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)
        everyone = ingestible_instrument_ids()
        ids = [i for i in everyone if not up_to_date(have.get(i, set()), today)]
        print(f"{len(everyone) - len(ids)} companies already up to date, asking about {len(ids)}")
    parts, failed = collect(ids, have)
    if failed:                                   # one slow answer should not mark the whole day failed
        time.sleep(RETRY_AFTER_SECONDS)
        more, failed = collect(list(failed), have)
        parts += more
    failed = [f"{iid}: {why}" for iid, why in failed.items()]
    added = sum(map(len, parts))
    if added:
        old = [pd.read_parquet(PATHS[0])] if PATHS[0].exists() else []
        fresh = pd.concat(parts, ignore_index=True)
        for line in implausible(old[0] if old else fresh.iloc[0:0], fresh):
            print(f"CHECK {line}")
        out = pd.concat(old + parts, ignore_index=True)
        tmp = PATHS[0].with_suffix(".tmp")
        out.to_parquet(tmp, index=False)
        tmp.replace(PATHS[0])
    print(f"quarterly results: {added} new, {len(failed)} companies failed", *failed[:5], sep="\n")
    return 1 if failed else 0          # the daily log must show a company that could not be read


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(run(sys.argv[1:]))
