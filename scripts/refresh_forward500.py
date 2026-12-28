"""F-334: rewrite data/processed/forward500.md in the daily refresh (the report itself is scripts/study/report_forward500.py, rule unchanged).
Not docs/reports/: a daily write to a tracked file makes daily_publish.sh refuse to publish (B-314).
Run: python3 scripts/refresh_forward500.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "study")]

if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    from nifty_analyser.config import DATA_PROCESSED_DIR
    from report_forward500 import main
    sys.exit(main(DATA_PROCESSED_DIR / "forward500.md"))
