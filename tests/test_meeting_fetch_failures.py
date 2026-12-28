"""B-315, B-316: a board-meeting request that fails must not erase stored dates, or be recorded as a company with none."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_board_meetings as fifty
