"""B-314: daily_publish.sh refuses to publish if the refresh changed a tracked file, so daily steps write under data/ only."""
import inspect
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "study")]

import check_intraday_storage
