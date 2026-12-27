"""E3 daily loss limit, checked against your own trade book. It reports; it cannot stop an order."""
from __future__ import annotations

from nifty_analyser.desk.core import Store, card, money, number, param, table
from nifty_analyser.desk.trades import BOOK, read


@card("brake", "Daily loss limit", "Your trades", "Days your own limit was crossed, and what the trades after that did.",
      "Your trade book; charges from features/intraday_costs.py", (BOOK, param("limit", "Loss limit per day, ₹", "2000", "number")))
def brake(store: Store, book: str = "", limit="2000") -> dict:
    cap = number(limit, "Loss limit", 1, 1e9)
    _, trips = read(book)
    rows, after_net, after_n, total_days = [], 0.0, 0, 0
    for day, g in trips.sort_values(["day", "exit_time"]).groupby("day"):
        total_days += 1
        running = g.net.cumsum()
        hit = (running <= -cap).to_numpy()
        if not hit.any():
            continue
        i = int(hit.argmax())
        later = g.iloc[i + 1:]
        after_net, after_n = after_net + float(later.net.sum()), after_n + len(later)
        rows.append([day, str(i + 1), money(float(running.iloc[i])), str(len(later)), money(float(later.net.sum())), money(float(running.iloc[-1]))])
    notes = ["A trade counts when it is closed. Open losses are not in a trade book.",
             "This app places no orders, so it cannot stop one. Your broker may offer a loss limit that does.",
             "What happened after a limit on past days is not what would happen next time."]
    if trips.exit_time.isna().any():
        notes.insert(0, "Some fills have no time, so the order of trades within a day follows the file.")
    return {"tiles": [["Days over the limit", str(len(rows)), f"of {total_days} days in the file"],
                      ["Trades taken after it", str(after_n), "over those days"], ["What they made after charges", money(after_net), "negative is a further loss"]],
            "tables": [table(["Day", "Crossed at trade", "Total then", "Trades after", "Those made", "Day ended"], rows[-100:])], "notes": notes}
