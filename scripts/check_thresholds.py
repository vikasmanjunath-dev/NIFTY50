"""Owner-set limits on risk and trading measures: notify on a new crossing (T-289). Run by daily_refresh.py after the values are rebuilt."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.ops.thresholds import run

if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    try:
        print("\n".join(run()) or "no limit newly crossed")
    except (ValueError, OSError) as exc:
        sys.exit(f"limits not checked: {exc}")
