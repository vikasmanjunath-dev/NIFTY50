"""Desktop notice for results meetings of your names (F-022); does nothing unless turned on. Run by daily_refresh.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.ops.result_notice import run

if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    try:
        print(run() or "no notice")
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(f"result notice not checked: {exc}")
