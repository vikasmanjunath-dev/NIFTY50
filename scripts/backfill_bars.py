"""Ingest OHLCV for the full survivorship-bias-free pool + the Nifty 50 index.
Run: python3 scripts/backfill_bars.py"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nifty_analyser.data.ingest import ingest_instrument
from nifty_analyser.data.instrument_master import NIFTY50, NIFTY_INDEX


def run(start: str = "2021-01-01", retry_after: float = 60) -> None:
    def pull(inst) -> bool:
        try:
            df = ingest_instrument(inst, start)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL  {inst.instrument_id:22s} {inst.yahoo_ticker}: {exc}")
            return False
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
    ok, failed = len(wanted) - len(missed), [inst.instrument_id for inst in missed]
    print(f"\n{ok} ingested, {len(failed)} failed: {failed}")
    if failed:  # callers (the daily refresh and its run log) must see this as a failed step
        sys.exit(f"price download failed for {len(failed)}: {', '.join(failed[:10])}")


if __name__ == "__main__":
    run()
