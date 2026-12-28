"""B-318, B-319: a download that fails or is not a CSV is reported, not lost in a traceback or passed as success."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_bhav500 as bhav
import backfill_delivery as delivery


