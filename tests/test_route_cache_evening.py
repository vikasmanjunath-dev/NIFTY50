"""B-320: an answer cached before 19:00 carried the old stale warning for the rest of the evening."""
from nifty_analyser.ops import route_cache


class Page:
    def __init__(self, folder):
        self.processed, self.raw, self.calls = folder, folder, 0

    @route_cache.cached
    def get(self):
        self.calls += 1
        return self.calls


def test_the_answer_is_recomputed_once_19_00_passes(tmp_path, monkeypatch):
