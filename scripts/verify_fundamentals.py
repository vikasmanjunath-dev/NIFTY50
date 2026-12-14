"""Re-read stored quarters from the filings themselves and report (or correct) any figure that disagrees.
Run: python3 scripts/verify_fundamentals.py [--fix] [--restated] [--since 2024-03-31] [NSE:TCS ...]
With --fix the file is first copied to fundamentals_nifty50.before_verify.parquet."""
import shutil
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.fundamentals import (fetch_financial_results_list, fetch_integrated_results_list,
                                              first_usable_per_quarter)
from nifty_analyser.data.instrument_master import get_instrument, ingestible_instrument_ids

PATH = DATA_RAW_DIR / "fundamentals_nifty50.parquet"
FIGURES = ("revenue", "profit", "eps_basic")


def differs(stored, read) -> bool:
    if pd.isna(stored) or pd.isna(read):
        return pd.isna(stored) != pd.isna(read)
    return abs(stored - read) > 0.005 * max(abs(read), 1.0)


def filings_since(instrument_id: str, since: pd.Timestamp) -> pd.DataFrame:
    """Both of NSE's lists for one company, oldest filing first within each quarter."""
    symbol = get_instrument(instrument_id).symbol
    lists = [f for f in (fetch_financial_results_list(symbol), fetch_integrated_results_list(symbol)) if not f.empty]
    if not lists:
        return pd.DataFrame()
    filings = pd.concat([f[["to_date", "filing_timestamp", "consolidated", "xbrl"]] for f in lists], ignore_index=True)
    return filings[filings.to_date >= since].sort_values(["to_date", "filing_timestamp"])


def restated(instrument_id: str, filings: pd.DataFrame) -> list[str]:
    """Quarters where the latest filing states other figures than the first. The first stays on file: it is what
    was known at the time."""
    out = []
    for end, group in (filings.groupby("to_date") if len(filings) else []):
        if len(group) < 2:
            continue
        rows = [first_usable_per_quarter(instrument_id, group.iloc[[i]]) for i in range(len(group))]
        rows = [r for r in rows if len(r)]
        if len(rows) < 2:
            continue
        first, last = rows[0].iloc[0], rows[-1].iloc[0]
        wrong = [f"{c} {first[c]:.6g} -> {last[c]:.6g}" for c in FIGURES if differs(first[c], last[c])]
        if wrong:
            out.append(f"{instrument_id} {str(end.date())} restated later: " + "; ".join(wrong))
    return out


def check(instrument_id: str, stored: pd.DataFrame, since: pd.Timestamp) -> tuple[pd.DataFrame, list[str]]:
    """Rows to replace (re-read from the filing) and one line per disagreement or unverifiable quarter."""
    filings = filings_since(instrument_id, since)
    if filings.empty:
        return stored.iloc[0:0], []
    read = first_usable_per_quarter(instrument_id, filings)
    ends = pd.to_datetime(read.event_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    replace, notes = [], []
    mine = stored.assign(end=pd.to_datetime(stored.event_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d"))
    for end, rows in mine[mine.end >= str(since.date())].groupby("end"):
        match = read[ends == end]
        if match.empty:
            notes.append(f"{instrument_id} {end}: no filing states this quarter on its own")
            continue
        old, new = rows.sort_values("available_time").iloc[0], match.iloc[0]
        wrong = [f"{c} {old[c]:.6g} -> {new[c]:.6g}" for c in FIGURES if differs(old[c], new[c])]
        if old.consolidated != new.consolidated:
            wrong.append(f"basis {old.consolidated} -> {new.consolidated}")
        if wrong:
            notes.append(f"{instrument_id} {end}: " + "; ".join(wrong))
            replace.append(match.iloc[[0]])
    return (pd.concat(replace, ignore_index=True) if replace else stored.iloc[0:0]), notes


def apply(stored: pd.DataFrame, corrected: pd.DataFrame) -> pd.DataFrame:
    """Every stored row of a corrected quarter gives way to the re-read one."""
    def keys(frame):
        ends = pd.to_datetime(frame.event_time, utc=True)
        return pd.MultiIndex.from_arrays([frame.instrument_id, ends])
    return pd.concat([stored[~keys(stored).isin(keys(corrected))], corrected], ignore_index=True)


def run(argv) -> int:
    fix = "--fix" in argv
    since = pd.Timestamp(argv[argv.index("--since") + 1] if "--since" in argv else "2024-03-31")
    ids = [a for a in argv if a.startswith("NSE:")] or ingestible_instrument_ids()
    stored = pd.read_parquet(PATH)
    corrected, total, failed = [], 0, []
    for iid in ids:
        try:
            rows, notes = check(iid, stored[stored.instrument_id == iid], since)
        except Exception as exc:  # noqa: BLE001
            failed.append(iid)
            print(f"{iid}: could not check ({exc})", flush=True)
            continue
        total += len(notes)
        if "--restated" in argv:
            notes = notes + restated(iid, filings_since(iid, since))
        for line in notes:
            print(line, flush=True)
        if len(rows):
            corrected.append(rows)
    if fix and corrected:
        shutil.copy2(PATH, PATH.with_suffix(".before_verify.parquet"))
        tmp = PATH.with_suffix(".tmp")
        apply(stored, pd.concat(corrected, ignore_index=True)).to_parquet(tmp, index=False)
        tmp.replace(PATH)
    print(f"checked {len(ids) - len(failed)} companies: {total} findings, {sum(map(len, corrected))} rows "
          f"{'corrected' if fix else 'would change'}, {len(failed)} not checked")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
