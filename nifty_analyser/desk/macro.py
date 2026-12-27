"""C9 regime badge, B17 macro clock, A21 global shock map."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.ops.routes.common import current_symbol
from nifty_analyser.desk.core import NoData, Store, card, param, pct, signed, stock_link, table


def vix_regime(store: Store) -> dict:
    """Yesterday's India VIX close against the 250 closes up to it: calm under the 33rd percentile, stressed over the 80th."""
    v = store.parquet("macro_india_vix.parquet")
    if v is None:
        raise NoData("No India VIX history is stored.")
    v = v[v.event_time.dt.strftime("%Y-%m-%d") < str(store.now.date())].sort_values("event_time").tail(250)
    if len(v) < 250:
        raise NoData("Less than 250 VIX closes are stored.")
    last = v.iloc[-1]
    if (store.now - last.available_time).days > 5:
        raise NoData(f"The stored VIX ends on {last.event_time:%d %b %Y}, too old for a badge.")
    rank = float((v.close <= last.close).mean())
    return {"name": "calm" if rank < 0.33 else "stressed" if rank > 0.80 else "normal", "vix": float(last.close), "rank": rank,
            "day": f"{last.event_time:%Y-%m-%d}"}


@card("regime", "Calm, normal or stressed", "Market", "India VIX against its past year, and whether that changed day ranges.",
      "India VIX (stored); reports/catalogue_tables2.json")
def regime_card(store: Store) -> dict:
    r = vix_regime(store)
    t = store.tables.get("regime", {})
    rows = [[k, f"{t[k]['fit']['range_x_median']}×", str(t[k]["fit"]["days"]), f"{t[k]['check']['range_x_median']}×", str(t[k]["check"]["days"])]
            for k in ("calm", "normal", "stressed") if k in t]
    return {"asof": r["day"], "tiles": [["Regime", r["name"], f"VIX {r['vix']:.2f}"], ["Percentile", pct(r["rank"], 0), "of the past 250 sessions"]],
            "tables": [table(["Regime", "Range vs usual 2022-24", "Days", "Range vs usual 2025", "Days"], rows)],
            "notes": ["The test failed: in 2025, stressed days ranged about as widely as calm ones against each stock's own usual. "
                      "So the badge describes the market's mood and changes no other figure.", "VIX is about the size of moves, not direction."]}


@card("clock", "Macro event clock", "Market", "Scheduled events ahead with the dates this app has on file.",
      "data/raw/fomc_dates.csv (US Federal Reserve decision dates)")
def clock(store: Store) -> dict:
    path = store.raw / "fomc_dates.csv"
    if not path.exists():
        raise NoData("No event dates are stored.")
    dates = pd.to_datetime(pd.read_csv(path, comment="#").iloc[:, -1], errors="coerce").dropna().sort_values()
    today = pd.Timestamp(store.now.date())
    ahead = dates[dates >= today].head(6)
    if not len(ahead):
        raise NoData("The stored event dates are all in the past.")
    return {"asof": str(today.date()), "tables": [table(["US decision date", "Days away", "First Indian session that can react"],
            [[str(d.date()), str((d - today).days), str((d + pd.offsets.BDay(1)).date())] for d in ahead])],
            "notes": ["The US decision is published after the Indian close, so India reacts the next session.",
                      "RBI, CPI and budget dates are not stored, so they are left out rather than guessed."]}


DRIVERS = {"crude": ("macro_brent_crude.parquet", "Brent crude"), "rupee": ("macro_usd_inr.parquet", "Dollar in rupees"), "US": ("global/spx.parquet", "S&P 500")}


def series(store: Store, name: str) -> pd.Series:
    d = store.parquet(DRIVERS[name][0])
    if d is None:
        raise NoData(f"No {DRIVERS[name][1]} history is stored.")
    d = d[d.available_time <= store.now]
    s = d.set_index(d.available_time.dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")).close
    return s[~s.index.duplicated(keep="last")]


@card("shock", "Global move to exposed stocks", "Market", "Which stocks have moved most with crude, the rupee or US shares.",
      "Stored daily series and Nifty 50 daily prices", (param("driver", "Driver", "crude", "select", list(DRIVERS)),))
def shock(store: Store, driver: str = "crude") -> dict:
    if driver not in DRIVERS:
        raise NoData("Choose crude, rupee or US.")
    x = series(store, driver)
    last_move = x.pct_change().iloc[-1]
    # a close made public on a given morning is matched to that day's Indian session
    rets = x.pct_change().tail(260)
    rows = []
    for path in sorted(store.raw.glob("NSE_*.parquet")):
        if "INDEX" in path.name:
            continue
        d = store.parquet(path.name)
        d = d[d.available_time <= store.now].tail(261)
        y = pd.Series(d.close.to_numpy(), d.event_time.dt.strftime("%Y-%m-%d")).pct_change()
        y = y.where(y.abs() < 0.3)          # an unadjusted split is not a move
        both = pd.concat([y, rets], axis=1, join="inner").dropna()
        if len(both) < 150:
            continue
        c = both.corr().iloc[0, 1]
        beta = c * both.iloc[:, 0].std() / both.iloc[:, 1].std()
        rows.append((c, beta, len(both), current_symbol(str(d.instrument_id.iloc[-1]))))
    if not rows:
        raise NoData("Not enough shared history to compare.")
    rows.sort(key=lambda r: -abs(r[0]))
    weak = sum(abs(r[0]) < 0.2 for r in rows)
    return {"asof": x.index[-1], "tiles": [[DRIVERS[driver][1], signed(last_move), "latest stored change"], ["Weak links", f"{weak} of {len(rows)}", "correlation under 0.2"]],
            "tables": [table(["Stock", "Correlation", "Typical move per 1% in the driver", "Days"],
                             [[stock_link(s), f"{c:+.2f}".replace("-", "−"), f"{b:+.2f}%".replace("-", "−"), str(n)] for c, b, n, s in rows[:12]])],
            "notes": ["Past year of daily closes. A correlation under about 0.2 is too weak to mean much.",
                      "It describes how they have moved together, not what either will do."]}
