"""5-day risk of a mix of Nifty 500 names from price returns alone (F-604). Method and pass rule: docs/QUANT_RULE.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.eval.mix_risk import correlation

HORIZON, LOSS_K, WINDOW, NEEDED = 5, 1.561, 250, 200

