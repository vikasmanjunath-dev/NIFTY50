"""Red-team rounds (T-339 to T-341, docs/reports/red_team.md): each test is one thing the app could be made to state that was false."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nifty_analyser.ops.api import create_app
from nifty_analyser.ops.market500 import Market500
from nifty_analyser.ops.quant_api import attach_quant
from nifty_analyser.ops.web import WEB_DIR, WebData, attach_web
from tests.test_web import Ctx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from export_static import public_model, public_system
from appsource import app_source

DAY = pd.Timestamp("2026-01-09", tz="Asia/Kolkata")
FIGURES = ("close", "ret", "market_part", "sector_part", "own_part", "gap", "intraday", "surprise", "rel_volume", "rel_trades",
           "close_vs_vwap", "delivery_pct", "delivery_vs_usual", "dist_52w_high", "dist_52w_low")


def page(name: str) -> str:
    return (WEB_DIR / name).read_text()


def m500_store(folder):
    rows = [{"symbol": s, "segment": "large", "sector": "IT", "event_time": DAY, "in_universe": inside, "suspect": bad,
             "limit_day": False, **dict.fromkeys(FIGURES, 0.01)}
            for s, inside, bad in (("INFY", True, False), ("BADBAR", True, True), ("THIN", False, False))]
    pd.DataFrame(rows).to_parquet(folder / "m500_days.parquet")
    pd.DataFrame({"segment": ["large"], "event_time": [DAY], "up": [1], "down": [0], "stocks": [1], "median_ret": [0.01],
                  "dispersion": [0.0]}).to_parquet(folder / "m500_breadth.parquet")
    (folder / "m500_forecast.json").write_text(json.dumps({"date": "2026-01-09", "stocks": {"INFY": {"prob_above_usual": 0.7}}}))


def test_round1_window_count_is_not_called_the_whole_record():
    assert "windows on record" not in app_source()


def test_round1_stocks_left_out_for_bad_data_are_not_called_thinly_traded(tmp_path):
    m500_store(tmp_path)
    day = Market500(tmp_path, tmp_path).day()
    assert (day["tracked"], day["counted"], day["unverified"]) == (3, 1, 1)
    assert "d.unverified" in page("market500.js")


def test_round1_next_weekday_is_not_headed_as_a_session():
    assert "Before ${b.next_weekday}" not in page("market500.js")


def halted_or_stale(tmp_path, halted: bool):
    """Made-up data from 9 January, asked about on 10 January with the switch on, or on 1 February without it."""
    ctx = Ctx(tmp_path)
    if halted:
        ctx.killswitch.trip("test", "t")
    else:
        ctx.now = pd.Timestamp("2026-02-01", tz="Asia/Kolkata")
    return ctx


@pytest.mark.parametrize("halted", [True, False])
def test_round2_500_stock_page_withholds_its_forecast(tmp_path, halted):
    m500_store(tmp_path)
    ctx = halted_or_stale(tmp_path, halted)
    client = TestClient(attach_web(create_app(ctx), ctx, WebData(ctx, tmp_path, tmp_path, tmp_path), market500=Market500(tmp_path, tmp_path)),
                        base_url="http://127.0.0.1")
    body = client.get("/api/m500/stock/INFY").json()
    assert body["forecast"] is None and body["forecast_status"] == ("HALTED" if halted else "STALE")


@pytest.mark.parametrize("halted", [True, False])
def test_round2_loss_and_mix_forecasts_are_withheld(tmp_path, halted):
    entry = {"var95_1d": {"loss": 0.02}, "var95_5d": {"loss": 0.05}, "beta": {"value": 1.0}, "sector": "IT"}
    quant = {"as_of": "2026-01-09", "stocks": {"NSE:INFY": entry},
             "mix": {"names": ["NSE:INFY"], "correlation": [[1.0]], "horizon_days": 5, "level_multiplier": 1.0, "loss_k": 1.6}}
    (tmp_path / "quant.json").write_text(json.dumps(quant))
    (tmp_path / "quant500.json").write_text(json.dumps({"as_of": "2026-01-09", "basis": "price", "stocks": {"INFY": {**entry, "segment": "large"}}}))
    (tmp_path / "volatility_latest.json").write_text(json.dumps({"5": {"data_date": "2026-01-09", "forecasts": {"NSE:INFY": {"forecast_vol_annualised": 0.2}}}}))
    held = {"holdings": {"NSE:INFY": 1000.0}}
    live = TestClient(attach_quant(FastAPI(), tmp_path, ctx=Ctx(tmp_path)))
    assert live.post("/api/quant/mix", json=held).json()["typical_move_rupees"] > 0
    assert live.get("/api/quant/stock/NSE:INFY").json()["var95_5d"]

    client = TestClient(attach_quant(FastAPI(), tmp_path, ctx=halted_or_stale(tmp_path, halted)))
    mix = client.post("/api/quant/mix", json=held).json()
    assert "typical_move_rupees" not in mix and "loss_95" not in mix
    for path in ("/api/quant/stock/NSE:INFY", "/api/quant/500/INFY"):
        body = client.get(path).json()
        assert "var95_1d" not in body and "var95_5d" not in body and body["beta"]["value"] == 1.0
    table = client.get("/api/quant/500").json()
    assert table["rows"][0]["values"][:2] == [None, None]
    after = client.post("/api/quant/whatif", json={**held, "changes": {"NSE:INFY": 500.0}}).json()
    assert after == {"before": None, "after": None}


def test_round2_dashboard_leaves_out_stale_forecasts(tmp_path):
    ctx = Ctx(tmp_path)
    ctx.meta = {"version": "test"}
    block = {"data_date": "2026-01-09", "forecasts": {"NSE:INFY": {"prob_above_usual": 0.7, "forecast_vol_annualised": 0.2, "usual_vol_annualised": 0.18}}}
    client = TestClient(create_app(ctx, volatility={"5": block}))
    assert "NSE:INFY" in client.get("/v3/dashboard").text
    ctx.now = pd.Timestamp("2026-02-01", tz="Asia/Kolkata")
    assert "NSE:INFY" not in client.get("/v3/dashboard").text


def test_round2_a_missing_meetings_file_is_not_reported_as_no_meetings(tmp_path):
    ctx = Ctx(tmp_path)
    client = TestClient(attach_web(create_app(ctx), ctx, WebData(ctx, tmp_path, tmp_path, tmp_path)), base_url="http://127.0.0.1")
    assert client.get("/api/overview").json()["meetings_on_file"] is False
    assert "meetings_on_file === false" in app_source()


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_round3_a_quantity_and_price_line_is_not_read_as_one_amount():
    source = page("portfolio.js").replace("\nexport ", "\n")
    script = source[source.index("function parseHoldings"): source.index("// Watched stocks not yet held")] + """
const r = parseHoldings("INFY,10,1500\\nINFY 10,5\\nTCS, 1,00,000\\nTCS 100,000", new Map([["INFY","a"],["TCS","b"]]));
console.log(JSON.stringify([[...r.found], r.unclear, r.skipped]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [[["b", 200000]], ["INFY,10,1500"], ["INFY 10,5"]]


def test_round3_public_system_page_does_not_say_nothing_was_logged():
    assert public_system({"audit_entries": 9})["public"] is True
    source = app_source()
    for told in ('d.public ? "" : stat("Audit log"', 'd.public ? "" : d.runs.length', 'd.public ? "" : [h("h2", {}, "Recent activity")'):
        assert told in source


def test_round3_public_model_page_lists_only_claims_about_figures_it_shows():
    claims = [{"claim": c, "state": "not_yet"} for c in ("5-day 90% range", "5-day probability level", "1-day 95% loss figure", "mix 5-day 95% loss figure")]
    out = public_model({"promises": {"claims": claims, "as_of": "2026-01-09"}})
    assert [c["claim"] for c in out["promises"]["claims"]] == ["5-day 90% range", "5-day probability level"]
    assert public_model({"promises": None}) == {"promises": None}


def test_round4_an_answer_that_concludes_it_cannot_answer_is_an_abstention():
    from nifty_analyser.documents.guardrails import is_abstaining
    assert is_abstaining("Item [1] mentions results for the quarter ended June 30, 2026. The figure is not provided. Therefore, insufficient evidence to answer.")
    assert not is_abstaining("The company announced a dividend of Rs 5 on 2026-10-23. The filing did not provide a record date.")


def test_another_site_cannot_drive_the_writing_routes(tmp_path):
    """A page on another site can send only "simple" requests: a body typed as text, form or file, and no custom header. Each route that
    stores or deletes something must refuse that. The refusal of a text body rests on how the framework reads content types, so it is pinned."""
    ctx = halted_or_stale(tmp_path, False)
    app = FastAPI()
    attach_web(app, ctx, hosts=("testserver",))
    client = TestClient(app)
    evil = {"Origin": "http://evil.example"}
    bodies = {"/api/limits": {"rules": []}, "/api/holdings/parse": {"text": "INFY, 100"}, "/api/tradebook": {"text": "x"}}
    for path, body in bodies.items():
        for kind in ("text/plain;charset=UTF-8", "application/x-www-form-urlencoded"):
            assert client.post(path, content=json.dumps(body), headers=evil | {"Content-Type": kind}).status_code == 422, (path, kind)
    for path in ("/api/wipe", "/api/refresh", "/api/opened"):
        assert client.post(path, headers=evil).status_code == 403, path
    for path in ("/api/wipe", "/api/refresh"):       # these delete or start work, so a foreign Origin is refused even with the header
        assert client.post(path, headers=evil | {"X-Requested-With": "nifty-web"}).status_code == 403, path
    assert client.get("/api/overview", headers={"Host": "evil.example"}).status_code == 400                      # DNS rebinding
