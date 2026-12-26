"""Forward intraday ledger commands (T-180). Local only: the ledger is data/processed/intraday_ledger.jsonl.
  record 10:30|11:30|13:00   project the last stored session at that snapshot and append it (only on the session day, only after the snapshot time)
  grade                      grade every recorded, ungraded snapshot of the last stored session once its 15:25 bars exist
  verify                     check the hash chain
  scorecard                  running coverage and error per snapshot"""
import glob
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.ops import intraday_ledger as il
from nifty_analyser.ops.audit import AuditLog

LEDGER = DATA_PROCESSED_DIR / "intraday_ledger.jsonl"


def bars() -> pd.DataFrame:
    return pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_bars" / "interval=5m" / "*.parquet")))], ignore_index=True)


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "scorecard"
    led = AuditLog(LEDGER)
    if cmd == "verify":
        ok, bad = led.verify()
        print(json.dumps({"entries": len(led.read()), "chain_ok": ok, "first_bad_seq": bad}))
        return 0 if ok else 1
    if cmd == "scorecard":
        print(json.dumps(il.scorecard(led), indent=1))
        return 0
    b = bars()
    day = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d").max()
    if cmd == "record" and len(argv) == 2:
        proj = il.projections(b, day, argv[1])
        e = il.record(led, day, argv[1], proj)
        print(f"{day} {argv[1]}: {'recorded ' + str(e['payload']['n']) + ' names, seq ' + str(e['seq']) if e else 'already recorded'}")
        return 0
    if cmd == "grade":
        done = il.grade(led, b, day)
        print(f"{day}: graded {[e['payload']['snapshot'] for e in done]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main(sys.argv[1:]))
