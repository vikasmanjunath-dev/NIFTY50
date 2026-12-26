"""Recompute one recorded forecast date from its saved inputs and compare with the ledger (T-259).
Run: python3 scripts/study/replay_forecast.py 2026-12-24"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.snapshot_inputs import load
from nifty_analyser.ops.vol_forecast import LEDGER_KIND, latest_forecasts


def replay(folder: Path, ledger, date: str) -> dict[int, list[str]]:
    """horizon -> names whose replayed probability differs from the recorded one."""
    tables, extras = load(folder, date)
    out = {}
    for e in ledger.read():
        p = e["payload"]
        if e["kind"] != LEDGER_KIND or p["date"] != date:
            continue
        h = p["horizon_days"]
        f = latest_forecasts(tables["bars"], h, tables["vix"], tables["announcements"], quantiles=extras["quantiles"].get(str(h)),
                             history=tables[f"history_{h}"], meetings=tables["meetings"])
        now = dict(zip(f.instrument_id, f.prob_above_usual.round(4)))
        out[h] = [r["instrument_id"] for r in p["forecasts"] if abs(now.get(r["instrument_id"], -1) - r["prob"]) > 5e-5]
    return out


def main() -> None:
    result = replay(DATA_PROCESSED_DIR / "input_snapshots", AuditLog(DATA_PROCESSED_DIR / "vol_ledger.jsonl"), sys.argv[1])
    for h, differs in sorted(result.items()):
        print(f"h={h}: " + ("reproduced exactly" if not differs else f"{len(differs)} names differ: {differs[:5]}"))
    sys.exit(1 if not result or any(result.values()) else 0)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
