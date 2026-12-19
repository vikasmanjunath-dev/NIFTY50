import pandas as pd

from nifty_analyser.features import journal_summary as js


def _trips(n=40):
    rows = []
    for i in range(n):
        d = f"2026-12-{1 + i % 20:02d}"
        rows.append(dict(symbol="A", day=d, entry_time=pd.Timestamp(f"{d} 09:30"), exit_time=pd.Timestamp(f"{d} 09:50"), hold_min=20.0,
                         gross=10.0 if i % 2 else -4.0, charges=1.0, net=9.0 if i % 2 else -5.0))
    return pd.DataFrame(rows)


def test_buckets_cover_the_session_and_unknown_times():
    assert [js.bucket_of(pd.Timestamp(f"2026-12-17 {t}")) for t in ("09:15", "09:59", "10:00", "15:29")] == ["09:15-10:00", "09:15-10:00", "10:00-11:30", "15:00-15:30"]
    assert js.bucket_of(pd.NaT) == "unknown" and js.bucket_of(pd.Timestamp("2026-12-17 16:00")) == "outside"


def test_bucket_table_has_n_interval_and_thin_flag():
    b = js.by_bucket(_trips()).iloc[0]
    assert b.n == 40 and b.low <= b.mean_net <= b.high and b.thin == False and b.charges_share == 0.2   # noqa: E712  (40 charges / 200 gross profit)
    assert js.by_bucket(_trips(5)).iloc[0].thin


def test_overtrading_counts_days_and_quick_reentries_after_a_loss():
    t = pd.DataFrame([dict(symbol="A", day="2026-12-17", entry_time=pd.Timestamp("2026-12-17 09:30"), exit_time=pd.Timestamp("2026-12-17 09:40"), net=-5.0),
                      dict(symbol="A", day="2026-12-17", entry_time=pd.Timestamp("2026-12-17 09:45"), exit_time=pd.Timestamp("2026-12-17 10:00"), net=3.0),
                      dict(symbol="A", day="2026-12-17", entry_time=pd.Timestamp("2026-12-17 11:00"), exit_time=pd.Timestamp("2026-12-17 11:10"), net=1.0)])
    o = js.overtrading(t, per_day_limit=2)
    assert o == {"days_over_limit": 1, "days": 1, "quick_reentries_after_loss": 1, "trades": 3}


def test_summary_of_nothing_is_just_zero():
    assert js.summary(_trips(0)) == {"n": 0} and js.summary(_trips(40))["charges"] == 40.0
