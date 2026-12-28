"""F-206: the watchlist table's moves and its ordering (missing values last either way)."""
import json
import shutil
import subprocess

import pytest

from appsource import app_source


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_moves_and_ordering():
