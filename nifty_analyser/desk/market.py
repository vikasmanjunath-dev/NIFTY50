"""A12 sympathy map, B11 circuit watch, B14 delivery footprint, from the stored Nifty 500 daily table and intraday state."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.desk.bars import view
from nifty_analyser.desk.core import NoData, Store, card, pct, signed, stock_link, symbol_of, param, table, times
from nifty_analyser.desk.tape import sectors


def latest_day(store: Store) -> pd.DataFrame:
    path = store.processed / "m500_days.parquet"
    if not path.exists():
        raise NoData("The Nifty 500 daily table is not built.")
    d = pd.read_parquet(path)
    d = d[d.event_time <= store.now]
    return d[d.event_time == d.event_time.max()]


@card("limits", "At a price limit", "Market", "Stocks whose last stored session ended at a price limit.",
      "Nifty 500 daily table (limit_day is read from the price pattern, not from an exchange list)")
def limits(store: Store) -> dict:
    d = latest_day(store)
    hit = d[d.limit_day].sort_values("ret")
    if not len(hit):
        raise NoData(f"No stock in the table looked stuck at a limit on {d.event_time.iloc[0]:%d %b %Y}.")
    return {"asof": str(d.event_time.iloc[0].date()), "tables": [table(["Stock", "Day change", "Sector"], [[stock_link(r.symbol), signed(r.ret), r.sector] for r in hit.itertuples()])],
            "notes": ["May be at a price limit: inferred from the day's bar. The F&O ban list and surveillance stages are not stored, so they are not shown."]}


@card("delivery", "Delivery footprint", "Market", "Where the share of volume taken to delivery was far from that stock's usual.",
      "NSE delivery data in the Nifty 500 daily table")
def delivery(store: Store) -> dict:
    d = latest_day(store).dropna(subset=["delivery_vs_usual", "delivery_pct"])
    d = d[~d.suspect]
    if not len(d):
        raise NoData("No delivery figures are stored for the last session.")
    top = d.reindex(d.delivery_vs_usual.abs().sort_values(ascending=False).index).head(30)
    rows = [[stock_link(r.symbol), f"{r.delivery_pct:.0f}%", f"{r.delivery_vs_usual:+.0f} points".replace("-", "−"), times(r.rel_volume), signed(r.ret)] for r in top.itertuples()]
    return {"asof": str(d.event_time.iloc[0].date()), "tables": [table(["Stock", "Delivered", "Against its usual", "Volume vs usual", "Day change"], rows)],
            "notes": ["High delivery means fewer of the shares were squared off the same day. It does not say who took them or why."]}


@card("sympathy", "Peers that tend to move too", "Market", "After a company files results, its sector peers have been busier at first.",
      "Stored 5-minute bars, sector names; reports/catalogue_tables3.json", (param("symbol", "Company that filed", "INFY"),))
def sympathy(store: Store, symbol: str = "INFY") -> dict:
    s = symbol_of(symbol)
    v = view(store)
    of = sectors(store, v.names)
    mine = of[v.idx(s)]
    if not mine:
        raise NoData(f"No sector is stored for {s}.")
    peers = [j for j, x in enumerate(of) if x == mine and v.names[j] != s]
    recent = v.range_x[-12:, :]
    rows = []
    for j in peers:
        x = pd.Series(recent[:, j]).mean()
        if pd.notna(x):
            rows.append((x, j))
    rows = [[stock_link(v.names[j]), times(float(x))] for x, j in sorted(rows, reverse=True)[:15]]
    t = store.tables.get("sympathy", {}).get("first_two_bars", {}).get("check")
    note = (f"In 2025, peers ranged a median {t['peer_median_x']:.1f}× usual in the two bars after a results filing, against {t['matched_x']:.1f}× otherwise "
            f"(n={t['events']} filings, 58 large stocks). A modest effect; an hour later it did not pass the test." if t else "No measured figure is stored.")
    return {"asof": v.asof, "tiles": [["Sector", mine, f"{len(peers)} peers"]], "tables": [table(["Peer", "Range vs usual, latest hour (whether or not a filing came)"], rows)],
            "notes": [note, "Peers share a sector label. Suppliers and customers are not mapped."]}


@card("indexchanges", "Index list changes", "Market", "Names that joined or left an index between the lists stored on this computer.",
      "data/raw/index_lists (dated copies of the exchange's constituent files)")
def index_changes(store: Store) -> dict:
    dated = sorted(p for p in (store.raw / "index_lists").glob("????-??-??") if p.is_dir() and p.name <= str(store.now.date()))
    if len(dated) < 2:
        raise NoData("Two dated copies of the index lists are needed.")
    rows, compared = [], 0
    for name in sorted({f.name for f in dated[-1].glob("*.csv")}):
        series = [(p.name, set(pd.read_csv(p / name).Symbol)) for p in dated if (p / name).exists()]
        compared = max(compared, len(series))
        for (_, before), (day, after) in zip(series, series[1:]):
            rows += [[day, name.removesuffix(".csv"), "joined", stock_link(s)] for s in sorted(after - before)]
            rows += [[day, name.removesuffix(".csv"), "left", stock_link(s)] for s in sorted(before - after)]
    note = [f"Compared {compared} stored copies, {dated[0].name} to {dated[-1].name}.",
            "The date is when a copy first showed the change, not the date it took effect. A renamed ticker shows as one leaving and one joining.",
            "No estimate of fund buying or selling is made."]
    return {"asof": dated[-1].name, "tables": [table(["Seen on", "Index", "Change", "Stock"], rows[::-1])], "notes": note}
