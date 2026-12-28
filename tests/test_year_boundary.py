"""F-321: the dated jobs on 2027-01-01 and 2027-01-04, with fixed clocks and temporary data."""
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import daily_refresh
import forward_report

