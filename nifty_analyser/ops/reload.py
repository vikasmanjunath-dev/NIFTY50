"""A JSON object file that long-running servers re-read when the daily job replaces it."""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path


class ReloadingJson(Mapping):
    def __init__(self, path):
        self.path, self._stamp, self._data = Path(path), None, {}
        self._current()

    def _current(self) -> dict:
        try:
            stamp = self.path.stat().st_mtime_ns
            if stamp != self._stamp:
                self._data, self._stamp = json.loads(self.path.read_text()), stamp
        except (OSError, ValueError):
            pass   # keep the last good copy; age checks still withhold it once it is old
        return self._data

    def __getitem__(self, key):
        return self._current()[key]

    def __iter__(self):
        return iter(self._current())

    def __len__(self):
        return len(self._current())
