"""Measure intraday storage and list what retention would trim (T-165). Dry run only; `--apply` rewrites files and needs the owner's say-so."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data import intraday_storage as s


def main() -> int:
    root, today = DATA_RAW_DIR / "intraday_bars", pd.Timestamp.today().normalize()
    report = s.size_report(root)
    steps = s.plan(root, today)
    report["retention_would"] = steps
    (PROJECT_ROOT / "reports" / "intraday_storage.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "retention_would"}, indent=1), f"\n{len(steps)} files would be trimmed or dropped")
    if "--apply" in sys.argv[1:]:
        s.apply(steps, today)
        print("applied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
