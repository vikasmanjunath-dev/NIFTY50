"""The 500-stock forecast is not dropped by a slow or sleeping earlier step, sleep is reported, and the app's button reports and stops a run honestly (S8B-1..3)."""
import sys
import time

import pytest

from nifty_analyser.ops.refresh import Refresher
from nifty_analyser.ops.runlog import append_run, recent_runs
from tests.refresh_script import load
from tests.test_deadline import _run_with_clock

