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


def test_the_500_pages_find_its_meeting_and_filing(tmp_path):
    meetings(tmp_path)
    pd.DataFrame({"instrument_id": [ID], "available_time": [pd.Timestamp("2026-12-18 17:00", tz="Asia/Kolkata")], "category": ["Press release"]}
                 ).to_parquet(tmp_path / "announcements_nifty50.parquet")
    page = Market500(processed=tmp_path, raw=tmp_path)
    assert page._meetings("2026-12-18") == {NOW}
    assert page._filings("2026-12-18") == {NOW: ["Press release"]}


def test_the_notice_matches_either_symbol(tmp_path):
    meetings(tmp_path)
    for saved in (f"NSE:{NOW}", ID):
        assert result_notice.held_meetings(tmp_path, result_notice.names({"watch": [saved]}), date(2026, 12, 20)) == [f"{NOW}|2026-12-18"]


def test_its_forecast_is_filed_under_the_symbol_the_page_looks_up():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from forecast_500 import fifty_forecasts

    assert fifty_forecasts({ID: {"prob_above_usual": 0.4, "med_rv": 1}}) == {NOW: {"prob_above_usual": 0.4}}
