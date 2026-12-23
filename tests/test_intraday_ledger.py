import json

import numpy as np
import pandas as pd
import pytest

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.ops import intraday_ledger as il
from nifty_analyser.ops.audit import AuditLog

N_DAYS, N_SYM = 40, 30
SLOTS = [f"{h:02d}:{m:02d}" for h in range(9, 16) for m in range(0, 60, 5) if "09:15" <= f"{h:02d}:{m:02d}" <= "15:25"]


def world(seed=0, n_days=N_DAYS, truncate_after=None):
    """Volume = level x lognormal day multiplier x U profile; range scales with a per-name level. Day index n_days-1 is 'today'."""
    rng = np.random.default_rng(seed)
    u = 1 + 2.2 * (np.abs(np.linspace(-1, 1, 75)) ** 2)
    rows = []
    for s in range(N_SYM):
        lvl, vol_lvl, c0 = 1 + 0.3 * (s % 4), 1e5 * (1 + s % 3), 100.0
        for d in range(n_days):
            day = pd.Timestamp("2026-08-03", tz=IST) + pd.Timedelta(days=d)
            t = pd.date_range(day + pd.Timedelta(hours=9, minutes=15), periods=75, freq="5min")
            c = c0 * np.exp(np.cumsum(rng.normal(0, 0.0008 * lvl, 75)))
            rg = np.abs(rng.normal(0.001 * lvl, 0.0003, 75)) * c
            vol = vol_lvl * np.exp(rng.normal(0, 0.2)) * u * np.exp(rng.normal(0, 0.25, 75))
            df = pd.DataFrame({"symbol": f"S{s}", "event_time": t, "open": np.r_[c0, c[:-1]], "high": c + rg / 2, "low": c - rg / 2, "close": c, "volume": vol})
            rows.append(df)
            c0 = c[-1]
    b = pd.concat(rows, ignore_index=True)
    if truncate_after:
        b = b[~((pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d") == DAY) & (pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%H:%M") >= truncate_after))]
    return b


DAY = (pd.Timestamp("2026-08-03", tz=IST) + pd.Timedelta(days=N_DAYS - 1)).strftime("%Y-%m-%d")
NOW = pd.Timestamp(f"{DAY} 10:31", tz=IST)


def test_projection_ignores_everything_after_the_snapshot():
    full, cut = world(), world(truncate_after="10:30")
    a, b = il.projections(full, DAY, "10:30"), il.projections(cut, DAY, "10:30")
    assert len(a) == N_SYM and a.equals(b)


def test_record_chain_verifies_refuses_duplicates_early_and_backfill(tmp_path):
    led = AuditLog(tmp_path / "l.jsonl")
    p = il.projections(world(), DAY, "10:30")
    e = il.record(led, DAY, "10:30", p, now=NOW)
    assert e["payload"]["n"] == N_SYM and e["payload"]["spec_hash"] == il.SPEC_HASH and led.verify() == (True, None)
    assert il.record(led, DAY, "10:30", p, now=NOW) is None and len(led.read()) == 1
    with pytest.raises(ValueError, match="not happened"):
        il.record(led, DAY, "11:30", p, now=NOW)
    with pytest.raises(ValueError, match="no back-filling"):
        il.record(led, DAY, "10:30", p, now=NOW + pd.Timedelta(days=1))
    lines = (tmp_path / "l.jsonl").read_text().splitlines()
    rec = json.loads(lines[0]); rec["payload"]["rows"][0][3] *= 2                       # edit one projected volume
    (tmp_path / "l.jsonl").write_text(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
    assert AuditLog(tmp_path / "l.jsonl").verify() == (False, 1)


def test_grading_matches_an_independent_calculation_and_waits_for_the_close(tmp_path):
    led = AuditLog(tmp_path / "l.jsonl")
    bars = world()
    p = il.projections(bars, DAY, "10:30")
    il.record(led, DAY, "10:30", p, now=NOW)
    assert il.grade(led, world(truncate_after="14:00"), DAY) == []                       # session not closed: nothing graded
    [g] = il.grade(led, bars, DAY)
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    day = bars[t.dt.strftime("%Y-%m-%d") == DAY]
    stored = pd.DataFrame(led.read()[0]["payload"]["rows"], columns=led.read()[0]["payload"]["columns"]).set_index("symbol")
    y = day[t[day.index].dt.strftime("%H:%M") != "09:15"].groupby("symbol").volume.sum().reindex(stored.index).to_numpy()      # B-94: without the opening bar
    assert g["payload"]["n"] == N_SYM
    assert g["payload"]["volume"]["coverage_80"] == float(((y >= stored.vol_10.to_numpy()) & (y <= stored.vol_90.to_numpy())).mean())
    assert abs(g["payload"]["volume"]["mean_abs_pct_error"] - float(np.mean(np.abs(stored.vol_50.to_numpy() - y) / y))) < 1e-12
    after = day[t[day.index].dt.strftime("%H:%M") >= "10:30"].groupby("symbol").agg(hi=("high", "max"), lo=("low", "min")).reindex(stored.index)
    r = ((after.hi - after.lo) / stored.px.to_numpy()).to_numpy()
    assert g["payload"]["range"]["coverage_80"] == float(((r >= stored.rng_10.to_numpy()) & (r <= stored.rng_90.to_numpy())).mean())
    assert abs(g["payload"]["range"]["mean_abs_pct_error"] - float(np.mean(np.abs(stored.rng_50.to_numpy() - r) / r))) < 1e-12
    assert len(p) == N_SYM and p.vol_10.lt(p.vol_50).all() and p.vol_50.lt(p.vol_90).all() and p.rng_10.lt(p.rng_90).all()
    assert il.grade(led, bars, DAY) == [] and led.verify() == (True, None)               # idempotent


def test_scorecard_weights_by_names_and_reports_chain_state(tmp_path):
    led = AuditLog(tmp_path / "l.jsonl")
    for day_back, seed in ((1, 3), (0, 4)):
        bars = world(seed=seed, n_days=N_DAYS - day_back)
        day = (pd.Timestamp("2026-08-03", tz=IST) + pd.Timedelta(days=N_DAYS - 1 - day_back)).strftime("%Y-%m-%d")
        il.record(led, day, "10:30", il.projections(bars, day, "10:30"), now=pd.Timestamp(f"{day} 10:31", tz=IST))
        il.grade(led, bars, day)
    sc = il.scorecard(led)
    assert sc["chain_ok"] and sc["sessions"] == 2 and sc["graded"] == 2 and sc["by_snapshot"]["10:30"]["names_graded"] == 2 * N_SYM
    assert 0 <= sc["by_snapshot"]["10:30"]["volume"]["coverage_80"] <= 1


def _with_opening_volume(bars, value):
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    return bars.assign(volume=bars.volume.where(t.dt.strftime("%H:%M") != "09:15", value))


def test_opening_bar_volume_does_not_change_projections_or_grades(tmp_path):
    """B-94: a one-day request reports the opening bar's volume, longer requests report zero. Both must give the same figures."""
    bars = world()
    with_open, without = _with_opening_volume(bars, 5e6), _with_opening_volume(bars, 0)
    a, b = il.projections(with_open, DAY, "10:30"), il.projections(without, DAY, "10:30")
    pd.testing.assert_frame_equal(a, b)
    led = AuditLog(tmp_path / "l.jsonl")
    il.record(led, DAY, "10:30", a, now=NOW)
    one = il.grade(led, with_open, DAY)[0]["payload"]
    other = AuditLog(tmp_path / "m.jsonl")
    il.record(other, DAY, "10:30", b, now=NOW)
    assert one["volume"] == il.grade(other, without, DAY)[0]["payload"]["volume"]


def test_scorecard_lists_grades_from_an_earlier_definition_apart(tmp_path, monkeypatch):
    led, bars = AuditLog(tmp_path / "l.jsonl"), world()
    monkeypatch.setattr(il, "SPEC_HASH", "earlier")
    il.record(led, DAY, "10:30", il.projections(bars, DAY, "10:30"), now=NOW)
    monkeypatch.undo()
    assert il.grade(led, bars, DAY)[0]["payload"]["spec_hash"] == "earlier"
    sc = il.scorecard(led)
    assert sc["graded"] == sc["sessions"] == 0 and sc["by_snapshot"] == {} and sc["recorded"] == 1
    assert [(x["day"], x["snapshot"], x["n"]) for x in sc["superseded"]] == [(DAY, "10:30", N_SYM)]
