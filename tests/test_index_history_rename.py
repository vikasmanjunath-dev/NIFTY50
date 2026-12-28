"""B-313: the Nifty 50 join and leave list of a renamed company (LTIM, now LTM) was empty on its page."""
from nifty_analyser.data import index_membership
from nifty_analyser.data.instrument_master import get_instrument


def test_events_under_an_earlier_ticker_are_listed():
    inst = get_instrument("NSE:LTIM")
    assert inst.symbol != "LTIM"
    found = index_membership.history(inst.symbol, "2026-12-01", inst.aliases)
    assert found and {x["action"] for x in found} <= {"added", "removed"}
    assert found == index_membership.history("LTIM", "2026-12-01")
