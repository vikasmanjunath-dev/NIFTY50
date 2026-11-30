"""Re-reading what the daily job replaces under a long-running server."""
from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from pathlib import Path


class Changed:
    """Run a loader when any of the files has been replaced; a failed load is retried and leaves the old state."""

    def __init__(self, paths):
        self.paths = [Path(p) for p in paths]
        self._stamp = self._read()

    def _read(self):
        return tuple(p.stat().st_mtime_ns if p.exists() else None for p in self.paths)

    def apply(self, load) -> bool:
        stamp = self._read()
        if stamp == self._stamp:
            return False
        try:
            load()
        except Exception:  # noqa: BLE001  (half-written or damaged: keep serving what is loaded)
            logging.getLogger(__name__).warning("reload failed; keeping the loaded copy", exc_info=True)
            return False
        self._stamp = stamp
        return True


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
