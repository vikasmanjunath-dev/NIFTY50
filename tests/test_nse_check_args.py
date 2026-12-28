"""B-303: a date with no stored closes must not overwrite the last price check."""
import pandas as pd
import pytest

from scripts import check_nse_daily as chk
