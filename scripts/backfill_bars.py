"""Ingest OHLCV for the full survivorship-bias-free pool + the Nifty 50 index.
Run: python3 scripts/backfill_bars.py"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nifty_analyser.data.blank_day import repair
from nifty_analyser.data.ingest import ingest_instrument
from nifty_analyser.data.instrument_master import NIFTY50, NIFTY_INDEX


def nse_rows(day: str):
    from backfill_missing_session import rows   # sits beside this script
    return rows(day)


def run(start: str = "2021-01-01", retry_after: float = 60) -> None:
    frames = {}

    def pull(inst) -> bool:
        try:
            df = ingest_instrument(inst, start)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL  {inst.instrument_id:22s} {inst.yahoo_ticker}: {exc}")
            return False
        if inst is not NIFTY_INDEX:
            frames[inst.instrument_id] = df
        print(f"OK    {inst.instrument_id:22s} {inst.yahoo_ticker:14s} rows={len(df)} "
              f"{df.event_time.min().date()}..{df.event_time.max().date()} "
              f"fail={(df.quality_flag == 'FAIL').sum()} warn={(df.quality_flag == 'WARN').sum()}")
        return True

    wanted = []
    for inst in [*NIFTY50.values(), NIFTY_INDEX]:
        if inst.ingestible:
            wanted.append(inst)
        else:
            print(f"SKIP  {inst.instrument_id:22s} (not ingestible)")
    missed = [inst for inst in wanted if not pull(inst)]
    if 0 < len(missed) < len(wanted):  # the vendor refused a few while serving the rest: often over within a minute
        time.sleep(retry_after)
        missed = [inst for inst in missed if not pull(inst)]
    try:   # a blank newest bar would hold back the whole forecast (B-101); a failed repair only leaves it blank
        repaired = repair(frames, nse_rows)
        if repaired:
            print(f"blank newest bar taken from the NSE file: {', '.join(repaired)}")
            missed += [inst for inst in wanted if inst.instrument_id in repaired and not pull(inst)]
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - the NSE helper exits when a file is missing
        print(f"blank-bar repair failed: {exc}")
    ok, failed = len(wanted) - len(missed), [inst.instrument_id for inst in missed]
    print(f"\n{ok} ingested, {len(failed)} failed: {failed}")
    if failed:  # callers (the daily refresh and its run log) must see this as a failed step
        sys.exit(f"price download failed for {len(failed)}: {', '.join(failed[:10])}")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    run()
