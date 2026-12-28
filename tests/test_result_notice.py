"""Results notice (F-022): off without the list file, tells each meeting once, only for your names."""
import json
from datetime import date

import pandas as pd

from nifty_analyser.ops import result_notice as rn


def test_off_by_default_then_told_once(tmp_path):
    day = lambda s: pd.Timestamp(s, tz="Asia/Kolkata")
    pd.DataFrame({"instrument_id": ["NSE:INFY", "NSE:TCS", "NSE:ITC", "NSE:INFY"], "meeting_date": [day("2026-01-09"), day("2026-01-09"), day("2026-01-09"), day("2025-01-01")],
                  "is_results": [True, False, True, True]}).to_parquet(tmp_path / "board_meetings.parquet")
    told = []
    run = lambda: rn.run(tmp_path, tmp_path, date(2026, 1, 10), told.append)
    assert run() is None and told == []
    (tmp_path / rn.LIST).write_text(json.dumps({"watch": ["NSE:INFY", 5], "holdings": [["NSE:TCS", 10], "x"]}))
    assert rn.run(tmp_path, tmp_path, date(2026, 1, 9), told.append) is None      # the meeting day itself: not yet held
    assert run() == "Results meetings held: INFY. Read the filings in the app." and run() is None and len(told) == 1


def test_the_app_turns_notices_on_and_off_with_ids_only(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nifty_analyser.ops.web import WebData, attach_web

    c = TestClient(attach_web(FastAPI(), None, WebData(None, processed=tmp_path, raw=tmp_path), hosts=["testserver"]))
    app = {"X-Requested-With": "nifty-web"}
    body = {"on": True, "watch": ["NSE:INFY"], "holdings": ["NSE:TCS"]}
    assert c.get("/api/result-notice").json() == {"on": False, "ids": [], "saved": None}
    assert c.post("/api/result-notice", json=body).status_code == 403
    assert c.post("/api/result-notice", json=body, headers={**app, "Origin": "http://evil.test"}).status_code == 403
    assert c.post("/api/result-notice", json={"on": True, "watch": ["x"]}, headers=app).status_code == 422
    assert c.post("/api/result-notice", json={"on": True}, headers=app).status_code == 422
    assert c.post("/api/result-notice", json=body, headers=app).json()["ids"] == ["NSE:INFY", "NSE:TCS"]
    assert json.loads((tmp_path / rn.LIST).read_text()) == {"watch": ["NSE:INFY"], "holdings": [["NSE:TCS"]]}
    (tmp_path / rn.SEEN).write_text("[]")
    assert c.post("/api/result-notice", json={"on": False}, headers=app).json()["on"] is False and not list(tmp_path.glob("result_notice*"))
