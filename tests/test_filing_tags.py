"""Only vaguely labelled filings get a guess, a doubtful one says so, and no model means no tags (T-286)."""

import numpy as np

from nifty_analyser.ops.filing_tags import load, tag
from appsource import app_source


class Fake:
    classes_, threshold = ["credit_rating", "personnel"], 0.8

    def predict_proba(self, texts):
        return np.array([[0.95, 0.05] if "rating" in t else [0.5, 0.5] for t in texts])


LONG = "about a change announced today for the information of members"
ITEMS = [{"category": "Updates", "text": f"credit rating {LONG}"}, {"category": "Updates", "text": LONG},
         {"category": "Press Release", "text": f"rating {LONG}"}, {"category": "General Updates", "text": "short"}]


def test_only_vague_ones_and_doubt_is_said():
    out = tag(ITEMS, Fake())
    assert [x.get("guess") for x in out] == ["credit rating", "not clear", None, None]
    assert "guess" not in ITEMS[0] and tag(ITEMS, None) == ITEMS


def test_a_missing_model_is_not_an_error(tmp_path):
    assert load(tmp_path) is None
    assert "x.guess" in app_source()
