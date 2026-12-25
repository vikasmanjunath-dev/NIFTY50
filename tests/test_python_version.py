"""A wrong Python stops with a message instead of failing somewhere inside a library (T-254)."""
from nifty_analyser.ops.pyversion import problem


def test_only_the_pinned_minor_version_passes():
    assert problem((3, 12, 9)) is None
    assert "needs Python 3.12" in problem((3, 13, 0)) and "needs Python" in problem((3, 11, 5))
