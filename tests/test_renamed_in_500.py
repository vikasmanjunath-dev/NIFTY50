"""B-322, B-323: filings, meetings and the results notice follow a Nifty 50 company that trades under a new symbol (id NSE:TATAMOTORS is TMPV)."""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from nifty_analyser.ops import result_notice
from nifty_analyser.ops.market500 import Market500

ID, NOW = "NSE:TATAMOTORS", "TMPV"


def meetings(raw):
    pd.DataFrame({"instrument_id": [ID], "meeting_date": [pd.Timestamp("2026-12-18", tz="Asia/Kolkata")], "is_results": [True]}
                 ).to_parquet(raw / "board_meetings.parquet")
