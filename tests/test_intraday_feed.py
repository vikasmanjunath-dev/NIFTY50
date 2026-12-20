import numpy as np
import pandas as pd
import pytest

from nifty_analyser.features import intraday_state as st
from nifty_analyser.ops import intraday_feed as fd
from tests.test_intraday_state import TAGS, _setup

IST = "Asia/Kolkata"


@pytest.fixture
def parts():
    hist, today, day = _setup()
    return st.prepare(hist, day, TAGS), today, day


def _t(day, hhmm):
    return pd.Timestamp(f"{day} {hhmm}", tz=IST)


def test_replay_feed_releases_a_bar_only_when_it_is_complete(parts):
    _, today, day = parts
    f = fd.ReplayFeed(today)
    assert f.poll(_t(day, "09:19:59")).empty
    got = f.poll(_t(day, "09:20:00"))
    assert len(got) == 2 and got.event_time.max() == _t(day, "09:15")


def test_due_is_three_seconds_past_the_next_boundary(parts):
    _, _, day = parts
    assert fd.due(_t(day, "10:00:00")) == _t(day, "10:00:03")
    assert fd.due(_t(day, "10:00:03")) == _t(day, "10:05:03")
    assert fd.due(_t(day, "10:02:41")) == _t(day, "10:05:03")


def test_a_simulated_session_publishes_within_ten_seconds_of_each_bar(parts, tmp_path):
    ctx, today, day = parts
    pub = fd.Publisher(fd.ReplayFeed(today), ctx, tmp_path / "s.parquet")
    now, end, n = fd.due(_t(day, "09:15")), _t(day, "15:31"), 0
    while now <= end:
        r = pub.step(now)
        n += r["published"]
        now = fd.due(now)
    lat = np.array(pub.latencies)
    assert n == 75 and np.percentile(lat, 95) <= 10 and pub.errors == 0       # KR8.6: bar to snapshot p95 within 10 s
    assert pd.read_parquet(tmp_path / "s.parquet").bars_today.max() == 75


def test_a_failed_poll_keeps_the_last_good_table(parts, tmp_path):
    ctx, today, day = parts

    class Flaky(fd.ReplayFeed):
        broken = False

        def poll(self, now):
            if self.broken:
                raise ConnectionError("rate limited")
            return super().poll(now)
    feed = Flaky(today)
    pub = fd.Publisher(feed, ctx, tmp_path / "s.parquet")
    assert pub.step(_t(day, "10:00:03"))["published"]
    before = pd.read_parquet(tmp_path / "s.parquet")
    feed.broken = True
    r = pub.step(_t(day, "10:05:03"))
    assert not r["published"] and "ConnectionError" in r["error"] and pub.errors == 1
    assert pd.read_parquet(tmp_path / "s.parquet").equals(before)


def test_names_with_no_new_bar_are_flagged_stale(parts, tmp_path):
    ctx, today, day = parts
    gone = today[~((today.symbol == "BBB") & (pd.to_datetime(today.event_time).dt.tz_convert(IST) > _t(day, "09:45")))]
    pub = fd.Publisher(fd.ReplayFeed(gone), ctx, tmp_path / "s.parquet")
    pub.step(_t(day, "10:30:03"))
    s = pd.read_parquet(tmp_path / "s.parquet").set_index("symbol")
    assert bool(s.loc["BBB", "stale"]) and not bool(s.loc["AAA", "stale"])


def test_nothing_is_published_before_the_first_bar_completes(parts, tmp_path):
    ctx, today, day = parts
    pub = fd.Publisher(fd.ReplayFeed(today), ctx, tmp_path / "s.parquet")
    assert pub.step(_t(day, "09:16"))["reason"] == "no completed bars yet" and not (tmp_path / "s.parquet").exists()


def test_the_write_is_atomic_and_leaves_no_temp_file(tmp_path):
    fd.write_atomic(pd.DataFrame({"a": [1]}), tmp_path / "x.parquet")
    assert [p.name for p in tmp_path.iterdir()] == ["x.parquet"]


def test_yahoo_feed_keeps_only_todays_complete_clean_bars():
    day = "2026-12-18"
    rows = [("AAA", _t(day, "09:15"), 10, 11, 9, 10, 5), ("AAA", _t(day, "09:20"), 10, 11, 9, 10, 5),          # second one is not complete at 09:23
            ("AAA", _t("2026-12-17", "09:15"), 10, 11, 9, 10, 5),                                                # yesterday
            ("AAA", _t(day, "09:10"), 10, 9, 11, 10, 5)]                                                         # high below low: dropped by clean
    raw = pd.DataFrame(rows, columns=fd.COLS)
    got = fd.YahooFeed(["AAA"], download=lambda *a: raw).poll(_t(day, "09:23"))
    assert list(got.event_time) == [_t(day, "09:15")]
