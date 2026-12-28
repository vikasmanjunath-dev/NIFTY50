"""B-307: the mix report script still asked for the portfolio by address after holdings moved to the request body."""
import re
from pathlib import Path


def test_script_sends_holdings_the_way_the_route_takes_them():
    source = (Path(__file__).resolve().parents[1] / "scripts/oneoff/mix_mock.py").read_text()
    call = re.search(r'client\.(\w+)\("/api/portfolio"', source)[1]
    assert call == "post" and "X-Requested-With" in source
