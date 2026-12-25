"""Each side of a what-if equals a fresh calculation of those holdings; selling out removes a name (T-272)."""
import numpy as np

from nifty_analyser.features.quant.mix_view import mix_risk
from nifty_analyser.features.quant.whatif import apply, compare
from tests.test_quant_mix import VALUES, VOLS


def test_apply():
    assert apply({"A": 100.0, "B": 50.0}, {"A": -100.0, "C": 30.0, "B": 10.0}) == {"B": 60.0, "C": 30.0}


def test_both_sides_match_a_full_recalculation():
    held = {"A": 100.0, "B": 100.0}
    out = compare(held, {"B": -100.0, "C": 100.0}, VALUES, VOLS)
    for side, mix in (("before", held), ("after", {"A": 100.0, "C": 100.0})):
        full = mix_risk(mix, VALUES, VOLS)
        assert all(np.isclose(out[side][k], full[k]) for k in ("amount", "typical_move", "effective_bets"))
    assert compare(held, {"A": -100.0, "B": -100.0}, VALUES, VOLS)["after"] is None
