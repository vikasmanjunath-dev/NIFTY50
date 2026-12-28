import json
import re
import shutil
import subprocess
import sys
import time
import warnings

import pandas as pd
import numpy as np
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nifty_analyser.ops.api import create_app
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.kill_switch import Health, KillSwitch
from nifty_analyser.ops.refresh import Refresher
from nifty_analyser.ops.web import WEB_DIR, WebData, attach_web
from appsource import APP_FILES, app_source


class Ctx:
    stale_days, version = 5, "test"

    def __init__(self, tmp):
        self.killswitch, self.audit = KillSwitch(tmp / "k.json"), AuditLog(tmp / "a.jsonl")
        self.now = pd.Timestamp("2026-01-10", tz="Asia/Kolkata")

    def now_fn(self):
        return self.now

    def health_fn(self):
        return Health("GREEN")


@pytest.fixture
def site(tmp_path):
    forecast = {"prob_above_usual": 0.7, "forecast_vol_annualised": 0.2, "usual_vol_annualised": 0.18}
    (tmp_path / "volatility_latest.json").write_text(json.dumps({"5": {"data_date": "2026-01-09", "forecasts": {"NSE:INFY": forecast}}}))
    pd.DataFrame({"instrument_id": ["NSE:INFY", "NSE:TCS"], "available_time": pd.to_datetime(["2026-01-01", "2026-01-02"]),
                  "category": ["Dividend", "Updates"], "text": ["<script>x</script> dividend declared", "other news"],
                  "attachment_url": ["javascript:alert(1)", "https://example.com/a.pdf"]}).to_parquet(tmp_path / "announcements_nifty50.parquet")
    ctx = Ctx(tmp_path)
    return ctx, TestClient(attach_web(create_app(ctx), ctx, WebData(ctx, tmp_path, tmp_path, tmp_path), Refresher([sys.executable, "-c", "print('ok')"])),
                           base_url="http://127.0.0.1")


def mix(client, holdings: str):
    return client.post("/api/portfolio", json={"holdings": holdings}, headers={"X-Requested-With": "nifty-web"})


def test_overview_serves_then_withholds_when_stale_or_halted(site):
    ctx, client = site
    body = client.get("/api/overview").json()
    assert body["age_days"] == 1 and body["status"] == "OK" and body["rows"][0]["symbol"] == "INFY" and body["rows"][0]["h5"]["prob_above_usual"] == 0.7
    ctx.now = pd.Timestamp("2026-02-01", tz="Asia/Kolkata")
    assert client.get("/api/overview").json() == {**body, "status": "STALE", "data_date": None, "rows": [], "age_days": None}
    ctx.killswitch.trip("test", "t")
    assert client.get("/api/overview").json()["status"] == "HALTED"


def test_filings_filter_and_drop_unsafe_links(site):
    _, client = site
    hits = client.get("/api/filings", params={"q": "infy dividend"}).json()
    assert [h["symbol"] for h in hits] == ["INFY"] and hits[0]["url"] is None
    assert client.get("/api/filings", params={"q": "(["}).json() == []  # searched literally, not as a pattern
    assert client.get("/api/filings").json()[0]["url"] == "https://example.com/a.pdf"


def test_pages_static_files_and_system(site):
    _, client = site
    assert "Nifty Analyser" in client.get("/").text
    for name in (*APP_FILES, "ui.js", "company.js", "quant.js", "portfolio.js", "guide.js", "explain.js", "review.js", "calendar.js", "app.css", "manifest.webmanifest", "icon.svg", "icon-180.png"):
        assert client.get(f"/static/{name}").status_code == 200
    for path in ("/", "/static/app.js", "/api/overview"):
        assert client.get(path).headers["cache-control"] == "no-cache"
    worker = client.get("/sw.js")
    assert worker.headers["content-type"].startswith("text/javascript") and "/api/" not in worker.text.split("const SHELL")[1].split(";")[0]
    assert client.get("/api/system").json()["audit_ok"] and client.get("/api/model").json()["rounds"]
    assert client.get("/api/stock/NSE:NOPE").status_code == 404
    script = "".join((WEB_DIR / n).read_text() for n in (*APP_FILES, "ui.js", "company.js", "quant.js", "portfolio.js", "guide.js", "explain.js", "review.js", "calendar.js"))
    assert "innerHTML =" not in script and ".flat()" not in script  # shallow flattening silently drops nested sections


def test_portfolio_risk_and_input_validation(site, monkeypatch, tmp_path):
    import numpy as np

    from nifty_analyser.ops import web

    ctx, client = site
    t = pd.date_range("2025-01-01", periods=300, freq="B")
    close = 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.01, 300)))
    monkeypatch.setattr(web, "load_cached", lambda i: pd.DataFrame({"event_time": t, "close": close, "quality_flag": "PASS"}))
    body = mix(client, "NSE:INFY:1000,NSE:INFY:3000").json()
    assert body["total"] == 4000 and body["volatility"] == pytest.approx(0.2) and body["parts"][0]["risk_share"] == pytest.approx(1.0)
    assert body["typical_move"] == pytest.approx(0.2 * (5 / 252) ** 0.5 * 4000)
    for bad in ("NSE:INFY:-5", "NSE:INFY:nan", "garbage", "NSE:ZZZ:10"):
        assert mix(client, bad).status_code == 422
    assert body["large_move"] == pytest.approx(1.645 / 1.0 * body["typical_move"]) and body["large_move_held"] is None
    (tmp_path / "portfolio_backtest.json").write_text(json.dumps({"5": {"multiplier_for_90pct": 2.0, "second_half_within_calibrated": 0.89}}))
    again = mix(client, "NSE:INFY:4000").json()
    assert again["large_move"] == pytest.approx(2 * again["typical_move"]) and again["large_move_held"] == 0.89
    ctx.killswitch.trip("test", "t")
    assert mix(client, "NSE:INFY:1").json() == {"status": "HALTED"}


def test_ask_page_numbers_sources_like_the_prompt_does():
    import inspect

    from nifty_analyser.documents import llm

    assert "sorted(pack.evidence_items, key=lambda e: e.publication_time, reverse=True)" in inspect.getsource(llm)
    assert "String(b.publication_time).localeCompare(String(a.publication_time))" in app_source()


def test_refresh_only_from_the_app_itself_and_foreign_hosts_are_rejected(site):
    ctx, client = site
    mine = {"X-Requested-With": "nifty-web"}
    assert client.post("/api/refresh").status_code == 403
    assert client.post("/api/refresh", headers={**mine, "Origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/overview", headers={"Host": "evil.example"}).status_code == 400
    assert client.post("/api/refresh", headers={**mine, "Origin": "http://127.0.0.1"}).status_code == 200
    for _ in range(100):
        state = client.get("/api/refresh").json()
        if not state["running"]:
            break
        time.sleep(0.05)
    assert state == {"running": False, "ok": True, "message": "ok"}
    assert ctx.audit.read()[-1]["kind"] == "refresh"


def test_refresher_runs_one_at_a_time_and_reports_failure():
    r = Refresher([sys.executable, "-c", "import time,sys; time.sleep(0.3); sys.exit('boom')"])
    assert r.start() and not r.start()
    for _ in range(100):
        if not r.state["running"]:
            break
        time.sleep(0.05)
    assert r.state["ok"] is False and r.state["message"] == "boom"


def test_track_record_and_reliability(site, tmp_path):
    _, client = site
    assert client.get("/api/model").json()["reliability"] == {}
    n = 400
    pd.DataFrame({"instrument_id": "NSE:INFY", "event_time": pd.date_range("2025-01-01", periods=n), "y": [1, 0, 1, 1] * (n // 4),
                  "lv": -3.5, "p": 0.75, "r": -3.5}).to_parquet(tmp_path / "vol_oos_h5.parquet")
    assert client.get("/api/model").json()["reliability"]["5"] == [{"said": 0.75, "happened": 0.75, "n": n}]
    from nifty_analyser.ops.web import WebData

    record = WebData(None, tmp_path, tmp_path, tmp_path).track_record("NSE:INFY")["5"]
    assert len(record["dates"]) == 250 and record["forecast"] == record["actual"]


def test_upcoming_meetings_show_only_published_future_dates(site, tmp_path):
    _, client = site
    ist = lambda *d: pd.to_datetime(list(d)).tz_localize("Asia/Kolkata")
    pd.DataFrame({"instrument_id": "NSE:INFY", "meeting_date": ist("2026-01-20", "2026-01-02", "2026-01-25", "2026-03-30"),
                  "available_time": ist("2026-01-05", "2025-12-20", "2026-01-12", "2026-01-05"), "is_results": True}).to_parquet(tmp_path / "board_meetings.parquet")
    # "now" is 10 Jan: the past meeting, the not-yet-published one and the one beyond 30 days are all excluded
    assert [u["date"] for u in client.get("/api/overview").json()["upcoming"]] == ["2026-01-20"]


def test_changes_compare_with_the_previous_recorded_date(site, tmp_path):
    _, client = site
    assert client.get("/api/overview").json()["changes"] == {}
    ledger = AuditLog(tmp_path / "vol_ledger.jsonl")
    for day, prob in (("2026-01-07", 0.2), ("2026-01-08", 0.5), ("2026-01-09", 0.9)):  # the same-day entry must be ignored
        ledger.append("vol_forecast", {"date": day, "horizon_days": 5, "forecasts": [{"instrument_id": "NSE:INFY", "prob": prob}]})
    change = client.get("/api/overview").json()["changes"]["5"]
    assert change["since"] == "2026-01-08" and change["rows"] == [{"id": "NSE:INFY", "symbol": "INFY", "now": 0.7, "before": 0.5}]


def test_filings_filter_by_category(site):
    _, client = site
    assert sorted(client.get("/api/filings/categories").json()) == ["Dividend", "Updates"]
    assert [h["symbol"] for h in client.get("/api/filings", params={"category": "Updates"}).json()] == ["TCS"]


def test_saved_forecasts_are_pending_then_graded_and_backed_up(site, tmp_path):
    import io
    import zipfile

    ctx, client = site
    ledger = AuditLog(tmp_path / "vol_ledger.jsonl")
    for day in ("2026-01-01", "2026-01-08"):
        ledger.append("vol_forecast", {"date": day, "horizon_days": 5, "forecasts": [{"instrument_id": "NSE:INFY", "prob": 0.8, "med_rv": 0.001}]})
    days = pd.date_range("2026-01-01", periods=8, freq="B", tz="Asia/Kolkata")
    bars = pd.DataFrame({"event_time": days, "close": [100, 110, 100, 110, 100, 110, 100, 110], "quality_flag": "PASS"})
    new, old = WebData(ctx, tmp_path, tmp_path, tmp_path).forward("NSE:INFY", bars)
    assert old == {"date": "2026-01-01", "horizon": 5, "prob": 0.8, "above_usual": True, "inside_range": None, "days_left": 0}
    assert new["above_usual"] is None and new["days_left"] == 3
    response = client.get("/api/backup")
    z = zipfile.ZipFile(io.BytesIO(response.content))
    assert "attachment" in response.headers["content-disposition"]
    assert z.read("vol_ledger.jsonl") == (tmp_path / "vol_ledger.jsonl").read_bytes()
    assert json.loads(z.read("chain_status.json")) == {"vol_ledger.jsonl": True}


def test_freshness_flags_missing_and_lagging_sources(site, tmp_path):
    ctx, _ = site  # "now" is 10 Jan 2026
    ist = lambda d: pd.to_datetime([d]).tz_localize("Asia/Kolkata")
    pd.DataFrame({"event_time": ist("2026-01-09")}).to_parquet(tmp_path / "NSE_NIFTY50_INDEX.parquet")
    pd.DataFrame({"event_time": ist("2025-12-01")}).to_parquet(tmp_path / "macro_india_vix.parquet")
    rows = {r["source"]: r for r in WebData(ctx, tmp_path, tmp_path, tmp_path).freshness()}
    assert (rows["Prices"]["age_days"], rows["Prices"]["late"]) == (1, False)
    assert rows["India VIX"]["late"] and rows["Board meetings"]["newest"] is None and rows["Board meetings"]["late"]
    assert rows["Company filings"]["newest"] == "2026-01-02" and rows["Company filings"]["late"]


def test_filings_for_several_instruments(site):
    _, client = site
    both = client.get("/api/filings", params={"instrument": "NSE:INFY,NSE:TCS"}).json()
    assert [h["symbol"] for h in both] == ["TCS", "INFY"]
    assert [h["symbol"] for h in client.get("/api/filings", params={"instrument": "NSE:INFY"}).json()] == ["INFY"]


def _scripts(*names):
    """Page scripts as plain text for node: without `export`, which a `-e` script cannot hold."""
    return "\n".join((WEB_DIR / n).read_text() for name in names for n in (APP_FILES if name == "app.js" else (name,))).replace("\nexport ", "\n")


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_holdings_paste_parser():
    source = _scripts("portfolio.js")
    function = source[source.index("function parseHoldings"): source.index("// Watched stocks not yet held")]
    script = function + """
const r = parseHoldings("infy, 1,00,000\\nTCS 500\\nTCS:250\\nNOPE 5\\nINFY -3\\n\\nM&M, ₹ 10.5", new Map([["INFY","a"],["TCS","b"],["M&M","c"]]));
console.log(JSON.stringify([[...r.found], r.skipped]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [[["a", 100000], ["b", 750], ["c", 10.5]], ["NOPE 5", "INFY -3"]]


def test_results_moves_and_sector_peers(site, tmp_path):
    ctx, _ = site
    days = pd.date_range("2025-01-01", periods=100, freq="B", tz="Asia/Kolkata")
    close = [100.0] * 100
    close[51:] = [110.0] * 49  # jumps the session after the meeting on day 50
    bars = pd.DataFrame({"event_time": days, "close": close, "quality_flag": "PASS"})
    data = WebData(ctx, tmp_path, tmp_path, tmp_path)
    assert data.results_moves("NSE:INFY", bars) is None
    pd.DataFrame({"instrument_id": "NSE:INFY", "meeting_date": [days[50], days[99]], "is_results": True}).to_parquet(tmp_path / "board_meetings.parquet")
    out = data.results_moves("NSE:INFY", bars)  # the last-day meeting has no following close yet
    assert out["events"] == [{"date": str(days[50].date()), "move": 0.1}] and (out["typical_results"], out["typical_any"]) == (0.1, 0.0)
    blocks = {"5": {"forecasts": {i: {"prob_above_usual": p} for i, p in (("NSE:INFY", 0.9), ("NSE:TCS", 0.4), ("NSE:SBIN", 0.1))}}}
    assert data.peers("NSE:INFY", blocks) == {"5": {"sector_average": 0.4, "stocks": 1}}


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_restored_list_keeps_only_well_formed_entries():
    source = app_source()
    function = source[source.index("function readSaved"): source.index("\n}\n", source.index("function readSaved")) + 3]
    script = function + """console.log(JSON.stringify(readSaved(JSON.stringify({watch:["NSE:M&M","<img>",5],
      holdings:[["NSE:TCS",10],["NSE:TCS",-1],["bad",3],["NSE:INFY","9"],7]}))));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == {"watch": ["NSE:M&M"], "holdings": [["NSE:TCS", 10]]}


def test_market_mood_and_unusualness_rank_only_the_past(site, tmp_path):
    ctx, _ = site  # "now" is 10 Jan 2026
    data = WebData(ctx, tmp_path, tmp_path, tmp_path)
    assert data.market() is None
    days = pd.date_range("2025-06-01", "2026-03-01", freq="B", tz="Asia/Kolkata")
    pd.DataFrame({"event_time": days, "available_time": days, "close": range(len(days))}).to_parquet(tmp_path / "macro_india_vix.parquet")
    m = data.market()
    assert m["date"] == "2026-01-09" and m["rank"] == 1.0 and m["history"][-1][0] == "2026-01-09"  # later rows are not visible
    t = pd.date_range("2024-01-01", periods=400, freq="B", tz="Asia/Kolkata")
    close = [100 + (i % 2) * (5 if i >= 370 else 1) for i in range(400)]
    u = data.unusual(pd.DataFrame({"event_time": t, "close": close, "quality_flag": "PASS"}))
    assert u["rank"] > 0.95 and u["windows"] == 380
    assert data.unusual(pd.DataFrame({"event_time": t[:100], "close": close[:100], "quality_flag": "PASS"})) is None


def test_portfolio_pairs_removal_and_range_grading(site, tmp_path, monkeypatch):
    import numpy as np

    from nifty_analyser.ops import web

    ctx, client = site
    f = {"prob_above_usual": 0.5, "forecast_vol_annualised": 0.2, "usual_vol_annualised": 0.2}
    (tmp_path / "volatility_latest.json").write_text(json.dumps({"5": {"data_date": "2026-01-09", "forecasts": {"NSE:INFY": f, "NSE:TCS": f}}}))
    t = pd.date_range("2025-01-01", periods=300, freq="B")
    close = 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.01, 300)))
    monkeypatch.setattr(web, "load_cached", lambda i: pd.DataFrame({"event_time": t, "close": close, "quality_flag": "PASS"}))
    body = mix(client, "NSE:INFY:1,NSE:TCS:1").json()  # identical price paths
    assert body["linked"] == [{"a": "INFY", "b": "TCS", "correlation": 1.0}] and [p["without"] for p in body["parts"]] == [pytest.approx(0.2)] * 2
    assert mix(client, "NSE:INFY:1").json()["parts"][0]["without"] is None
    ledger = AuditLog(tmp_path / "vol_ledger.jsonl")
    ledger.append("vol_forecast", {"date": "2026-01-01", "horizon_days": 1,
                                   "forecasts": [{"instrument_id": "NSE:INFY", "prob": 0.5, "med_rv": 1.0, "low_90": -0.05, "high_90": 0.05}]})
    days = pd.date_range("2026-01-01", periods=2, freq="B", tz="Asia/Kolkata")
    row = WebData(ctx, tmp_path, tmp_path, tmp_path).forward("NSE:INFY", pd.DataFrame({"event_time": days, "close": [100, 110], "quality_flag": "PASS"}))
    assert row[0]["inside_range"] is False


def test_sector_lists_its_stocks(site, monkeypatch):
    _, client = site
    body = client.get("/api/sector/IT").json()
    assert [r["symbol"] for r in body["rows"]] == ["INFY"] and body["correlation"] is None
    assert client.get("/api/sector/Nope").status_code == 404


def test_security_headers_and_no_inline_handlers(site):
    _, client = site
    for path in ("/", "/static/app.js", "/api/overview"):
        h = client.get(path).headers
        assert "script-src 'self'" in h["content-security-policy"] and h["x-content-type-options"] == "nosniff"
    assert " onclick=" not in client.get("/").text


def test_system_lists_recent_activity_without_payloads(site):
    ctx, client = site
    for i in range(12):
        ctx.audit.append(f"k{i}", {"secret": "x"})
    recent = client.get("/api/system").json()["recent"]
    assert [r["kind"] for r in recent][:2] == ["k11", "k10"] and len(recent) == 10 and set(recent[0]) == {"time", "kind"}


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_meetings_are_grouped_by_date_and_past_ones_dropped():
    source = app_source()
    function = source[source.index("function byDate"):source.index("async function meetings")]
    items = [{"date": "2026-01-03", "symbol": "B"}, {"date": "2026-01-01", "symbol": "OLD"}, {"date": "2026-01-02", "symbol": "Z"},
             {"date": "2026-01-03", "symbol": "A"}]
    script = f"{function}\nconsole.log(JSON.stringify(byDate({json.dumps(items)}, '2026-01-02').map(([d, l]) => [d, l.map((u) => u.symbol)])))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [["2026-01-02", ["Z"]], ["2026-01-03", ["A", "B"]]]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_shared_watchlist_link_keeps_only_known_stocks_once():
    source = app_source()
    line = next(x for x in source.splitlines() if x.startswith("const sharedIds"))
    script = f"{line}\nconsole.log(JSON.stringify(sharedIds('TCS,<img>,TCS,M&M,ZZZ', ['NSE:TCS','NSE:M&M'])))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["NSE:TCS", "NSE:M&M"]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_test_forecast_csv_rows_line_up_by_date():
    source = app_source()
    function = source[source.index("const recordRows"):source.index("async function stock")]
    script = f"{function}\nconsole.log(JSON.stringify(recordRows({{'5': {{dates: ['d1', 'd2'], forecast: [1, 2], actual: [3, 4]}}}})))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out)[1:] == [[5, "d1", 1, 3], [5, "d2", 2, 4]]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_today_sort_orders():
    source = app_source()
    function = source[source.index("const sorters"):source.index("async function today")]
    rows = [{"symbol": s, "h5": {"prob_above_usual": p, "forecast_vol_annualised": v, "usual_vol_annualised": u}}
            for s, p, v, u in (("A", 0.4, 0.5, 0.5), ("B", 0.7, 0.3, 0.2), ("C", 0.5, 0.2, 0.2))]
    script = f"{function}\nconst r = {json.dumps(rows)};\nconsole.log(JSON.stringify(['prob','calm','jump','vol'].map((k) => [...r].sort(sorters('h5')[k]).map((x) => x.symbol).join(''))))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["BCA", "ACB", "BAC", "ABC"]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_filing_rows_and_watchlist_fill():
    source = _scripts("app.js", "portfolio.js")
    lines = "\n".join(x for x in source.splitlines() if x.startswith(("const filingRows", "const fromWatchlist")))
    script = (f"{lines}\nconsole.log(JSON.stringify([filingRows([{{symbol:'A',date:'d',category:'c',text:'t',url:null}}])[1], "
              "fromWatchlist(new Set(['a','b','z']), new Map([['a',5]]), new Map([['a'],['b']]), 100)]))")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [["A", "d", "c", "t", ""], [["b", 100]]]


def test_live_record_counts_only_matured_forecasts(site, tmp_path, monkeypatch):
    import numpy as np

    from nifty_analyser.ops import web

    _, client = site
    assert client.get("/api/record").json() == {"rows": [], "chain_ok": True}
    ledger = AuditLog(tmp_path / "vol_ledger.jsonl")
    for day in ("2026-01-01", "2026-01-08"):
        ledger.append("vol_forecast", {"date": day, "horizon_days": 2, "forecasts": [{"instrument_id": "NSE:INFY", "prob": 0.9, "med_rv": 0.01, "low_90": -0.5, "high_90": 0.5}]})
    days = pd.date_range("2026-01-01", periods=7, freq="B", tz="Asia/Kolkata")
    monkeypatch.setattr(web, "load_cached", lambda i: pd.DataFrame({"event_time": days, "close": 100 * np.array([1, 1.1] * 3 + [1]), "quality_flag": "PASS"}))
    price = tmp_path / "prices.parquet"  # stand in for the cache file, so the test needs no downloaded data
    price.write_bytes(b"x")
    monkeypatch.setattr(web, "cache_path", lambda i: price)
    rows = client.get("/api/record").json()["rows"]
    assert [(r["date"], r["graded"], r["right"], r["ranged"], r["inside"]) for r in rows] == [("2026-01-08", 0, 0, 0, 0), ("2026-01-01", 1, 1, 1, 1)]
    assert [r["above"] for r in rows] == [0, 1]  # outcomes counted for the fixed-answer baseline


@pytest.mark.parametrize("bad", ["NSE_INFY", "nse:infy", "NSE_NIFTY50_INDEX", "a" * 500])
def test_stock_rejects_malformed_ids_with_404(site, monkeypatch, bad):
    from nifty_analyser.ops import web

    _, client = site
    # reproduce a real cache hit for look-alike names (the path sanitiser maps them onto existing files)
    monkeypatch.setattr(web, "cache_path", lambda i: WEB_DIR / "index.html")
    assert client.get(f"/api/stock/{bad}").status_code == 404


def test_half_written_files_do_not_crash_pages(site, tmp_path):
    _, client = site
    assert client.get("/api/filings").status_code == 200  # cached once
    (tmp_path / "announcements_nifty50.parquet").write_bytes(b"PAR1 truncated")
    assert [h["symbol"] for h in client.get("/api/filings").json()] == ["TCS", "INFY"]  # last good copy
    (tmp_path / "volatility_latest.json").write_text('{"5": {"data_')
    assert client.get("/api/overview").json()["status"] == "NO_DATA"
    (tmp_path / "board_meetings.parquet").write_bytes(b"junk")
    assert client.get("/api/system").status_code == 200


def _contrast(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, bl = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_text_colours_meet_wcag_aa_and_errors_have_a_heading():
    import re

    css = (WEB_DIR / "app.css").read_text()
    token = lambda name: re.findall(rf"--{name}:(#[0-9a-f]{{6}})", css)[0]  # first = light theme
    assert _contrast(token("accent"), "#ffffff") >= 4.5 and _contrast(token("accent"), "#f2f2f7") >= 4.5
    assert _contrast("#ffffff", token("button")) >= 4.5 and _contrast(token("dim"), "#f2f2f7") >= 4.5
    # status badges sit on a grey fill over white; tile captions sit on an orange tint
    assert _contrast(token("green"), "#efeff0") >= 4.5 and ".tile span{display:block;color:var(--text)}" in css
    assert "main button,main select,main input{min-height:32px}" in css  # touch targets
    script = app_source()
    assert '"Page not available"' in script and "safeDecode(arg)" in script


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_hosted_shim_rejects_prototype_names_as_holdings():
    from pathlib import Path

    shim = (Path(__file__).resolve().parents[1] / "scripts" / "static_shim.js").read_text()
    script = """globalThis.window = {fetch: async () => ({ok: true, json: async () => ({blocks: {"5": {data_date: new Date().toISOString().slice(0, 10), forecasts: {}}}, corr: {}, symbols: {}, test: {}})})};
globalThis.location = {href: "https://x.test/"};
""" + shim + """
(async () => { const out = []; for (const h of ["constructor:1", "__proto__:5", "toString:2"]) out.push((await window.fetch("/api/portfolio?holdings=" + h)).status);
console.log(JSON.stringify(out)); })();"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [422, 422, 422]


def test_record_is_cached_until_ledger_or_prices_change(site, tmp_path, monkeypatch):
    from nifty_analyser.ops import web

    ctx, _ = site
    ledger = AuditLog(tmp_path / "vol_ledger.jsonl")
    add = lambda d: ledger.append("vol_forecast", {"date": d, "horizon_days": 5, "forecasts": [{"instrument_id": "NSE:INFY", "prob": 0.5, "med_rv": 1.0}]})
    price = tmp_path / "p.parquet"
    price.write_bytes(b"1")
    monkeypatch.setattr(web, "cache_path", lambda i: price)
    reads = []
    days = pd.date_range("2026-01-01", periods=3, freq="B", tz="Asia/Kolkata")
    data = WebData(ctx, tmp_path, tmp_path, tmp_path)
    monkeypatch.setattr(data, "_bars", lambda i: (reads.append(i), pd.DataFrame({"event_time": days, "close": [1.0, 2.0, 3.0], "quality_flag": "PASS"}))[1])
    add("2026-01-01")
    assert data.record() == data.record() and len(reads) == 1
    add("2026-01-02")
    assert len(data.record()["rows"]) == 2 and len(reads) == 2
    price.write_bytes(b"22")
    data.record()
    assert len(reads) == 3


def test_warm_up_runs_in_the_background_and_never_raises(site, tmp_path, monkeypatch):
    from nifty_analyser.ops.web import warm_up

    ctx, _ = site
    data = WebData(ctx, tmp_path, tmp_path, tmp_path)
    calls = []
    monkeypatch.setattr(data, "scorecard", lambda: calls.append(1))
    warm_up(data).join(5)
    monkeypatch.setattr(data, "scorecard", lambda: 1 / 0)
    warm_up(data).join(5)  # a broken data file must not stop the server starting
    assert calls == [1]


def test_script_modules_import_only_what_exists_and_are_cached_offline():
    import re

    app, ui, worker = app_source(), (WEB_DIR / "ui.js").read_text(), (WEB_DIR / "sw.js").read_text()
    imported = re.search(r'^import \{ (.+) \} from "\./ui\.js";', app, re.M)[1].split(", ")
    exported = re.findall(r"^export (?:async )?(?:function|const) (\w+)", ui, re.M)
    assert set(imported) <= set(exported)
    for name in exported:  # nothing exported is left defined twice
        assert not re.search(rf"^(?:const|(?:async )?function) {name}\b", app, re.M)
    assert '"/static/ui.js"' in worker


def test_every_shared_helper_used_by_the_app_is_imported():
    import re

    ui = (WEB_DIR / "ui.js").read_text()
    for name in APP_FILES:
        app = (WEB_DIR / name).read_text()
        found = re.search(r'^import \{ (.+) \} from "\./ui\.js";', app, re.M)
        imported = set(found[1].split(", ")) if found else set()
        body = re.sub(r'^import .*$|//.*$|"[^"\n]*"', "", app, flags=re.M).replace("...", " ")
        used = {n for n in re.findall(r"^export (?:async )?(?:function|const) (\w+)", ui, re.M)
                if re.search(rf"(?<![\w.]){n}\(", body)}
        assert used <= imported, f"{name}: used but not imported: {used - imported}"


def test_next_day_range_is_withheld_when_stale_or_halted(site, tmp_path):
    ctx, _ = site
    data = WebData(ctx, tmp_path, tmp_path, tmp_path)
    assert data.next_range("NSE:INFY") is None
    (tmp_path / "range_latest.json").write_text(json.dumps({"data_date": "2026-01-09", "score": {"n": 0, "sessions": 0},
                                                            "forecasts": {"NSE:INFY": {"low": 0.01, "high": 0.03, "atr": 0.02}}}))
    assert data.next_range("NSE:INFY")["high"] == 0.03 and data.next_range("NSE:TCS") is None
    ctx.killswitch.trip("t", "t")
    assert data.next_range("NSE:INFY") is None


def test_preopen_page_data_is_only_served_on_its_own_day(site, tmp_path):
    ctx, _ = site  # "now" is 10 Jan 2026
    web = WebData(ctx, tmp_path, tmp_path, tmp_path)
    assert web.preopen() == {"status": "NO_SESSION"}
    row = {"id": "NSE:INFY", "results_today": False}
    (tmp_path / "preopen.json").write_text(json.dumps({"session": "2026-01-09", "rows": [row]}))
    assert web.preopen() == {"status": "NO_SESSION"}
    (tmp_path / "preopen.json").write_text(json.dumps({"session": "2026-01-10", "rows": [row]}))
    assert web.preopen()["rows"][0]["symbol"] == "INFY"
    ctx.killswitch.trip("t", "t")
    assert web.preopen() == {"status": "HALTED"}


def test_time_of_day_labels_and_absence(site, tmp_path):
    ctx, _ = site
    web = WebData(ctx, tmp_path, tmp_path, tmp_path)
    assert web.time_of_day("NSE:INFY") is None
    (tmp_path / "intraday").mkdir()
    pd.DataFrame({"symbol": "INFY", "bucket": [12, 0], "share": [0.1, 0.9], "days": 250}).to_parquet(tmp_path / "intraday" / "time_of_day.parquet")
    assert web.time_of_day("NSE:INFY") == {"days": 250, "buckets": [["09:15", 0.9], ["15:15", 0.1]]} and web.time_of_day("NSE:TCS") is None


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_sector_peers_and_sector_csv_rows():
    source = app_source()
    peers = next(x for x in source.splitlines() if x.startswith("const sectorPeers"))
    table = source[source.index("const sectorRows"):source.index("async function sector(")]
    rows = [{"id": i, "symbol": i, "sector": s, "h5": h} for i, s, h in
            (("a", "IT", {"prob_above_usual": 0.4}), ("b", "IT", {"prob_above_usual": 0.7}), ("c", "Auto", {"prob_above_usual": 0.9}), ("d", "IT", None))]
    script = (f"{peers}\n{table}\nconst r = {json.dumps(rows)};\n"
              "console.log(JSON.stringify([sectorPeers(r, {id: 'a', sector: 'IT'}).map((x) => x.id), sectorRows(r).slice(1).map((x) => x[0])]))")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [["b"], ["a", "b", "c"]]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_csv_download_marks_utf8_and_defuses_formulas():
    source = (WEB_DIR / "ui.js").read_text()
    code = source[source.index("export const csvCell"):].replace("export ", "")
    code = code[:code.index("a.click();")] + "}\n"
    script = ("let blob; const document = { createElement: () => ({}) };\n"
              "URL.createObjectURL = (b) => { blob = b; return 'blob:x'; };\n"
              f"{code}\ndownload('x.csv', [['Café ®', '=1+1', '\\t=2', -5]]);\n"
              "blob.arrayBuffer().then((b) => console.log(JSON.stringify([...new Uint8Array(b).slice(0, 3), Buffer.from(b).toString('utf8').slice(1)])))")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [0xEF, 0xBB, 0xBF, '"Café ®","\'=1+1","\'\t=2","-5"']


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_damaged_saved_data_and_absurd_amounts_are_ignored():
    source = _scripts("ui.js", "portfolio.js", "app.js")
    lines = source.splitlines()
    reads = "\n".join(x for x in lines if x.startswith(("const storedList", "const watch =", "const holdings =")))
    parse = source[source.index("function parseHoldings"):source.index("// Watched stocks not yet held")]
    saved = source[source.index("function readSaved"):source.index("\n}\n", source.index("function readSaved")) + 3]
    script = ("const store = { watch: '{\"a\":1}', holdings: '[5, null, [\"NSE:TCS\", 10], [\"NSE:INFY\", 1e12]]' };\n"
              f"const localStorage = {{ getItem: (k) => store[k] }};\n{reads}\n{parse}\n{saved}\n"
              "const p = parseHoldings('TCS 1000000000000', new Map([['TCS', 'NSE:TCS']]));\n"
              "console.log(JSON.stringify([[...watch], [...holdings], p.found.size, p.skipped.length,"
              " readSaved('{\"holdings\":[[\"NSE:TCS\",1e12]]}').holdings]))")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [[], [["NSE:TCS", 10]], 0, 1, []]


def test_stocks_the_vendor_is_late_for_are_named(site, tmp_path):
    from nifty_analyser.data.ingest import cache_path

    ctx, _ = site
    (tmp_path / "volatility_latest.json").write_text(json.dumps({"5": {"forecasts": {"NSE:INFY": {}, "NSE:TCS": {}}}}))
    for iid, day in (("NSE:INFY", "2026-01-09"), ("NSE:TCS", "2026-01-07")):
        pd.DataFrame({"event_time": pd.to_datetime([day]).tz_localize("Asia/Kolkata")}).to_parquet(tmp_path / cache_path(iid).name)
    row = WebData(ctx, tmp_path, tmp_path, tmp_path).freshness()[-1]
    assert row["behind"] == ["TCS"] and row["late"] and row["newest"] == "2026-01-09"


def test_screen_readers_hear_updates_not_the_whole_page():
    """The page container is not a live region (focus already moves there); the parts that change in place are."""
    page, app = (WEB_DIR / "index.html").read_text(), _scripts("app.js", "portfolio.js")
    assert '<main id="view" tabindex="-1"></main>' in page and app.count('"aria-live": "polite"') == 4


def test_every_sort_choice_is_remembered_and_theme_overrides_the_device():
    app, css = app_source(), (WEB_DIR / "app.css").read_text()
    offered = re.findall(r'\["(\w+)", "[^"]+"\]', app[app.index('"aria-label": "Sort by"'):app.index('"aria-label": "Search"')])
    allowed = re.search(r"if \(\[([^\]]+)\]\.includes\(saved\.sort\)\)", app)[1]
    assert len(offered) == 5 and all(f'"{o}"' in allowed for o in offered)
    assert ":root:not([data-theme=light])" in css and ":root[data-theme=dark]" in css and "applyTheme(savedTheme())" in app


def test_plain_page_paths_open_the_page_locally_and_hosted(site):
    from nifty_analyser.ops.web import PAGES, PAGES_WITH_ARGUMENT

    _, client = site
    app = app_source()
    names = set(re.search(r"const routes = \{([^}]*)\}", app)[1].replace(":", ",").replace(" ", "").split(",")) - {""}
    assert set(PAGES) <= names and set(PAGES_WITH_ARGUMENT) <= names
    for path, target in (("/system", "/#/system"), ("/stock/NSE:INFY", "/#/stock/NSE%3AINFY")):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 307 and r.headers["location"] == target
    assert client.get("/nonsense", follow_redirects=False).status_code == 404
    assert "retryWhenReachable(mine)" in app


def test_the_hosted_copy_redirects_the_same_paths():
    import sys

    sys.path.insert(0, str(WEB_DIR.parents[1] / "scripts"))
    from export_static import page_redirects

    plain, with_argument = page_redirects()
    assert "system" in plain["source"] and plain["destination"] == "/#/:page" and ":arg" in with_argument["destination"]


def test_forecast_cards_are_labelled_rows_and_counts_read_correctly():
    app = app_source()
    assert "forecastCard(d, n, v)" in app and 'h("dl", { class: "facts" }' in app
    assert 'strong call${strong === 1 ? "" : "s"}' in app


def test_a_renamed_company_shows_its_current_ticker_and_is_found_by_either_name():
    from nifty_analyser.ops.web import current_symbol

    assert current_symbol("NSE:TATAMOTORS") == "TMPV" and current_symbol("NSE:INFY") == "INFY" and current_symbol("NSE:NOPE") == "NOPE"
    app = _scripts("app.js", "portfolio.js")
    assert app.count("oldName(") >= 3


def test_ask_says_it_is_off_before_a_question_is_typed():
    app = app_source()
    assert 'fetch("/v3/explain").then((r) => r.status === 404' in app and app.count("ASK_OFF") == 3 and "ASK_EXAMPLES.map" in app


def test_pending_record_rows_say_when_they_are_due_and_the_stock_page_has_section_jumps(site, tmp_path, monkeypatch):
    from nifty_analyser.ops import web

    _, client = site
    AuditLog(tmp_path / "vol_ledger.jsonl").append("vol_forecast", {"date": "2026-01-01", "horizon_days": 5,
                                                                   "forecasts": [{"instrument_id": "NSE:INFY", "prob": 0.9, "med_rv": 0.01}]})
    days = pd.date_range("2026-01-01", periods=3, freq="B", tz="Asia/Kolkata")
    monkeypatch.setattr(web, "load_cached", lambda i: pd.DataFrame({"event_time": days, "close": [100.0, 101.0, 102.0], "quality_flag": "PASS"}))
    price = tmp_path / "prices.parquet"
    price.write_bytes(b"x")
    monkeypatch.setattr(web, "cache_path", lambda i: price)
    assert client.get("/api/record").json()["rows"][0]["days_left"] == 3
    app = app_source()
    assert "withJumps(parts.flat(Infinity)" in app and "due after ${r.days_left}" in app


def test_compare_shows_each_stocks_range_and_call_strength():
    app = app_source()
    compare = app[app.index("async function compare"):]
    assert "-day 9-in-10 price move" in compare and "-day call" in compare and "strength(s.forecasts[n].prob_above_usual)" in compare


def test_an_empty_bar_from_the_vendor_is_not_fresh_data(site, tmp_path):
    ctx, _ = site  # "now" is 10 Jan 2026
    pd.DataFrame({"event_time": pd.to_datetime(["2026-01-08", "2026-01-09"]).tz_localize("Asia/Kolkata"),
                  "quality_flag": ["PASS", "FAIL"]}).to_parquet(tmp_path / "NSE_NIFTY50_INDEX.parquet")
    rows = {r["source"]: r for r in WebData(ctx, tmp_path, tmp_path, tmp_path).freshness()}
    assert rows["Prices"]["newest"] == "2026-01-08"


def test_a_slow_page_says_so_and_offers_a_retry():
    source = app_source()
    router = source[source.index("async function route()"):]
    assert "Still loading" in router and router.index("clearTimeout(stuck)") < router.index("if (mine !== visit) return;")


def test_freshness_covers_results_delivery_and_flows(tmp_path):
    from nifty_analyser.ops.web import WebData
    names = " ".join(row[1] for row in WebData.SOURCES)
    for wanted in ("delivery_nifty50", "fii_flow_nifty50", "dii_flow_nifty50", "fundamentals_nifty50"):
        assert wanted in names


def test_a_damaged_data_file_hides_its_section_not_the_page(site, tmp_path, monkeypatch):
    ctx, _ = site
    from nifty_analyser.ops import web

    days = pd.bdate_range("2025-12-01", periods=5, tz="Asia/Kolkata")          # no price cache needed: CI has no data
    monkeypatch.setattr(web, "cache_path", lambda i: WEB_DIR / "index.html")
    monkeypatch.setattr(web, "load_cached", lambda i: pd.DataFrame({"event_time": days, "close": 100.0, "quality_flag": "PASS"}))
    folder = tmp_path / "damaged"
    folder.mkdir()
    for name in ("fundamentals_nifty50", "insurance_fundamentals_nifty50", "fii_flow_nifty50", "dii_flow_nifty50", "delivery_nifty50"):
        (folder / f"{name}.parquet").write_bytes(b"not a parquet file")
    data = WebData(ctx, folder, folder, folder)
    assert data.overview()["flows"] == [] and data.overview()["reported"] == []
    stock = data.stock("NSE:TCS")
    assert not stock.get("delivery") and not stock.get("results")
    assert data.sector("IT") and data.freshness()


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_busy_threshold_has_one_home():
    app = app_source()
    assert "prob_above_usual >= 0.6" not in app and "60% or higher" not in app
    script = f"import('{(WEB_DIR / 'ui.js').as_uri()}').then((m) => console.log(JSON.stringify([m.BUSY, m.pct(m.BUSY, 0)])))"
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == [0.6, "60%"]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_csv_cell_quotes_and_blocks_formulas():
    cases = ["a,b", 'say "hi"', "=SUM(A1)", "-1+2", "@x", None, 3.5, "line\nbreak"]
    script = f"import('{(WEB_DIR / 'ui.js').as_uri()}').then((m) => console.log(JSON.stringify({json.dumps(cases)}.map(m.csvCell))))"
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == ['"a,b"', '"say ""hi"""', '"\'=SUM(A1)"', '"\'-1+2"', '"\'@x"', '""', '"3.5"', '"line\nbreak"']


def test_today_headline_counts_only_scored_stocks_and_handles_none():
    app = app_source()
    assert "scored.filter((r) => r.h5.prob_above_usual >= BUSY)" in app
    assert '`${high} of ${scored.length}`' in app and "No forecasts yet" in app
    assert 'h("h2", { tabindex: "-1" }, "All stocks")' in app and "board.focus(" in app


def test_accessibility_media_rules_stay_in_the_stylesheet():
    css = (WEB_DIR / "app.css").read_text()
    for rule in ("@media (prefers-reduced-motion:reduce)", "@media (forced-colors:active)", "@media (hover:hover)", "@media print"):
        assert rule in css, rule
    assert "transition:none!important" in css
    assert ".links,.controls{display:none!important}" in css.replace("nav,.noprint,.skip,", "")


def test_the_linked_pairs_are_added_as_elements_not_as_one_array():
    """replaceChildren turns a nested array into "[object HTMLHeadingElement]" on screen (B-105)."""
    source = _scripts("portfolio.js")
    assert '...(d.linked.length ? [h("h2", {}, "Moves together")' in source


def test_the_calendar_reports_the_days_it_listed(site, tmp_path):
    _, client = site
    pd.DataFrame({"instrument_id": ["NSE:INFY"], "meeting_date": pd.to_datetime(["2026-01-20"]), "available_time": pd.to_datetime(["2026-01-05"]),
                  "is_results": [True]}).to_parquet(tmp_path / "board_meetings.parquet")
    assert client.get("/api/calendar", params={"days": 100000}).json()["days"] == 90
    assert client.get("/api/calendar", params={"days": -5}).json()["days"] == 1


def test_stock_page_withholds_pending_saved_forecasts_while_halted(site, tmp_path, monkeypatch):
    from nifty_analyser.ops import web

    ctx, client = site
    AuditLog(tmp_path / "vol_ledger.jsonl").append("vol_forecast", {"date": "2026-01-01", "horizon_days": 5,
                                                                   "forecasts": [{"instrument_id": "NSE:INFY", "prob": 0.9, "med_rv": 0.01}]})
    days = pd.date_range("2026-01-01", periods=3, freq="B", tz="Asia/Kolkata")
    monkeypatch.setattr(web, "load_cached", lambda i: pd.DataFrame({"event_time": days, "open": [100.0] * 3, "close": [100.0, 101.0, 102.0], "quality_flag": "PASS"}))
    price = tmp_path / "prices.parquet"
    price.write_bytes(b"x")
    monkeypatch.setattr(web, "cache_path", lambda i: price)
    assert len(client.get("/api/stock/NSE:INFY").json()["forward"]) == 1
    ctx.killswitch.trip("test", "t")
    halted = client.get("/api/stock/NSE:INFY").json()
    assert halted["forward"] == [] and halted["forward_hidden"] == 1 and halted["actions_missing"]


def test_squashed_controls_and_hidden_row_layouts_stay_fixed():
    """B-136: found by looking at the screens; the overflow and label sweeps could not see them."""
    from nifty_analyser.ops.web import WEB_DIR

    css = (WEB_DIR / "app.css").read_text()
    assert ".jumps button{flex:0 0 auto}" in css                 # else they shrink on a phone and print over each other
    assert ".list>.filing.holding{display:flex" in css           # .list>.filing alone turns the holding row into a block
    assert ".card .controls{position:static;background:none" in css


def test_preopen_says_there_is_no_session_on_a_weekend_without_a_list(site, tmp_path):
    """B-137: on a Saturday the page told the owner to run a script for a session that does not exist."""
    ctx, _ = site
    web = WebData(ctx, tmp_path, tmp_path, tmp_path)
    ctx.now = pd.Timestamp("2027-01-02 10:00", tz="Asia/Kolkata")     # Saturday
    assert web.preopen() == {"status": "NO_SESSION"}
    ctx.now = pd.Timestamp("2027-01-04 10:00", tz="Asia/Kolkata")     # Monday
    assert web.preopen() == {"status": "NOT_RUN"}


def test_the_swing_known_to_run_low_says_so_where_it_is_shown():
    """B-138: the headline 5-day swing is the method the holdout found about a fifth low (goals.md, KR9.3)."""
    from nifty_analyser.ops.web import WEB_DIR

    source = (WEB_DIR / "portfolio.js").read_text()
    assert source.count("rupees(d.typical_move)}") == source.count("swingNote(d.horizon)") == 2      # the card and the printed report


def test_narrow_lists_keep_the_column_they_are_ordered_by():
    """B-140: on a phone, lists headed "by own move" hid own move, the sector ran into the figure and sort headings looked like Remove buttons."""
    from nifty_analyser.ops.web import WEB_DIR

    css = (WEB_DIR / "app.css").read_text()
    assert ".names .row>:nth-child(2){display:none}.names .row>:nth-child(4){display:block}" in css
    assert "th .plain{color:var(--accent)" in css
    assert '.replace("-", "−")' in (WEB_DIR / "ui.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_a_failed_data_call_speaks_plain_words():
    """B-141: pages printed "Failed to fetch" and "Unexpected token '<'" to the reader."""
    from nifty_analyser.ops.web import WEB_DIR

    script = (WEB_DIR / "ui.js").read_text().replace("\nexport ", "\n") + """
globalThis.fetch = () => Promise.reject(new TypeError("Failed to fetch"));
reach("/x").catch((a) => readJson({ json: () => Promise.reject(new SyntaxError("Unexpected token")) })
  .catch((b) => console.log(JSON.stringify([a instanceof TypeError, a.message, b.message]))));"""
    offline, said, unread = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert offline and said == "The app's server did not answer." and unread.startswith("The server's reply could not be read")
    for name in ("common.js", "intraday.js", "market500.js"):
        assert "readJson(" in (WEB_DIR / name).read_text(), name


def test_figures_get_two_columns_beside_the_sidebar_on_a_small_tablet():
    """B-143: at 768 px, rupee figures ran over their cards in a three-column grid."""
    from nifty_analyser.ops.web import WEB_DIR

    assert "@media (min-width:761px) and (max-width:999px){.grid:has(>:nth-child(5):last-child){grid-template-columns:repeat(2," in (WEB_DIR / "app.css").read_text()


def test_an_unreachable_server_reaches_the_router_from_every_page():
    """B-144: the Nifty 500 pages caught a dead server themselves, so they offered no retry and never reloaded."""
    from nifty_analyser.ops.web import WEB_DIR

    for name in ("market500.js", "intraday.js"):
        source = (WEB_DIR / name).read_text()
        assert "pageError" in source and ".catch((e) => ({ error: e.message }))" not in source and "[{ error: e.message }]" not in source, name


def test_the_scorecard_is_regraded_when_prices_arrive(tmp_path, monkeypatch):
    """B-147: cached on the ledger alone, the scorecard kept old grades after a later price download."""
    from nifty_analyser.ops.routes import today

    calls = []
    monkeypatch.setattr(today, "score", lambda ledger, bars: calls.append(1) or {})
    monkeypatch.setattr(today, "load_universe_bars", lambda: None)
    (tmp_path / "vol_ledger.jsonl").write_text("")
    raw = tmp_path / "raw"
    raw.mkdir()
    data = WebData(Ctx(tmp_path), processed=tmp_path, raw=raw)
    data.scorecard()
    data.scorecard()
    assert len(calls) == 1
    time.sleep(0.01)
    (raw / "prices.parquet").write_text("new")
    data.scorecard()
    assert len(calls) == 2


def test_the_action_table_is_parsed_once_until_the_file_changes(tmp_path, monkeypatch):
    """B-301: re-parsing every action on every request made the desk cards take half a minute or more."""
    from nifty_analyser.data import adjust, intraday_bars

    path = tmp_path / "corporate_actions.json"
    path.write_text("[]")
    calls, real = [], adjust.factors
    monkeypatch.setattr(adjust, "factors", lambda a: calls.append(1) or real(a))
    intraday_bars.action_factors(path)
    intraday_bars.action_factors(path)
    assert len(calls) == 1
    path.write_text("[ ]")
    intraday_bars.action_factors(path)
    assert len(calls) == 2


def test_the_cube_median_matches_numpy_with_gaps():
    from nifty_analyser.desk.bars import quiet_median

    rng = np.random.default_rng(0)
    a = rng.random((7, 5, 4)).astype("float32")
    a[rng.random(a.shape) < 0.4] = np.nan
    a[:, 0, 0] = np.nan
    for axis in (0, 1, 2, None):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            want = np.nanmedian(a, axis=axis)
        np.testing.assert_allclose(quiet_median(a, axis=axis), want, rtol=1e-6)


def test_staleness_counts_weekdays_only(site, tmp_path):
    ctx, client = site
    assert client.get("/api/freshness").json() == {"newest": None, "behind": 0, "stale": False, "updated": None}
    pd.DataFrame({"event_time": pd.to_datetime(["2026-01-09 15:30+05:30"])}).to_parquet(tmp_path / "NSE_NIFTY50_INDEX.parquet")   # a Friday
    (tmp_path / "refresh_runs.jsonl").write_text('{"finished": "2026-01-09T19:00:00", "ok": true}\nbroken\n{"finished": "2026-01-12T19:00:00", "ok": false}\n')
    for now, behind, stale in (("2026-01-11 12:00", 0, False), ("2026-01-13 12:00", 1, False), ("2026-01-14 12:00", 2, True), ("2026-01-14 20:00", 3, True)):
        ctx.now = pd.Timestamp(now, tz="Asia/Kolkata")
        assert client.get("/api/freshness").json() == {"newest": "2026-01-09", "behind": behind, "stale": stale, "updated": "2026-01-09"}


def test_stock_actions_cover_five_years_up_to_today(site, tmp_path):
    ctx, client = site
    rows = [{"symbol": "INFY", "exDate": d, "subject": "Interim Dividend - Rs 3 Per Share"} for d in ("05-Jan-2026", "20-Jan-2026", "05-Jan-2022", "05-Jan-2020")]
    (tmp_path / "corporate_actions.json").write_text(json.dumps(rows))
    web = WebData(ctx, tmp_path, tmp_path, tmp_path)
    assert [n["date"] for n in web.price_notes_for("NSE:INFY")] == ["2026-01-05", "2022-01-05"]
    assert web.price_notes_for("NSE:TCS") == []


def test_mix_on_worst_index_days_names_what_is_missing(site, tmp_path, monkeypatch):
    from nifty_analyser.ops import web

    ctx, _ = site
    days = pd.date_range("2025-01-06", periods=4, freq="B", tz="Asia/Kolkata")
    pd.DataFrame({"event_time": days, "close": [100.0, 90.0, 99.0, 98.01]}).to_parquet(tmp_path / "NSE_NIFTY50_INDEX.parquet")
    bars = {"NSE:INFY": pd.DataFrame({"event_time": days, "close": [10.0, 8.0, 8.0, 8.0]}),
            "NSE:TCS": pd.DataFrame({"event_time": days[2:], "close": [50.0, 49.0]})}
    monkeypatch.setattr(web, "load_cached", bars.__getitem__)
    out = WebData(ctx, tmp_path, tmp_path, tmp_path).worst_days({"NSE:INFY": 1000.0, "NSE:TCS": 500.0})
    assert [x["date"] for x in out] == ["2025-01-07", "2025-01-09"]
    assert out[0]["missing"] == ["TCS"] and out[0]["covered"] == 1000 and round(out[0]["rupees"]) == -200
    assert out[1]["missing"] == [] and round(out[1]["rupees"]) == -10


def test_quality_names_missing_sessions_and_unconfirmed_moves(site, tmp_path):
    ctx, _ = site
    days = pd.date_range("2026-01-05", periods=4, freq="B", tz="Asia/Kolkata")
    pd.DataFrame({"event_time": days}).to_parquet(tmp_path / "NSE_NIFTY50_INDEX.parquet")
    web = WebData(ctx, tmp_path, tmp_path, tmp_path)
    bars = pd.DataFrame({"event_time": days[[0, 2]]})
    assert web.quality("NSE:INFY", bars) == {"last_bar": "2026-01-07", "missing": ["2026-01-06", "2026-01-08"], "unverified": []}
    (tmp_path / "suspect500.csv").write_text("symbol,event_time,ret,segment\nINFY,2026-01-07 00:00:00+05:30,-0.4,\nINFY,2020-01-01,0.5,\nTCS,2026-01-07,0.5,\n")
    assert web.quality("NSE:INFY", bars)["unverified"] == [{"date": "2026-01-07", "ret": -0.4}]


def test_text_size_is_applied_at_load_and_scales_the_page():
    system, css = (WEB_DIR / "system.js").read_text(), (WEB_DIR / "app.css").read_text()
    assert "applySize(savedSize());" in system and "appearance(), textSize()" in system
    assert "data-text=large] main{zoom:1.15}" in css and "data-text=larger] main{zoom:1.3}" in css and "@media screen{:root[data-text" in css


def test_every_app_csv_says_source_and_date():
    for name, count in (("app.js", 1), ("company.js", 1), ("filings.js", 1), ("lists.js", 1), ("quant.js", 1), ("stock.js", 2), ("model.js", 1), ("portfolio.js", 1), ("market500.js", 1)):
        assert (WEB_DIR / name).read_text().count("csvHead(") >= count, name


def test_the_500_stock_page_without_a_name_shows_the_list():
    assert "if (!symbol) return markets();" in (WEB_DIR / "market500.js").read_text()


def test_holdings_are_accepted_only_in_a_body_from_the_app(site, tmp_path):
    from nifty_analyser.ops import web

    ctx, psi, metrics = *site[:1], lambda: None, None
    client = TestClient(attach_web(create_app(ctx, psi, metrics), ctx), base_url="http://127.0.0.1")
    sent = {"holdings": "NSE:INFY:1000"}
    assert client.get("/api/portfolio", params=sent).status_code == 405
    assert client.post("/api/portfolio", json=sent).status_code == 403
    assert client.post("/api/portfolio", json=sent, headers={"X-Requested-With": "nifty-web", "Origin": "http://evil.test"}).status_code == 403
    for script in (Path(web.__file__).resolve().parents[1] / "web").glob("*.js"):
        assert "portfolio?" not in script.read_text(), script.name


def test_system_reports_step_times_as_not_established_below_ten_runs(site):
    client = site[1]
    b = client.get("/api/system").json()["budget"]
    assert b["established"] is False and b["within_budget"] is None and b["needed"] == 10
