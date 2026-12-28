"""B11, B13, B16, B17 from files you supply. The app fetches none of these; without a file a card says which one it wants.

data/raw/owner/fno_ban.csv (date,symbol), expiries.csv (date,what) and events.csv (date,event). Bulk deals are uploaded on the card."""
from __future__ import annotations

import io

import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, money, param, signed, stock_link, table
from nifty_analyser.ops.tradebook import MAX_BYTES


def own(store: Store, name: str, columns: tuple[str, str]) -> pd.DataFrame:
    path = store.raw / "owner" / name
    if not path.exists():
        raise NoData(f"Save a file at data/raw/owner/{name} with the columns {', '.join(columns)} (dates as YYYY-MM-DD). The app does not fetch it.")
    try:
        d = pd.read_csv(path, comment="#", skipinitialspace=True)
        d.columns = [c.strip().lower() for c in d.columns]
        d = d[list(columns)].dropna()
        d["date"] = pd.to_datetime(d.date, format="%Y-%m-%d", errors="coerce")
    except (KeyError, ValueError, UnicodeDecodeError):
        raise NoData(f"data/raw/owner/{name} could not be read; it needs the columns {', '.join(columns)}.") from None
    d = d.dropna(subset=["date"]).sort_values("date")
    if not len(d):
        raise NoData(f"data/raw/owner/{name} has no dated rows.")
    return d


@card("ban", "F&O ban list", "Risk", "Stocks on the futures and options ban list, from a file you save.", "data/raw/owner/fno_ban.csv (your file)")
def ban(store: Store) -> dict:
    d = own(store, "fno_ban.csv", ("date", "symbol"))
    d = d[d.date <= pd.Timestamp(store.now.date())]
    if not len(d):
        raise NoData("The file has no date up to today.")
    last = d.date.max()
    age = (pd.Timestamp(store.now.date()) - last).days
    rows = [[stock_link(str(s).strip().upper())] for s in d[d.date == last].symbol]
    return {"asof": str(last.date()), "tables": [table(["Stock"], rows)],
            "notes": [f"The list in your file is dated {age} days ago." if age > 1 else "Check it against the exchange before relying on it."]}


@card("expiry", "Expiry day", "Market", "Whether today is an expiry date in your file, and the next ones.", "data/raw/owner/expiries.csv (your file)")
def expiry(store: Store) -> dict:
    d = own(store, "expiries.csv", ("date", "what"))
    today = pd.Timestamp(store.now.date())
    ahead = d[d.date >= today].head(8)
    if not len(ahead):
        raise NoData("Every date in the file is past.")
    now = ahead[ahead.date == today]
    return {"asof": str(today.date()), "tiles": [["Today", "expiry" if len(now) else "no expiry", ", ".join(now.what.astype(str)) or "in your file"]],
            "tables": [table(["Date", "Days away", "What expires"], [[str(r.date.date()), str((r.date - today).days), str(r.what)] for r in ahead.itertuples()])],
            "notes": ["Dates are exactly as in your file; the app does not work them out.", "Expiry days have not been measured here, so no usual range is claimed for them."]}


@card("myevents", "Your event dates", "Market", "Policy, data-release and other dates you keep, with days to go.", "data/raw/owner/events.csv (your file)")
def events(store: Store) -> dict:
    d = own(store, "events.csv", ("date", "event"))
    today = pd.Timestamp(store.now.date())
    ahead = d[d.date >= today].head(20)
    if not len(ahead):
        raise NoData("Every date in the file is past.")
    return {"asof": str(today.date()), "tables": [table(["Date", "Days away", "Event"], [[str(r.date.date()), str((r.date - today).days), str(r.event)] for r in ahead.itertuples()])],
            "notes": ["These are your dates. US decision dates are on the macro event clock."]}


def column(d: pd.DataFrame, *names: str) -> str:
    for n in names:          # most specific name first: "client" before "name", or "Security Name" wins
        for c in d.columns:
            if n in c:
                return c
    raise NoData(f"The file needs a column like “{names[0]}”.")


@card("deals", "Bulk and block deals", "Where the action is", "Large deals from the exchange's CSV you download, and what the stored price did next.",
      "Your downloaded deals file; stored daily prices", (param("book", "Bulk or block deals CSV (Date, Symbol, Client Name, Buy/Sell, Quantity, Price)", "", "file"),))
def deals(store: Store, book: str = "") -> dict:          # "book": sent by POST like a trade book, never put in an address
    if not str(book).strip():
        raise NoData("Choose the bulk or block deals CSV you downloaded from the exchange. It is read and not saved.")
    if len(book) > MAX_BYTES:
        raise NoData("The file is too large.")
    try:
        d = pd.read_csv(io.StringIO(book), skipinitialspace=True, thousands=",")
    except ValueError:
        raise NoData("The file could not be read as CSV.") from None
    d.columns = [c.strip().lower() for c in d.columns]
    when, sym, who = column(d, "date"), column(d, "symbol"), column(d, "client", "name")
    side, qty, price = column(d, "buy/sell", "buy /", "deal type", "buy"), column(d, "quantity", "qty"), column(d, "price")
    d["day"] = pd.to_datetime(d[when], dayfirst=True, format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")
    d["value"] = pd.to_numeric(d[qty], errors="coerce") * pd.to_numeric(d[price], errors="coerce")
    d = d.dropna(subset=["day", "value"])
    last = d.day.max()          # of the whole file, not only the largest shown
    d = d.sort_values("value", ascending=False).head(60)
    if not len(d):
        raise NoData("No row has a date, quantity and price.")
    rows = []
    for _, r in d.iterrows():
        s = str(r[sym]).strip().upper()
        after = "price not stored"
        try:
            p = store.daily(s)
            i = p.index.get_loc(r.day)
            after = "no later session stored" if i + 5 >= len(p) else signed(float(p.close.iloc[i + 5] / p.close.iloc[i] - 1))
        except (NoData, KeyError):
            pass
        rows.append([r.day, stock_link(s), str(r[who])[:60], str(r[side])[:6], money(float(r.value)), after])
    return {"asof": last, "tables": [table(["Day", "Stock", "Name in the file", "Side", "Value", "Price 5 sessions after that close"], rows, "Largest 60 by value")],
            "notes": ["One deal's later price is mostly the market and chance; this is context, not evidence that a name is worth following.",
                      "Splits or bonuses inside the five sessions are not adjusted."]}
