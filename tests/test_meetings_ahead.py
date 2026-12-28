"""B-306: NSE filters board meetings on the meeting date, so asking only up to today drops every announced, upcoming one."""
import pandas as pd
import pytest

from scripts import backfill_board_meetings as fifty
from scripts import backfill_meetings500 as wide
