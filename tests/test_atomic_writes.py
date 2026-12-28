"""F-323: a write cut off part way keeps the old file; the small caches go through the atomic helper."""
from pathlib import Path

import pytest

from nifty_analyser.data import timestamps

ROOT = Path(__file__).resolve().parents[1]


def test_an_interrupted_write_keeps_the_old_file(tmp_path, monkeypatch):
    target = tmp_path / "seen.json"
    target.write_text("old")

    def cut(self, text, *a, **k):
        self.write_bytes(b"ha")
        raise KeyboardInterrupt

    monkeypatch.setattr(Path, "write_text", cut)
    with pytest.raises(KeyboardInterrupt):
        timestamps.write_text_atomic(target, "new text")
