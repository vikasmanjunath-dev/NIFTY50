"""Measure intraday storage and rotate it (T-165, T-319). A dry run unless `--apply` is given, which deletes bars for good and needs the owner's say-so."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.data.timestamps import write_text_atomic
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.data import intraday_storage as s


def main(argv: list[str] | None = None, root: Path = DATA_RAW_DIR / "intraday_bars", out: Path = DATA_PROCESSED_DIR / "intraday_storage.json",
         today=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    today = pd.Timestamp.today().normalize() if today is None else today
    report = s.size_report(root)
    steps = s.plan(root, today)
    report["retention_would"] = steps
    write_text_atomic(out, json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "retention_would"}, indent=1), f"\n{len(steps)} files would be trimmed or dropped, {sum(x['rows_expired'] for x in steps)} bars removed")
    for x in steps:
        print(f"  {x['action']} {x['interval']} {Path(x['file']).name}: {x['rows_expired']} of {x['rows']} bars")
    if "--apply" in argv:
        s.apply(steps, today)
        print("applied")
    else:
        print("dry run: nothing changed")
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
