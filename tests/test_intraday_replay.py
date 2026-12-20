import numpy as np
import pandas as pd
import pytest

from nifty_analyser.features import intraday_state as st
from nifty_analyser.ops import intraday_replay as rp
from tests.test_intraday_state import DAYS, TAGS, _setup


def _stored(tmp_path):
    hist, today, day = _setup()
    ctx = st.prepare(hist, day, TAGS)
    return ctx, today, day, rp.store_day(ctx, today, tmp_path)


def test_every_stored_bar_replays_to_the_same_values(tmp_path):
    ctx, today, day, rows = _stored(tmp_path)
    assert rows == 2 * 75                                              # two names x 75 bars
    r = rp.verify_day(ctx, today, tmp_path)
    assert r["ok"] and r["bars"] == 75 and r["cells_compared"] == 75 * 2 * 25 and r["mismatches"] == 0


def test_bar_ends_and_frames_read_back(tmp_path):
    ctx, today, day, _ = _stored(tmp_path)
    ends = rp.bar_ends(tmp_path, day)
    assert ends[0] == "09:20" and ends[-1] == "15:30" and len(ends) == 75
    f = rp.frame(tmp_path, day, "10:00")
    assert sorted(f.symbol) == ["AAA", "BBB"] and (f.bars_today == 9).all()
    assert rp.frame(tmp_path, "2020-01-01", "10:00").empty


def test_a_tampered_stored_value_is_caught(tmp_path):
    ctx, today, day, _ = _stored(tmp_path)
    f = tmp_path / f"{day}.parquet"
    df = pd.read_parquet(f)
    df.loc[(df.replay_end == "11:00") & (df.symbol == "AAA"), "vwap"] += 0.5
    df.to_parquet(f, index=False)
    r = rp.verify_day(ctx, today, tmp_path)
    assert not r["ok"] and r["mismatches"] == 1 and r["first_mismatch"]["bar"] == "11:00" and r["first_mismatch"]["column"] == "vwap"


def test_a_stored_value_that_peeked_at_a_later_bar_is_caught(tmp_path):
    ctx, today, day, _ = _stored(tmp_path)
    leaky = today.copy()
    f = tmp_path / f"{day}.parquet"
    # rebuild one stored bar from data that includes a bar completing after the cut, then verify against clean data
    later = st.snapshot(ctx, today, pd.Timestamp(f"{day} 15:30", tz="Asia/Kolkata")).assign(replay_end="10:00")
    df = pd.read_parquet(f)
    df = pd.concat([df[df.replay_end != "10:00"], later], ignore_index=True)
    df.to_parquet(f, index=False)
    assert not rp.verify_day(ctx, today, tmp_path)["ok"]


def test_a_bad_day_string_cannot_leave_the_folder(tmp_path):
    with pytest.raises(ValueError):
        rp.frame(tmp_path, "../../etc/passwd", "10:00")
