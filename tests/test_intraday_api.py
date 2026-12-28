import sys

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from nifty_analyser.features import intraday_state as st
from nifty_analyser.ops.api import create_app
from nifty_analyser.ops.intraday_api import Intraday500
from nifty_analyser.ops.market500 import Market500
from nifty_analyser.ops import intraday_replay as rp
from nifty_analyser.ops.refresh import Refresher
from nifty_analyser.ops.web import WebData, attach_web
from nifty_analyser.ops.wording import banned
from tests.test_intraday_state import _setup
from tests.test_web import Ctx

TAGS = pd.DataFrame({"symbol": ["AAA", "BBB"], "segment": ["large", "mid"], "group": ["nifty50", "midcap150"], "sector": ["X", "Y"], "liquidity": "high"})


@pytest.fixture
def client(tmp_path):
    hist, today, day = _setup()
    ctx = st.prepare(hist, day, TAGS)
    st.snapshot(ctx, today, pd.Timestamp(f"{day} 12:00", tz="Asia/Kolkata")).to_parquet(tmp_path / "i500_states.parquet", index=False)
    rp.store_day(ctx, today, tmp_path / "i500_replay")
    app_ctx = Ctx(tmp_path)
    app = attach_web(create_app(app_ctx), app_ctx, WebData(app_ctx, tmp_path, tmp_path, tmp_path), Refresher([sys.executable, "-c", "print(1)"]),
                     market500=Market500(tmp_path, tmp_path), intraday=Intraday500(tmp_path, tmp_path))
    c = TestClient(app, base_url="http://127.0.0.1")
    c.day = day
    return c


def test_health_and_scan_have_the_documented_shape(client):
    h = client.get("/api/i500/health").json()
    assert h["names"] == 2 and h["segments"] == {"large": 1, "mid": 1} and h["replay_days"] == [client.day] and "recommend" in h["note"]
    s = client.get("/api/i500/scan?sort=symbol").json()
    assert s["total"] == 2 and {"symbol", "last_close", "vwap", "rvol", "segment", "stale", "patterns"} <= set(s["rows"][0])
    assert [r["symbol"] for r in client.get("/api/i500/scan", params={"cond": ["segment|==|mid"]}).json()["rows"]] == ["BBB"]


def test_scan_filters_sorts_and_exports(client):
    r = client.get("/api/i500/scan", params={"cond": ["segment|==|large"]}).json()
    assert [x["symbol"] for x in r["rows"]] == ["AAA"]
    both = client.get("/api/i500/scan", params={"cond": ["symbol|in|AAA,BBB"], "sort": "symbol", "desc": "false"}).json()
    assert [x["symbol"] for x in both["rows"]] == ["AAA", "BBB"]
    csv = client.get("/api/i500/scan.csv", params={"cond": ["symbol|in|AAA,BBB"]})
    assert csv.status_code == 200 and "symbol" in csv.text.splitlines()[0]
    none = client.get("/api/i500/scan.csv", params={"cond": ["symbol|in|ZZZ"]}).text.splitlines()
    assert none == csv.text.splitlines()[:1]


def test_bad_input_gets_a_4xx_with_a_short_message(client):
    for url, code in [("/api/i500/scan?page=-1", 400), ("/api/i500/scan?sort=nope", 400),
                      ("/api/i500/scan?cond=onlyone", 400), ("/api/i500/scan?cond=nope|>|1", 400), ("/api/i500/scan?cond=segment|~|1", 400),
                      ("/api/i500/play?top=0", 400), ("/api/i500/stock/..%2Fetc", 404), ("/api/i500/stock/ZZZ", 404), ("/api/i500/replay/not-a-day", 400),
                      ("/api/i500/replay/2020-01-01", 404), (f"/api/i500/replay/{'2026-12-14'}/25:99x", 400), ("/api/i500/scans/nope", 404)]:
        r = client.get(url)
        assert r.status_code == code, (url, r.status_code, r.text[:100])
        assert len(r.text) < 300 and "Traceback" not in r.text


def test_breadth_play_and_stock(client):
    b = client.get("/api/i500/breadth").json()["breadth"]
    assert b["all"]["names"] == 2 and "large" in b and "mid" in b
    p = client.get("/api/i500/play").json()
    assert set(p) >= {"leaders", "laggards", "in_play", "note"}
    s = client.get("/api/i500/stock/AAA").json()
    assert s["state"]["symbol"] == "AAA" and s["replay_day"] == client.day and len(s["path"]) == 75


def test_replay_frame_equals_the_stored_state(client):
    ends = client.get(f"/api/i500/replay/{client.day}").json()["bars"]
    assert ends[0] == "09:20" and ends[-1] == "15:30"
    f = client.get(f"/api/i500/replay/{client.day}/10:00").json()
    assert f["total"] == 2 and all(r["bars_today"] == 9 for r in f["rows"])


def test_no_response_text_uses_advice_words(client):
    for url in ("/api/i500/health", "/api/i500/scan", "/api/i500/play", "/api/i500/breadth"):
        note = client.get(url).json()["note"]
        assert banned(note.replace("recommend", "")) == []     # the note says it does not recommend; nothing else may


def test_a_foreign_host_is_refused(client):
    assert client.get("/api/i500/scan", headers={"host": "evil.example"}).status_code in (400, 403, 421)


def test_missing_state_file_is_a_503_not_a_crash(tmp_path):
    app_ctx = Ctx(tmp_path)
    app = attach_web(create_app(app_ctx), app_ctx, WebData(app_ctx, tmp_path, tmp_path, tmp_path), Refresher([sys.executable, "-c", "print(1)"]),
                     market500=Market500(tmp_path, tmp_path), intraday=Intraday500(tmp_path))
    r = TestClient(app, base_url="http://127.0.0.1").get("/api/i500/scan")
    assert r.status_code == 503 and "snapshot_states" in r.text


def test_stock_carries_the_pattern_study_verdict_from_its_report(client, tmp_path):
    assert client.get("/api/i500/stock/AAA").json()["pattern_evidence"] is None            # no report: nothing claimed
    (tmp_path / "pattern_evidence.json").write_text('{"class_counts": {"E0": 2, "E1": 3}, "best_class_possible": "E2 (short store)"}')
    ev = client.get("/api/i500/stock/AAA").json()["pattern_evidence"]
    assert ev == {"class_counts": {"E0": 2, "E1": 3}, "best_class_possible": "E2 (short store)"}


def test_times_keep_the_india_offset_not_utc(client):
    s = client.get("/api/i500/stock/AAA").json()
    assert s["state"]["bar_end"].endswith("+05:30") and s["state"]["bar_end"][11:16] == "12:00"     # B-82: it used to say 06:30Z


def test_every_intraday_route_is_read_only(client):
    routes = [r for r in client.app.routes if getattr(r, "path", "").startswith("/api/i500")]
    assert len(routes) == 10 and all(r.methods == {"GET"} for r in routes)               # no write, no order: R-18
    for r in routes:
        assert client.request("POST", r.path.replace("{", "").replace("}", "x")).status_code in (404, 405, 422)


def test_a_saved_scan_name_cannot_walk_out_of_its_folder(client):
    for bad in ("..", ".%2e", "a%2Fb", "x" * 60):
        assert client.get(f"/api/i500/scans/{bad}").status_code in (400, 404, 405)


def test_the_stored_budget_report_meets_its_targets():
    import json
    from pathlib import Path
    r = json.loads((Path(__file__).resolve().parents[1] / "reports" / "intraday_budget.json").read_text())
    assert r["pass"] and r["snapshot"]["p95_s"] <= 20 and r["scanner"]["p95_s"] <= 1 and r["peak_memory_mb"] < 2500       # the ceiling set in docs/OPERATIONS.md


def test_stock_path_is_the_states_own_session_when_bars_are_stored(client, tmp_path):
    hist, today, day = _setup()
    api = Intraday500(tmp_path, tmp_path)
    api.bars_dir = tmp_path / "bars"
    api.bars_dir.mkdir()
    pd.concat([hist, today]).to_parquet(api.bars_dir / f"{day[:7]}.parquet", index=False)
    s = api.stock("AAA")
    state = s["state"]
    assert s["replay_day"] == day and s["path"][0]["replay_end"] == "09:20"
    assert s["path"][-1]["replay_end"] == state["bar_end"][11:16] == "12:00"                  # no bar after the state's own time
    assert s["path"][-1]["last_close"] == pytest.approx(state["last_close"]) and s["path"][-1]["vwap"] == pytest.approx(state["vwap"])


def test_bad_values_and_bad_saved_scans_are_4xx(client):
    for cond in ("ret|>|nan", "ret|>|-inf", "ret|>|", "ret|>|abc", "ret||1"):
        r = client.get("/api/i500/scan", params={"cond": cond})
        assert r.status_code == 400, (cond, r.status_code, r.text[:200])


def test_export_button_uses_the_formula_safe_route():
    from pathlib import Path

    from nifty_analyser.ops.intraday_scanner import to_csv

    js = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "web" / "intraday.js").read_text()
    assert "/api/i500/scan.csv?${params()}" in js
    assert to_csv([{"symbol": "=1+1", "ret": -0.5}]).splitlines()[1] == "'=1+1,-0.5"
