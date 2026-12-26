"""Time and memory budget for the intraday jobs on the last stored session of 499 names (T-200, KR8.6). Writes reports/intraday_budget.json.

Measured: prepare (once a session), snapshot per 5-minute bar, scanner, and the read-only API through the app, plus the peak memory of this process
(macOS reports bytes in ru_maxrss). Run it on an otherwise idle machine; numbers are for this Mac only."""
import glob
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient

from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data import instrument_master as im
from nifty_analyser.data import intraday_tags as tg
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.features import intraday_state as st
from nifty_analyser.ops import intraday_scanner as sc


def pct(xs, q):
    return round(float(np.percentile(xs, q)), 3)


def timed(fn, n):
    out = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return {"runs": n, "p50_s": pct(out, 50), "p95_s": pct(out, 95), "max_s": round(max(out), 3)}


def rss_mb():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(r / 1e6 if sys.platform == "darwin" else r / 1e3, 1)


def main() -> int:
    bars = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_bars" / "interval=5m" / "*.parquet")))], ignore_index=True)
    day = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d").max()
    daily = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "turnover_lacs"])
    tags = tg.tags(DATA_RAW_DIR / "index_lists", daily, set(im.CURRENT_SYMBOLS))
    base_mb = rss_mb()
    t = time.perf_counter()
    ctx = st.prepare(bars, day, tags)
    prepare_s = round(time.perf_counter() - t, 2)
    d = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    today = bars[d == day]
    asofs = [pd.Timestamp(f"{day} 09:20", tz=IST) + pd.Timedelta(minutes=5 * k) for k in range(0, 75, 3)]
    it = iter(asofs * 2)
    snap = timed(lambda: st.snapshot(ctx, today, next(it)), len(asofs) * 2)
    states = st.snapshot(ctx, today, pd.Timestamp(f"{day} 15:30", tz=IST))
    conds = [["rvol", ">", 2.0], ["above_vwap", "==", True]]
    scan = timed(lambda: sc.scan(states, conds, sort="rvol", desc=True, page=0, size=50), 100)
    from nifty_analyser.ops.api import create_app
    from nifty_analyser.ops.intraday_api import Intraday500
    from nifty_analyser.ops.market500 import Market500
    from nifty_analyser.ops.refresh import Refresher
    from nifty_analyser.ops.web import WebData, attach_web
    from tests.test_web import Ctx
    states.to_parquet(DATA_PROCESSED_DIR / "i500_states.parquet", index=False) if not (DATA_PROCESSED_DIR / "i500_states.parquet").exists() else None
    app_ctx = Ctx(DATA_PROCESSED_DIR)
    app = attach_web(create_app(app_ctx), app_ctx, WebData(app_ctx, DATA_PROCESSED_DIR, DATA_PROCESSED_DIR, DATA_PROCESSED_DIR), Refresher([sys.executable, "-c", "print(1)"]),
                     market500=Market500(DATA_PROCESSED_DIR, DATA_PROCESSED_DIR), intraday=Intraday500(DATA_PROCESSED_DIR))
    c = TestClient(app, base_url="http://127.0.0.1")
    api = {name: timed(lambda u=u: c.get(u).raise_for_status(), 40) for name, u in
           {"states": "/api/i500/states?size=50", "scan": "/api/i500/scan?cond=rvol%7C%3E%7C2&sort=rvol&size=50", "breadth": "/api/i500/breadth", "play": "/api/i500/play",
            "stock": "/api/i500/stock/RELIANCE", "replay_frame": f"/api/i500/replay/{day}/11:00"}.items()}
    rep = {"day": day, "names": int(len(states)), "prepare_s_once_per_session": prepare_s, "snapshot": snap, "scanner": scan, "api": api,
           "peak_memory_mb": rss_mb(), "memory_before_prepare_mb": base_mb,
           "targets": {"snapshot_p95_s": 20, "scanner_p95_s": 1, "bar_to_snapshot_p95_s": 10}}
    rep["pass"] = snap["p95_s"] <= 20 and scan["p95_s"] <= 1 and all(v["p95_s"] <= 1 for v in api.values())
    (PROJECT_ROOT / "reports" / "intraday_budget.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("prepare_s_once_per_session", "snapshot", "scanner", "peak_memory_mb", "pass")}))
    print({k: v["p95_s"] for k, v in api.items()})
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
