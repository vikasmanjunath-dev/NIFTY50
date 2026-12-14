"""Add quarterly results published since the last run (NSE integrated filings). Existing rows are never changed.
Run: python3 scripts/refresh_fundamentals.py [NSE:TCS ...]"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.fundamentals import cross_validate_eps_against_yfinance, ingest_new_quarters
from nifty_analyser.data.instrument_master import get_instrument, ingestible_instrument_ids

PATHS = [DATA_RAW_DIR / "fundamentals_nifty50.parquet", DATA_RAW_DIR / "insurance_fundamentals_nifty50.parquet"]


def quarters_on_file(paths) -> dict[str, set]:
    """Quarter ends already stored with usable figures, per instrument."""
    have: dict[str, set] = {}
    for path in paths:
        if path.exists():
            frame = pd.read_parquet(path)
            for iid, end in frame.loc[frame.quality_flag != "FAIL", ["instrument_id", "event_time"]].itertuples(index=False):
                have.setdefault(iid, set()).add(pd.Timestamp(end).tz_localize(None).normalize())
    return have


def run(ids=None) -> int:
    have, parts, failed = quarters_on_file(PATHS), [], []
    for iid in ids or ingestible_instrument_ids():
        try:
            new = ingest_new_quarters(iid, have.get(iid, set()))
            new = new[new.quality_flag != "FAIL"]
            if len(new):
                parts.append(cross_validate_eps_against_yfinance(new, get_instrument(iid)))
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{iid}: {exc}")
    added = sum(map(len, parts))
    if added:
        old = [pd.read_parquet(PATHS[0])] if PATHS[0].exists() else []
        out = pd.concat(old + parts, ignore_index=True)
        tmp = PATHS[0].with_suffix(".tmp")
        out.to_parquet(tmp, index=False)
        tmp.replace(PATHS[0])
    print(f"quarterly results: {added} new, {len(failed)} companies failed", *failed[:5], sep="\n")
    return 1 if failed and not added else 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
