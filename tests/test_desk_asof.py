import pandas as pd

from desk_site import filing, site
from nifty_analyser import desk

BOOK = """symbol,trade_date,order_execution_time,trade_type,quantity,price
INFY,2026-12-10,2026-12-10T10:00:00,buy,100,100
INFY,2026-12-10,2026-12-10T10:30:00,sell,100,50
INFY,2026-12-11,2026-12-11T10:00:00,buy,1,100
INFY,2026-12-11,2026-12-11T10:30:00,sell,1,101
"""


def test_cards_carry_the_date_of_the_data_they_read(tmp_path):
    store = site(tmp_path, [filing(1, "HOT", "2026-12-15 10:00", "Orders", "HOT wins order worth Rs 100 crore"),
                            filing(2, "HOT", "2026-12-16 10:00", "Orders", "HOT wins order worth Rs 200 crore")])
    days = pd.bdate_range(end="2026-12-17", periods=100).tz_localize("Asia/Kolkata")
    for name, step in (("NSE_HOT", 1.0), ("NSE_CALM", 2.0), ("NSE_NIFTY50_INDEX", 3.0)):
        close = [100 + step * (i % 7) for i in range(len(days))]
        pd.DataFrame({"event_time": days, "close": close}).to_parquet(tmp_path / "raw" / f"{name}.parquet")
    deals = "Date,Symbol,Client Name,Buy/Sell,Quantity,Price\n14-12-2026,HOT,A,BUY,1000,100\n17-12-2026,HOT,B,SELL,1,1\n"
    holdings = "HOT:100000, CALM:100000"
    for key, args, day in (("brake", {"book": BOOK}, "2026-12-11"), ("orders", {}, "2026-12-16"), ("changed", {"symbol": "HOT"}, "2026-12-16"),
                           ("deals", {"book": deals}, "2026-12-17"), ("exposure", {"holdings": holdings}, "2026-12-17"),
                           ("correlation", {"holdings": holdings}, "2026-12-17")):
        out = desk.run(store, key, args)
        assert out.get("asof") == day, (key, out)
