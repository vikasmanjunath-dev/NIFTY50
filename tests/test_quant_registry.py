"""Every measure has a class, a minimum history and both sentences, and says nothing that reads as advice (T-221)."""
from nifty_analyser.features.quant.registry import BY_KEY, CLASSES, MEASURES


def test_every_entry_is_complete_and_unique():
    assert len(BY_KEY) == len(MEASURES)
    for m in MEASURES:
        assert m.kind in CLASSES and m.min_n > 0 and m.label and m.says.endswith(".") and m.does_not_say.endswith("."), m.key


def test_no_advice_words():
    for m in MEASURES:
        words = set(f"{m.label} {m.says} {m.does_not_say}".lower().replace(".", " ").replace(",", " ").split())
        assert not words & {"buy", "sell", "target", "recommend", "should"}, m.key
