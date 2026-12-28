"""F-323: a write cut off part way keeps the old file; the small caches go through the atomic helper."""
from pathlib import Path

import pytest

from nifty_analyser.data import timestamps

ROOT = Path(__file__).resolve().parents[1]


