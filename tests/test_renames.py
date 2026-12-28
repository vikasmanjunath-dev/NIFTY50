"""F-202: an old symbol leads to the current one; a missing list changes nothing."""
import json
import shutil
import subprocess

import pytest

from appsource import app_source
from nifty_analyser.ops.renames import renames

CSV = """NAME OF THE COMPANY,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE
 ETERNAL LIMITED,ZOMATO,ETERNAL,09-APR-2025
