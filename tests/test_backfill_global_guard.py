"""B-317: a truncated or half-day download must not replace the stored index history."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_global as job


