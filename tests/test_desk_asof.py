import pandas as pd

from desk_site import filing, site
from nifty_analyser import desk

BOOK = """symbol,trade_date,order_execution_time,trade_type,quantity,price
INFY,2026-12-10,2026-12-10T10:00:00,buy,100,100
INFY,2026-12-10,2026-12-10T10:30:00,sell,100,50
INFY,2026-12-11,2026-12-11T10:00:00,buy,1,100
INFY,2026-12-11,2026-12-11T10:30:00,sell,1,101
