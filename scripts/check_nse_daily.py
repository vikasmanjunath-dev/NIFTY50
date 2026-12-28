"""Compare the stored closes of the newest day with NSE's own daily file (T-250). Writes data/processed/price_check50.json.
Run: python3 scripts/check_nse_daily.py [YYYY-MM-DD]"""
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.index_membership import instrument_ids_as_of
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.data.timestamps import write_text_atomic

TOLERANCE = 0.005        # the exchange's close and a vendor's differ by rounding, not by half a percent


def compare(stored: pd.DataFrame, nse: pd.DataFrame, members, day: str) -> dict:
    """`stored`: bars of `day`. `nse`: instrument_id, close. Lists members that differ or are absent on either side."""
    ours = stored.dropna(subset=["close"]).set_index("instrument_id").close
    theirs = nse.set_index("instrument_id").close
    differs = [{"stock": i, "date": day, "stored": float(ours[i]), "nse": float(theirs[i]), "gap": round(float(ours[i] / theirs[i] - 1), 4)}
               for i in sorted(members) if i in ours and i in theirs and abs(ours[i] / theirs[i] - 1) > TOLERANCE]
    return {"date": day, "compared": sum(i in ours and i in theirs for i in members), "members": len(members), "differs": differs,
            "no_stored_price": sorted(i for i in members if i not in ours), "not_in_nse_file": sorted(i for i in members if i not in theirs)}


def nse_rows(day: str) -> pd.DataFrame:
    spec = importlib.util.spec_from_file_location("missing_session", ROOT / "scripts" / "backfill_missing_session.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.rows(day)


def main() -> None:
    bars = load_universe_bars()
    day = sys.argv[1] if len(sys.argv) > 1 else str(bars.event_time.max().date())
    stored = bars[bars.event_time.dt.strftime("%Y-%m-%d") == day]
    if stored.empty:               # also a typing error: the last real check stays on file
        sys.exit(f"No stored closes for {day!r}. Write the date as YYYY-MM-DD; the newest stored day is {bars.event_time.max().date()}.")
    report = compare(stored, nse_rows(day), instrument_ids_as_of(day), day)
    write_text_atomic(DATA_PROCESSED_DIR / "price_check50.json", json.dumps(report, indent=1) + "\n")
    print(f"{day}: {report['compared']} of {report['members']} compared, {len(report['differs'])} differ by more than {TOLERANCE:.1%}")
    for d in report["differs"][:10]:
        print(f"  {d['stock']} stored {d['stored']} NSE {d['nse']} ({d['gap']:+.1%})")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
