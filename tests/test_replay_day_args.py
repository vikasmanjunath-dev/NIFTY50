"""B-302: a date with no stored bars is refused with a sentence, and the stored replay report is left alone."""
import pandas as pd
import pytest

from scripts import replay_day
