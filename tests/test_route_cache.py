from datetime import date

from nifty_analyser.ops import route_cache


class Page:
    def __init__(self, root):
        self.processed, self.raw, self.calls = root / "processed", root / "raw", 0
        self.processed.mkdir()
        self.raw.mkdir()
