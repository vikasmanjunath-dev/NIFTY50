"""TATAMOTORS trades as TMPV: the old id keeps its history and ledger records, and shows the current ticker (T-252, B-79)."""
import pandas as pd

from nifty_analyser.data.index_membership import instrument_ids_as_of
from nifty_analyser.data.instrument_master import get_instrument


def test_the_old_id_shows_the_current_symbol_and_ticker():
    stock = get_instrument("NSE:TATAMOTORS")
    assert stock.symbol == "TMPV" and stock.yahoo_ticker == "TMPV.NS" and "TATAMOTORS" in stock.aliases


def test_every_current_member_has_an_instrument():
    today = instrument_ids_as_of(pd.Timestamp("2026-12-24"))
    assert len(today) == 50 and all(get_instrument(i).symbol for i in today)


def test_renamed_names_are_still_found_under_their_earlier_symbols():
    from nifty_analyser.data.instrument_master import NIFTY50
    for iid, old in {"NSE:ETERNAL": "ZOMATO", "NSE:SHRIRAMFIN": "SRTRANSFIN", "NSE:TATACONSUM": "TATAGLOBAL", "NSE:LTIM": "LTI"}.items():
        assert old in NIFTY50[iid].aliases
    every = [s for i in NIFTY50.values() for s in (i.symbol, *i.aliases)]
    assert len(every) == len(set(every))        # one symbol never names two companies
