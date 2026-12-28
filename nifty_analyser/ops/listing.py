"""A stock with less than a year of sessions makes every "usual" figure thin; say so, with its listing date (F-218)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

ENOUGH = 250

