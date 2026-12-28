"""E8 pre-trade checklist, E12 exposure to a 1% market move, C12 correlation alarm, C11 factor lens."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, money, param, pct, stock_link, symbol_of, table, times, stored
from nifty_analyser.desk.meetings import announced
from nifty_analyser.desk.news import ranked
from nifty_analyser.desk.session import regime

MOST = 500
HOLDINGS = param("holdings", "Holdings as SYMBOL:rupees, comma separated", "")


@card("checklist", "Before you trade", "Risk", "News, results meetings, red flags and the usual range for one stock.",
      "Stored filings, board-meeting notices, daily prices and desk/baselines.json", (param("symbol", "Stock", "INFY"),))
def checklist(store: Store, symbol: str = "INFY") -> dict:
    s = symbol_of(symbol)
    day = store.now.normalize()
    docs = store.filings()
    docs = docs[docs.symbol == s]
    recent = ranked(store, docs[docs["at"] >= day - pd.Timedelta(days=1)]) if len(docs) else []
    flagged = [x for x in (ranked(store, docs[docs["at"] >= day - pd.Timedelta(days=14)]) if len(docs) else []) if x["flags"]]
    soon = []
    for k in range(4):
        d = str((day + pd.Timedelta(days=k)).date())
        try:
            if s in announced(store, d):
                soon.append(d)
        except NoData:
            break
    b = store.base["symbols"].get(stored(s), {})
    try:
        d = store.daily(s).tail(60)
        usual = float(((d.high - d.low) / d.open).median()) if len(d) >= 20 else None
    except NoData:
        usual = None
    rows = [["Filings since yesterday", f"{len(recent)}: " + ", ".join(sorted({x['group'] for x in recent})) if recent else "none stored"],
            ["Results meeting, next 3 days", ", ".join(soon) if soon else "none announced"],
            ["Red flags, past 14 days", ", ".join(sorted({f for x in flagged for f in x["flags"]})) if flagged else "none found"],
            ["Usual day range, last 60 sessions", pct(usual) if usual else "not stored"],
            ["Past results days", times(b["results_range_x"]) + " usual range" if b.get("results_n", 0) >= 4 else "too few"],
            ["Session today", regime(str(day.date()))["name"]],
            ["Spread and depth", "not available: no order-book data"]]
    return {"asof": str(day.date()), "tables": [table(["Check", "Answer"], rows, s)],
            "notes": ["None found means none in the stored filings, which may be behind. It is not a clean bill."]}


def parse(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    parts = str(text).split(",")
    if len(parts) > MOST:
        raise NoData(f"At most {MOST} holdings can be read at once.")
    for part in parts:
        if not part.strip():
            continue
        sym, _, value = part.rpartition(":")
        try:
            amount = float(value)
        except ValueError:
            raise NoData("Write holdings as INFY:50000, TCS:25000.") from None
        if not (0 < amount < 1e12):
            raise NoData("Each amount must be a positive number of rupees.")
        out[symbol_of(sym)] = out.get(symbol_of(sym), 0) + amount
    if not out:
        raise NoData("Enter holdings as INFY:50000, TCS:25000, or add them on the Portfolio page.")
    return out


def returns(store: Store, symbols: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Daily returns of the past 250 sessions; names without enough history are listed separately."""
    have, missing = {}, []
    for s in symbols:
        try:
            r = store.daily(s).close.pct_change().tail(250)
        except NoData:
            r = None
        if r is None or r.count() < 60:
            missing.append(s)
        else:
            have[s] = r.where(r.abs() < 0.3)          # an unadjusted split is not a move
    return pd.DataFrame(have), missing


@card("exposure", "What a 1% market move means", "Risk", "Rupees your holdings have typically moved when the Nifty moved 1%.",
      "Stored daily prices and the Nifty 50 index, past 250 sessions", (HOLDINGS,))
def exposure(store: Store, holdings: str = "") -> dict:
    mine = parse(holdings)
    rets, missing = returns(store, list(mine))
    index = store.daily_index().close.pct_change()
    rows, total, last = [], 0.0, ""
    for s in rets:
        both = pd.concat([rets[s], index], axis=1, join="inner").dropna()
        if len(both) < 60:
            missing.append(s)
            continue
        beta = both.iloc[:, 0].cov(both.iloc[:, 1]) / both.iloc[:, 1].var()
        total, last = total + mine[s] * beta * 0.01, max(last, both.index[-1])
        rows.append([stock_link(s), money(mine[s]), f"{beta:.2f}", money(mine[s] * beta * 0.01), str(len(both))])
    if not rows:
        raise NoData("No holding has enough stored history.")
    notes = ["Beta over the past year. In a sharp fall stocks tend to move together more than this."]
    if missing:
        notes.insert(0, f"Left out for want of history: {', '.join(sorted(missing))}.")
    return {"asof": last, "tiles": [["A 1% Nifty move", money(total), "typical change in these holdings"]],
            "tables": [table(["Stock", "Held", "Beta", "Per 1% market move", "Days"], rows)], "notes": notes}


@card("correlation", "Holdings that move as one", "Risk", "Pairs whose moves over the past month track each other closely.",
      "Stored daily prices", (HOLDINGS,))
def correlation(store: Store, holdings: str = "") -> dict:
    mine = parse(holdings)
    rets, missing = returns(store, list(mine))
    if rets.shape[1] < 2:
        raise NoData("Two or more holdings with stored history are needed.")
    now, year = rets.tail(21).corr(min_periods=15), rets.corr(min_periods=60)
    rows = [(now.loc[a, b], year.loc[a, b], a, b) for i, a in enumerate(rets.columns) for b in rets.columns[i + 1:]]
    rows = sorted((r for r in rows if pd.notna(r[0]) and r[0] >= 0.6), reverse=True)
    return {"asof": str(rets.dropna(how="all").index.max()), "tiles": [["Pairs at 0.6 or more", str(len(rows)), "past 21 sessions"]],
            "tables": [table(["Pair", "Past month", "Past year"], [[f"{a} and {b}", f"{n:.2f}", "–" if pd.isna(y) else f"{y:.2f}"] for n, y, a, b in rows[:30]])],
            "notes": ["A month is only 21 sessions, so a pair can cross the line by chance. Names that move together are closer to one position than two."]
            + ([f"Left out for want of history: {', '.join(missing)}."] if missing else [])}


@card("factors", "What your holdings lean on", "Risk", "Whether your money sits mostly in small companies or recent winners.",
      "Nifty 500 daily store (data/processed/m500_days.parquet)", (HOLDINGS,))
def factors(store: Store, holdings: str = "") -> dict:
    mine = parse(holdings)
    path = store.processed / "m500_days.parquet"
    if not path.exists():
        raise NoData("The Nifty 500 daily store is not built.")
    d = pd.read_parquet(path, columns=["symbol", "segment", "sector", "event_time", "close", "ret"])
    d = d[d.event_time <= store.now].sort_values("event_time")
    wide = d.assign(ret=d.ret.where(d.ret.abs() < 0.3)).pivot_table(index="event_time", columns="symbol", values="ret")
    if len(wide) < 100:
        raise NoData("Too little history in the store.")
    past = wide.iloc[:-21].tail(230)
    momentum = ((1 + past.fillna(0)).prod() - 1).where(past.count() >= 100).rank(pct=True)
    calm = wide.tail(60).std().where(wide.tail(60).count() >= 40).rank(pct=True)
    info = d.drop_duplicates("symbol", keep="last").set_index("symbol")
    held = [s for s in mine if s in info.index]
    if not held:
        raise NoData("None of these holdings is in the Nifty 500 store.")
    w = pd.Series({s: mine[s] for s in held}) / sum(mine[s] for s in held)
    seg = w.groupby(info.segment.reindex(held)).sum()
    sec = w.groupby(info.sector.reindex(held)).sum().sort_values(ascending=False)
    lean = lambda r: "–" if r.reindex(held).isna().all() else pct((w * r.reindex(held).fillna(0.5)).sum(), 0)  # noqa: E731
    return {"asof": str(d.event_time.iloc[-1].date()),
            "tiles": [["Small companies", pct(seg.get("small", 0), 0), "of value"], ["Momentum rank", lean(momentum), "50% is average, higher is past winners"],
                      ["Swing rank", lean(calm), "50% is average, higher swings more"], ["Largest sector", pct(sec.iloc[0], 0), str(sec.index[0])]],
            "tables": [table(["Sector", "Share of value"], [[str(k), pct(v, 0)] for k, v in sec.items()])],
            "notes": [f"Momentum: past year excluding the latest month, ranked among {wide.shape[1]} names.",
                      f"Not in the store: {', '.join(s for s in mine if s not in held)}." if len(held) < len(mine) else "Every holding is covered."]}
