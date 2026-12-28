"""F-401: the stale warning counts missed sessions, not calendar days."""
from datetime import date, datetime

from nifty_analyser.features.calendar import is_stale, sessions_behind

