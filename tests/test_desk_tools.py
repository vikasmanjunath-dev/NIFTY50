import pandas as pd
import pytest

from desk_site import filing, site, stamp
from nifty_analyser import desk
from nifty_analyser.desk import money, session
from nifty_analyser.features.intraday_costs import round_trip
from nifty_analyser.ops import wording


def test_cost_meter_charges_and_win_rate_add_up(tmp_path):
    out = desk.run(site(tmp_path), "cost", {"price": "100", "qty": "1000", "good": "102", "bad": "99"})
    win, loss = round_trip(100, 102, 1000, day="2026-12-18"), round_trip(100, 99, 1000, day="2026-12-18")
    need = -loss["net"] / (win["net"] - loss["net"])
    assert out["tiles"][-1][1] == f"{need * 100:.1f}%" and 1 / 3 < need < 0.45
    tiny = desk.run(desk.Store(tmp_path / "processed"), "cost", {"price": "100", "qty": "10", "good": "100.01", "bad": "99"})
    assert tiny["tiles"][-1][1] == "none works"
    assert "must be below" in desk.run(desk.Store(tmp_path / "processed"), "cost",
                                       {"price": "100", "qty": "1", "good": "99", "bad": "101"})["empty"].replace("above", "below")


@pytest.mark.parametrize("risk,price,bad,side", [(500, 100, 99, "long"), (5000, 2400, 2431, "short"), (100, 55.5, 55.2, "long"), (90000, 800, 790, "long")])
def test_size_never_loses_more_than_the_risk_and_one_more_share_would(risk, price, bad, side):
    q = money.size(risk, price, bad, side, "2026-12-18")
    assert -round_trip(price, bad, q, side, day="2026-12-18")["net"] <= risk
    assert -round_trip(price, bad, q + 1, side, day="2026-12-18")["net"] > risk


def test_session_times_follow_the_two_changes():
    assert [session.regime(d)["close"] for d in ("2026-08-02", "2026-08-03", "2026-12-04", "2026-12-07")] == ["15:30", "15:15", "15:15", "15:30"]
    assert session.regime("2026-12-18")["auction"] == "15:30 to 15:40" and session.regime("2026-10-01", derivatives=False)["close"] == "15:30"


def prices(tmp_path, name, closes, days):
    pd.DataFrame({"instrument_id": f"NSE:{name}", "event_time": days, "available_time": days, "open": closes, "high": closes, "low": closes,
                  "close": closes}).to_parquet(tmp_path / "raw" / f"NSE_{name}.parquet")


def test_exposure_correlation_and_checklist(tmp_path):
    store = site(tmp_path, [filing(1, "INFY", "2026-12-10 10:00", "Resignation", "Resignation of Chief Financial Officer")])
    days = list(pd.bdate_range("2026-01-01", "2026-12-18", tz="Asia/Kolkata"))
    moves = [1.01 if i % 2 else 0.99 for i in range(len(days))]
    index = pd.Series(moves).cumprod() * 100
    prices(tmp_path, "NIFTY50_INDEX", list(index), days)
    prices(tmp_path, "INFY", list(index), days)
    prices(tmp_path, "TCS", list(index * 2), days)
    out = desk.run(store, "exposure", {"holdings": "INFY:100000, TCS:100000, ZZZ:5"})
    assert out["tiles"][0][1] == "₹2,000" and "ZZZ" in out["notes"][0]
    assert desk.run(store, "correlation", {"holdings": "INFY:1,TCS:1"})["tables"][0]["rows"] == [["INFY and TCS", "1.00", "1.00"]]
    assert "Write holdings" in desk.run(store, "exposure", {"holdings": "INFY:abc"})["empty"]
    rows = dict(desk.run(store, "checklist", {"symbol": "INFY"})["tables"][0]["rows"])
    assert rows["Red flags, past 14 days"] == "finance chief or CEO leaving"


def test_regime_uses_only_closes_before_today(tmp_path):
    store = site(tmp_path)
    days = list(pd.bdate_range(end="2026-12-18", periods=300, tz="Asia/Kolkata"))
    pd.DataFrame({"event_time": days, "available_time": [d + pd.Timedelta(hours=15.5) for d in days],
                  "close": [20.0] * 298 + [10.0, 99.0]}).to_parquet(tmp_path / "raw" / "macro_india_vix.parquet")
    out = desk.run(store, "regime", {})
    assert out["asof"] == "2026-12-17" and out["tiles"][0][1] == "calm"


def test_clock_lists_only_dates_ahead(tmp_path):
    store = site(tmp_path)
    (tmp_path / "raw" / "fomc_dates.csv").write_text("# source\ndecision_date\n2026-01-01\n2027-01-27\n")
    rows = desk.run(store, "clock", {})["tables"][0]["rows"]
    assert rows == [["2027-01-27", "40", "2027-01-28"]]


def test_no_card_output_uses_advice_words(tmp_path):
    store = site(tmp_path)
    for spec in desk.listing():
        out = desk.run(store, spec["key"], {})
        assert wording.banned(" ".join([*out["notes"], out.get("empty", ""), spec["title"], spec["about"]])) == [], spec["key"]


def test_holdings_are_only_accepted_in_a_post_body(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nifty_analyser.ops.desk_api import attach_desk

    app = FastAPI()
    attach_desk(app, site(tmp_path))
    client = TestClient(app)
    assert "Enter holdings" in client.get("/api/desk/exposure?holdings=INFY:5").json()["empty"]
    assert client.post("/api/desk/exposure", json={"holdings": "INFY:5"}).status_code == 403
    posted = client.post("/api/desk/exposure", json={"holdings": "INFY:5"}, headers={"X-Requested-With": "nifty-web"}).json()
    assert "Enter holdings" not in posted.get("empty", "")
    assert client.get("/api/desk/nothing").status_code == 404
