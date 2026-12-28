"""Faults found reviewing the desk after it was merged (B-220 to B-225)."""
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from desk_site import filing, site, stamp
from nifty_analyser import desk
from nifty_analyser.desk import bars as b
from nifty_analyser.desk.core import day_text, symbol_of
from nifty_analyser.desk.inplay import news_today
from nifty_analyser.desk.risk import parse
from nifty_analyser.ops.desk_api import attach_desk
from nifty_analyser.ops.market500 import Market500
from test_desk_replay import DAYS, write_bars


@pytest.mark.parametrize("key", ["digest", "results-calendar", "recap", "impact"])
@pytest.mark.parametrize("day", ["abc", "9999-12-31", "2026-13-01"])
def test_a_bad_date_in_the_address_is_answered_not_a_server_error(tmp_path, key, day):
    out = desk.run(site(tmp_path), key, {"day": day})
    assert "YYYY-MM-DD" in out["empty"]


def test_holdings_are_never_cut_short(tmp_path):
    many = ",".join(f"S{i}:1000" for i in range(70))
    assert len(parse(many)) == 70
    with pytest.raises(desk.core.NoData):
        parse(",".join(f"S{i}:1000" for i in range(501)))
    app = FastAPI()
    attach_desk(app, site(tmp_path))
    r = TestClient(app).post("/api/desk/exposure", json={"holdings": "TCS:250000," * 3000}, headers={"X-Requested-With": "nifty-web"})
    assert r.status_code == 413


def test_sessions_before_a_break_in_price_level_are_not_usual(tmp_path):
    store = site(tmp_path)
    write_bars(tmp_path)
    path = tmp_path / "raw" / "intraday_bars" / "interval=5m" / "2026-12.parquet"
    d = pd.read_parquet(path)
    before = (d.symbol == "AA") & (d.event_time < stamp(f"{DAYS[-2]} 09:00"))
    d.loc[before, ["open", "high", "low", "close"]] *= 4          # as BOSCHLTD in the stored bars until 22 December
    d.loc[before, "volume"] /= 100
    d.to_parquet(path)
    v = b.view(store)
    aa, hot = v.idx("AA"), v.idx("HOT")
    assert pd.isna(v.volume_x[:, aa]).all() and pd.isna(v.range_x[:, aa]).all()
    assert not pd.isna(v.volume_x[1:b.CLOSING, hot]).any()


def test_in_play_does_not_read_a_filing_published_after_the_bar(tmp_path):
    store = site(tmp_path, [filing(1, "AA", "2026-12-18 09:30:40", "Press Release", "late")])
    write_bars(tmp_path)
    assert news_today(store, b.view(store, DAYS[-1], "09:30")) == {}


def test_a_renamed_company_is_found_by_either_name(tmp_path):
    assert symbol_of("tatamotors") == "TMPV" and symbol_of("TMPV") == "TMPV"
    store = site(tmp_path)
    pd.DataFrame({"event_time": [stamp("2026-12-17")], "close": [1.0]}).to_parquet(tmp_path / "raw" / "NSE_TATAMOTORS.parquet")
    assert len(store.daily("TMPV")) == 1


def test_day_text_matches_strftime_in_the_zone():
    t = pd.Series([stamp("2026-01-01 00:10"), stamp("2026-12-31 23:50")])
    assert list(day_text(t)) == ["2026-01-01", "2026-12-31"]


def test_remove_my_data_also_drops_what_was_derived_from_holdings():
    web = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"
    wipe = next(line for line in (web / "system.js").read_text().splitlines() if "localStorage.removeItem(key)" in line)
    for key in ('"lastVisit"', '"filingsSeen"', '"deskReminders"'):      # the first two hold filings of held names
        assert key in wipe


def test_week_review_links_a_renamed_company_by_the_name_its_page_has(tmp_path):
    (tmp_path / "raw").mkdir()
    pd.DataFrame({"instrument_id": ["NSE:TATAMOTORS"], "meeting_date": [stamp("2026-12-18")], "is_results": [True]}).to_parquet(tmp_path / "raw" / "board_meetings.parquet")
    found = Market500(tmp_path, tmp_path / "raw")._meetings_between("2026-12-17", "2026-12-19")
    assert [m["symbol"] for m in found] == ["TMPV"]


def test_range_to_come_says_when_the_session_is_already_over(tmp_path):
    store = site(tmp_path)
    write_bars(tmp_path)
    store.__dict__["tables"] = {"cone": [{"bar_end": "09:45", "q20": .5, "q50": .6, "q80": .7, "check_inside_20_80": .6, "n_check": 10, "pass": True}]}
    out = desk.run(store, "cone", {"symbol": "AA"})
    assert "is over" in out["notes"][0], out


def test_b79_the_current_list_calls_the_company_tmpv_and_keeps_its_id():
    from nifty_analyser.data.instrument_master import NIFTY50
    found = [i for i in NIFTY50.values() if i.symbol == "TMPV"]
    assert len(found) == 1 and found[0].instrument_id == "NSE:TATAMOTORS" and "TATAMOTORS" in found[0].aliases
