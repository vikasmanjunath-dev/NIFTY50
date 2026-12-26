"""Forecast 5- and 20-day volatility for current index members, record them in the forward ledger, score matured ones."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.models.day_range import dataset, grade_ranges, latest_ranges, ranges_as_recorded, record_ranges
from nifty_analyser.ops.vol_forecast import HISTORY_DIR
from nifty_analyser.config import DATA_PROCESSED_DIR, REPORTS_DIR
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.snapshot_inputs import save
from nifty_analyser.ops.vol_forecast import (EVENT_FEATURE_HORIZONS, EXTRA_FEATURE_HORIZONS, as_recorded, latest_forecasts, load_history_training, load_meetings, 
                                          load_inputs, record, score)

if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    bars, vix, announcements = load_inputs()
    meetings = load_meetings()
    ledger = AuditLog(DATA_PROCESSED_DIR / "vol_ledger.jsonl")
    latest = {}
    seen = {"bars": bars, "vix": vix, "announcements": announcements, "meetings": meetings}
    quantiles_used, any_new = {}, False
    for horizon in (5, 20):
        rp = REPORTS_DIR / f"vol_ranges_h{horizon}.json"
        quantiles = json.loads(rp.read_text())["live_quantiles"] if rp.exists() else None
        f = latest_forecasts(bars, horizon, vix, announcements, quantiles=quantiles, history=(history := load_history_training(horizon, meetings=meetings)), meetings=meetings)
        new = record(ledger, f, "v5-history-events" if meetings is not None and history is not None and horizon in EVENT_FEATURE_HORIZONS else "v2" if history is None else "v4-history-extra" if horizon in EXTRA_FEATURE_HORIZONS else "v3-history")
        date = str(f.event_time.iloc[0].date())
        seen[f"history_{horizon}"], quantiles_used[str(horizon)], any_new = history, quantiles, any_new or new
        latest[str(horizon)] = {"data_date": date, "forecasts": {r.instrument_id: {
            "prob_above_usual": round(float(r.prob_above_usual), 4), "forecast_vol_annualised": round(float(r.forecast_vol_annualised), 4),
            "usual_vol_annualised": round(float(r.usual_vol_annualised), 4),
            **({"move_low_90": round(float(r.move_low_90), 4), "move_high_90": round(float(r.move_high_90), 4)} if quantiles else {})} for r in f.itertuples()}}
        as_recorded(latest[str(horizon)]["forecasts"], ledger, date, horizon)
        print(f"h={horizon} data={date} names={len(f)} recorded={new}")
        print(f.head(5).drop(columns=["event_time", "med_rv", "horizon_days"]).to_string(index=False))
    tmp = DATA_PROCESSED_DIR / "volatility_latest.tmp"
    tmp.write_text(json.dumps(latest))
    tmp.replace(DATA_PROCESSED_DIR / "volatility_latest.json")      # readers never see half a file
    print("forward scorecard:", json.dumps(score(ledger, bars)) or "{}", "| chain ok:", ledger.verify()[0])

    if any_new:   # what this record saw, for scripts/study/replay_forecast.py; never blocks the forecast
        try:
            save(DATA_PROCESSED_DIR / "input_snapshots", date, seen, {"quantiles": quantiles_used})
        except Exception as exc:  # noqa: BLE001
            print(f"input snapshot failed, the forecast itself is recorded: {exc}")

    try:   # next-session range: runs after the volatility record is safe, and never blocks it
        history = None
        if (HISTORY_DIR / "bars.parquet").exists():
            old, old_vix = pd.read_parquet(HISTORY_DIR / "bars.parquet"), pd.read_parquet(HISTORY_DIR / "india_vix.parquet")
            for frame in (old, old_vix):
                for c in ("event_time", "available_time"):
                    frame[c] = pd.to_datetime(frame[c], utc=True).dt.tz_convert("Asia/Kolkata").astype("datetime64[ns, Asia/Kolkata]")
            history = dataset(old[old.quality_flag != "FAIL"], old_vix[old_vix.quality_flag != "FAIL"], None, meetings)[0]
        day = pd.Timestamp(latest["5"]["data_date"], tz="Asia/Kolkata")
        ranges = latest_ranges(bars, vix, announcements, meetings, history, latest_date=day)
        range_ledger = AuditLog(DATA_PROCESSED_DIR / "range_ledger.jsonl")
        recorded = record_ranges(range_ledger, ranges)
        bands = {r.instrument_id: {"low": round(float(r.low), 5), "high": round(float(r.high), 5), "atr": round(float(r.atr), 5)} for r in ranges.itertuples()}
        ranges_as_recorded(bands, range_ledger, latest["5"]["data_date"])
        tmp = DATA_PROCESSED_DIR / "range_latest.tmp"
        tmp.write_text(json.dumps({"data_date": latest["5"]["data_date"], "score": grade_ranges(range_ledger, bars),
                                   "forecasts": bands}))
        tmp.replace(DATA_PROCESSED_DIR / "range_latest.json")
        print(f"next-day range: data={latest['5']['data_date']} names={len(ranges)} recorded={recorded}")
    except Exception as exc:  # noqa: BLE001
        sys.exit(f"next-day range failed (volatility forecasts were saved): {exc}")
