import pandas as pd

from nifty_analyser import desk  # noqa: F401  (registers the cards)
from nifty_analyser.desk.ordersize import CHARGE
from nifty_analyser.desk.ownfiles import column


def test_orders_from_an_authority_or_with_gst_are_still_orders():
    for text in ("Wins order worth Rs 500 crore from National Highways Authority of India", "Wins Rs 40 crore order inclusive of GST"):
        assert not CHARGE.search(text), text
    for text in ("Received GST demand order of Rs 4 crore", "Penalty of Rs 1 crore imposed", "Order passed by the Income Tax department", "Court order of Rs 2 crore"):
        assert CHARGE.search(text), text


def test_the_client_column_wins_over_the_security_name():
    assert column(pd.DataFrame(columns=["date", "symbol", "security name", "client name"]), "client", "name") == "client name"
