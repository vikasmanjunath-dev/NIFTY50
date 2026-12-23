"""Forward intraday ledger (T-180, KR8.2, KR8.3, IF-26): every volume and range projection is written to a hash-chained log at the moment it is made
and graded at the close, so the live scorecard cannot be tuned after the fact. Local only (D-014): the file sits in data/processed, which is never published.

Two projections per name at 10:30, 11:30 and 13:00, both from completed bars only (the SPEC below is hashed into every entry):
  volume: full-session feed volume = volume so far / the stock's median share of the day's volume traded by then (T-172 baseline "cum / share"),
          10th and 90th percentiles of the earlier sessions' (actual / projection) ratio;
  range:  the rest of the day's high-low range as a fraction of the price at the snapshot = the stock's EWMA of full-day ranges (half-life 5 sessions)
          times the 10th, 50th and 90th percentiles of the earlier sessions' (remaining / EWMA) ratio (T-173 baseline).
A projection can only be recorded on the day it is made (no back-filling); grading needs the session to have closed. Descriptive context, never a signal (D-013)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST, day_slot
from nifty_analyser.features import range_clock as rc
from nifty_analyser.features import volume_clock as vc
from nifty_analyser.ops.audit import AuditLog, digest

SNAPSHOTS = ("10:30", "11:30", "13:00")
QS = (0.1, 0.5, 0.9)
LAST_BAR = "15:25"            # a session is complete for a name once its 15:25 bar exists
MIN_COMPLETE = 0.8            # share of recorded names whose session must be complete before a day is graded
MIN_HISTORY_ROWS = 200        # earlier (name, session) rows needed for the ratio quantiles
SPEC = {"version": 2, "registered": "2026-12-23", "snapshots": SNAPSHOTS, "quantiles": QS,
        "volume": {"projection": "cum / median share (60 earlier sessions, min 30)", "target": "sum of feed volume of the stored bars of the session after the opening bar, whose volume the feed reports only for same-day requests (B-94)",
                   "band": "10th and 90th percentile of earlier actual / projection, all names pooled", "history": "features/volume_clock.day_table base2"},
        "range": {"projection": "EWMA(half-life 5 sessions, min 20) of full-day (high - low) / close, times quantiles of earlier remaining / EWMA",
                  "target": "(max high - min low of bars starting at or after the snapshot) / close of the last bar before it", "history": "features/range_clock.day_table"}}
SPEC_HASH = digest(SPEC)


CLOSED_BY = "15:00"        # a past session with no bar from here on is treated as incomplete


def _kind_rows(ledger: AuditLog, kind: str, day: str | None = None) -> list[dict]:
    return [e for e in ledger.read() if e["kind"] == kind and (day is None or e["payload"]["day"] == day)]


def _slot_day(bars: pd.DataFrame) -> pd.DataFrame:
    day, slot = day_slot(bars.event_time)
    return bars.assign(day=day, slot=slot)


def projections(bars5: pd.DataFrame, day: str, cut: str) -> pd.DataFrame:
    """Per name, the volume and range projections for `day` made at `cut`, from bars completed before it: earlier sessions in full, today's bars starting before `cut`."""
    x = _slot_day(bars5.drop_duplicates(["symbol", "event_time"]))
    # A past session cut off before the close (a tick-only fetch never completed) would pass a part-day volume and range off as the full day.
    past = x[x.day < day]
    past = past[past.groupby(["symbol", "day"]).slot.transform("max") >= CLOSED_BY]
    # A name whose feed has not reached the last bar before the cut would be projected from too little volume: leave it out.
    now_ = x[(x.day == day) & (x.slot < cut)]
    before = (pd.Timestamp(f"{day} {cut}") - pd.Timedelta(minutes=5)).strftime("%H:%M")
    x = pd.concat([past, now_[now_.symbol.isin(now_[now_.slot == before].symbol)]])
    vt = vc.day_table(x, cut=cut)
    vh, vtoday = vt[vt.day < day], vt[vt.day == day].set_index("symbol")
    rt = rc.day_table(x.drop(columns=["day", "slot"]), cut)
    rh = rt[rt.day < day]
    if len(vh) < MIN_HISTORY_ROWS or len(rh) < MIN_HISTORY_ROWS or vtoday.empty:
        return pd.DataFrame()
    qv = np.quantile(vh.full / vh.base2, QS)
    qr = np.quantile(rh.remaining / rh.ewma, QS)
    full = x[x.day < day].groupby(["symbol", "day"]).agg(hi=("high", "max"), lo=("low", "min"), cl=("close", "last"))
    full["rng"] = (full.hi - full.lo) / full.cl
    ewma = full.rng.groupby(level=0).apply(lambda s: s.ewm(halflife=5.0, min_periods=20).mean().iloc[-1]).rename("ewma")
    px = x[(x.day == day)].sort_values("event_time").groupby("symbol").close.last().rename("px")
    out = vtoday[["cum", "base2"]].join(ewma, how="inner").join(px, how="inner").dropna()
    out = out[(out.ewma > 0) & (out.base2 > 0)]
    for tau, a, b in zip(QS, qv, qr):
        out[f"vol_{int(tau * 100)}"] = out.base2 * a
        out[f"rng_{int(tau * 100)}"] = out.ewma * b
    return out.drop(columns=["base2", "ewma"]).rename(columns={"cum": "cum_volume"}).reset_index().rename(columns={"index": "symbol"})


def _clock(now) -> pd.Timestamp:
    return pd.Timestamp.now(tz=IST) if now is None else pd.Timestamp(now).tz_convert(IST)


def record(ledger: AuditLog, day: str, snapshot: str, proj: pd.DataFrame, now=None) -> dict | None:
    """Append one entry for (day, snapshot). Refused outside the session day or before the snapshot time (nothing can be projected from the future or back-filled).
    Returns the entry, or None when that (day, snapshot) is already recorded."""
    if snapshot not in SNAPSHOTS:
        raise ValueError(f"snapshot must be one of {SNAPSHOTS}")
    now, asof = _clock(now), pd.Timestamp(f"{day} {snapshot}", tz=IST)
    if now < asof:
        raise ValueError(f"{snapshot} on {day} has not happened yet")
    if now.strftime("%Y-%m-%d") != day:
        raise ValueError(f"projections can only be recorded on the session day ({day}), not on {now.date()}: no back-filling")
    if proj.empty:
        raise ValueError("no projections to record (history too short)")
    cols = ["symbol", "px", "cum_volume", "vol_10", "vol_50", "vol_90", "rng_10", "rng_50", "rng_90"]
    rows = [[r.symbol, *(round(float(getattr(r, c)), 6 if c.startswith("rng") else 2) for c in cols[1:])] for r in proj[cols].itertuples()]
    payload = {"day": day, "snapshot": snapshot, "asof": asof.isoformat(), "spec_hash": SPEC_HASH, "n": len(rows), "columns": cols, "rows": rows}
    return ledger.append("intraday_projection", payload, unless=lambda es: any(e["kind"] == "intraday_projection" and e["payload"]["day"] == day and e["payload"]["snapshot"] == snapshot for e in es))


def _score(y: np.ndarray, lo: np.ndarray, mid: np.ndarray, hi: np.ndarray) -> dict:
    ape = np.abs(mid - y) / y
    return {"coverage_80": float(((y >= lo) & (y <= hi)).mean()), "mean_abs_pct_error": float(ape.mean()), "median_abs_pct_error": float(np.median(ape)),
            "median_log_bias": float(np.median(np.log(y / mid)))}


def grade(ledger: AuditLog, bars5: pd.DataFrame, day: str, now=None) -> list[dict]:
    """For every recorded, ungraded (day, snapshot): compare with what happened and append a grade entry. Returns the entries written;
    nothing is written while fewer than MIN_COMPLETE of the recorded names have their 15:25 bar (the session has not closed)."""
    x = _slot_day(bars5.drop_duplicates(["symbol", "event_time"]))
    x = x[x.day == day]
    done = {e["payload"]["snapshot"] for e in _kind_rows(ledger, "intraday_grade", day)}
    written = []
    for e in _kind_rows(ledger, "intraday_projection", day):
        p = e["payload"]
        if p["snapshot"] in done:
            continue
        pr = pd.DataFrame(p["rows"], columns=p["columns"]).set_index("symbol")
        closed = x[x.slot == LAST_BAR].symbol.unique()
        pr["complete"] = pr.index.isin(closed)
        if pr.complete.mean() < MIN_COMPLETE:
            continue
        g = pr[pr.complete]
        vol = vc.comparable_volume(x).groupby("symbol").volume.sum().reindex(g.index)
        after = x[x.slot >= p["snapshot"]].groupby("symbol").agg(hi=("high", "max"), lo=("low", "min")).reindex(g.index)
        rng = (after.hi - after.lo) / g.px
        ok = (vol > 0) & (rng > 0)
        v, r, gg = vol[ok].to_numpy(float), rng[ok].to_numpy(float), g[ok]
        payload = {"day": day, "snapshot": p["snapshot"], "spec_hash": p["spec_hash"], "projection_seq": e["seq"], "projection_hash": e["hash"], "n": int(ok.sum()), "ungraded": int(len(pr) - ok.sum()),
                   "volume": _score(v, gg.vol_10.to_numpy(), gg.vol_50.to_numpy(), gg.vol_90.to_numpy()), "range": _score(r, gg.rng_10.to_numpy(), gg.rng_50.to_numpy(), gg.rng_90.to_numpy())}
        entry = ledger.append("intraday_grade", payload, unless=lambda es, d=day, s=p["snapshot"]: any(q["kind"] == "intraday_grade" and q["payload"]["day"] == d and q["payload"]["snapshot"] == s for q in es))
        if entry:
            written.append(entry)
    return written


def scorecard(ledger: AuditLog) -> dict:
    """Running totals from the grade entries, per snapshot, weighted by names; target 80% coverage (KR8.2 and KR8.3 accept 75 to 85%). Totals use only entries
    made under the current SPEC; grades from an earlier definition are listed apart under `superseded`, never mixed in and never hidden."""
    ok, bad = ledger.verify()
    graded = [e["payload"] for e in _kind_rows(ledger, "intraday_grade")]
    rows = [r for r in graded if r["spec_hash"] == SPEC_HASH]
    old = [{"day": r["day"], "snapshot": r["snapshot"], "n": r["n"], "volume_coverage_80": r["volume"]["coverage_80"], "range_coverage_80": r["range"]["coverage_80"]}
           for r in graded if r["spec_hash"] != SPEC_HASH]
    out = {"chain_ok": ok, "first_bad_seq": bad, "sessions": len({r["day"] for r in rows}), "recorded": len(_kind_rows(ledger, "intraday_projection")), "graded": len(rows), "superseded": old, "by_snapshot": {}}
    for s in SNAPSHOTS:
        rs = [r for r in rows if r["snapshot"] == s]
        if not rs:
            continue
        n = np.array([r["n"] for r in rs], float)
        cell = {"sessions": len(rs), "names_graded": int(n.sum())}
        for k in ("volume", "range"):
            cov = float(np.average([r[k]["coverage_80"] for r in rs], weights=n))
            cell[k] = {"coverage_80": cov, "within_75_85": bool(0.75 <= cov <= 0.85), "mean_abs_pct_error": float(np.average([r[k]["mean_abs_pct_error"] for r in rs], weights=n))}
        out["by_snapshot"][s] = cell
    return out
