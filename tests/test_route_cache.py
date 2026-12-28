from datetime import date

from nifty_analyser.ops import route_cache


class Page:
    def __init__(self, root):
        self.processed, self.raw, self.calls = root / "processed", root / "raw", 0
        self.processed.mkdir()
        self.raw.mkdir()

    @route_cache.cached
    def get(self, top: int = 1):
        self.calls += 1
        return (self.calls, top)


def test_cache_follows_files_day_and_args(tmp_path, monkeypatch):
    p = Page(tmp_path)
    assert p.get() == p.get() == (1, 1)
    assert p.get(top=2) == (2, 2)
    (p.raw / "a").write_text("x")
    assert p.get() == (3, 1)
    (p.raw / "a").write_text("xy")
    assert p.get() == (4, 1)

    class Tomorrow(date):
        @classmethod
        def today(cls):
            return date(2099, 1, 1)
    monkeypatch.setattr(route_cache, "date", Tomorrow)
    assert p.get() == (5, 1)
