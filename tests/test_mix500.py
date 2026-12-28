"""F-604: the Portfolio page's whole-mix figures for holdings outside the Nifty 50, and the study behind them."""
import json

import numpy as np
import pandas as pd
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nifty_analyser.features.quant import mix500
from nifty_analyser.ops import quant_api
from nifty_analyser.ops.web import WEB_DIR
