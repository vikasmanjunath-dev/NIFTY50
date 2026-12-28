"""Faults seen at 375px in Chrome (swarm 8): a Nifty 500 star asked for a page it has not got, and cut-off or squeezed text."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source
from nifty_analyser.ops import thresholds


