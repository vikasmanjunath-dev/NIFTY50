"""B-318, B-319: a download that fails or is not a CSV is reported, not lost in a traceback or passed as success."""
import sys
from pathlib import Path

import pandas as pd
