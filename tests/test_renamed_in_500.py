"""B-322, B-323: filings, meetings and the results notice follow a Nifty 50 company that trades under a new symbol (id NSE:TATAMOTORS is TMPV)."""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from nifty_analyser.ops import result_notice
from nifty_analyser.ops.market500 import Market500

