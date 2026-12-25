"""Inputs come back identical, row order included; a day adds only what changed; damage is noticed (T-259)."""
import numpy as np
import pandas as pd
import pytest

from nifty_analyser.ops.snapshot_inputs import load, save


def bars(n=900, seed=0):
    days = pd.date_range("2023-06-01", periods=n, tz="Asia/Kolkata")
    df = pd.DataFrame({"instrument_id": np.where(np.arange(n) % 2, "B", "A"), "event_time": days,
                       "close": np.random.default_rng(seed).normal(100, 1, n)})
    return df.sample(frac=1, random_state=1).reset_index(drop=True)      # a scrambled order must survive


def test_round_trip_is_exact(tmp_path):
    table = bars()
    save(tmp_path, "2030-01-01", {"bars": table, "none": None}, {"quantiles": {"5": None}})
    tables, extras = load(tmp_path, "2030-01-01")
    pd.testing.assert_frame_equal(tables["bars"], table)
    assert tables["none"] is None and extras == {"quantiles": {"5": None}}


def test_only_the_changed_month_is_stored_again_and_the_first_save_stays(tmp_path):
    table = bars().sort_values("event_time").reset_index(drop=True)
    save(tmp_path, "2030-01-01", {"bars": table}, {})
    before = set((tmp_path / "parts").iterdir())
    more = pd.concat([table, table.tail(1).assign(event_time=table.event_time.max() + pd.Timedelta(days=1))], ignore_index=True)
    save(tmp_path, "2030-01-02", {"bars": more}, {})
    assert len(set((tmp_path / "parts").iterdir()) - before) == 2          # the newest month and the order
    save(tmp_path, "2030-01-01", {"bars": more}, {})
    assert len(load(tmp_path, "2030-01-01")[0]["bars"]) == len(table)


def test_a_changed_part_is_refused(tmp_path):
    save(tmp_path, "2030-01-01", {"bars": bars(50)}, {})
    part = max((tmp_path / "parts").iterdir(), key=lambda p: p.stat().st_size)
    part.write_bytes(part.read_bytes() + b"x")
    with pytest.raises(ValueError, match="changed on disk"):
        load(tmp_path, "2030-01-01")
