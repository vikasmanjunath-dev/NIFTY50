"""Rupee estimate of announced dividends on holdings (F-407). Only "Rs N Per Share" is read; anything else is named, never guessed."""
from __future__ import annotations

import re

AMOUNT = re.compile(r"\bR[se]\.?\s*(\d+(?:\.\d+)?)\s*/?-?\s*Per Share", re.IGNORECASE)
