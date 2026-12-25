"""Nothing appears before it was knowable, and every current name can carry events (T-282)."""
import pandas as pd

from nifty_analyser.data.instrument_master import NIFTY50
from nifty_analyser.features.calendar import events

T = lambda s: pd.Timestamp(s, tz="Asia/Kolkata")
MEETINGS = pd.DataFrame({"instrument_id": ["NSE:INFY", "NSE:TCS", "NSE:NOTLISTED"], "meeting_date": [T("2030-01-20"), T("2030-01-22"), T("2030-01-20")],
                         "available_time": [T("2030-01-05 19:00"), T("2030-01-15 19:00"), T("2030-01-01")], "is_results": [True, False, True]})
ACTIONS = [{"symbol": "INFY", "exDate": "25-Jan-2030", "subject": "Interim  Dividend - Rs 10 Per Share"}]
CHANGES = pd.DataFrame([{"instrument_id": "NSE:TCS", "event_time": T("2030-02-01"), "available_time": T("2030-01-12"), "action": "removed", "reason": "x"}])


def test_only_what_was_knowable_then():
    early = events("2030-01-10", MEETINGS, ACTIONS, T("2030-01-14"), CHANGES)
    assert list(early.instrument_id) == ["NSE:INFY"] and list(early.kind) == ["results"]
    later = events("2030-01-16", MEETINGS, ACTIONS, T("2030-01-14"), CHANGES)
    assert list(later.kind) == ["results", "meeting", "ex_date", "leaves_index"]


def test_adding_later_knowledge_changes_no_earlier_answer():
    more = pd.concat([MEETINGS, pd.DataFrame({"instrument_id": ["NSE:INFY"], "meeting_date": [T("2030-01-12")],
                                              "available_time": [T("2030-01-11")], "is_results": [False]})])
    pd.testing.assert_frame_equal(events("2030-01-10", MEETINGS, ACTIONS, T("2030-01-14"), CHANGES),
                                  events("2030-01-10", more, ACTIONS, T("2030-01-14"), CHANGES))


def test_every_name_in_the_universe_can_appear():
    all_ = pd.DataFrame({"instrument_id": list(NIFTY50), "meeting_date": T("2030-01-20"), "available_time": T("2030-01-01"), "is_results": True})
    assert len(events("2030-01-10", all_, [], T("2030-01-01"), CHANGES.iloc[:0])) == len(NIFTY50) >= 50
