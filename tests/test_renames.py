"""F-202: an old symbol leads to the current one; a missing list changes nothing."""
import json
import shutil
import subprocess

import pytest

from appsource import app_source
from nifty_analyser.ops.renames import renames

CSV = """NAME OF THE COMPANY,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE
 ETERNAL LIMITED,ZOMATO,ETERNAL,09-APR-2025
A,AAA,BBB,01-JAN-2020
A,BBB,CCC,01-JAN-2022
B,XXX,YYY,01-JAN-2020
B,YYY,XXX,01-JAN-2021
C,SAME,SAME,01-JAN-2021
"""


def test_chains_are_followed_and_a_missing_file_is_empty(tmp_path):
    assert renames(tmp_path) == {}
    (tmp_path / "symbol_changes.csv").write_text(CSV)
    got = renames(tmp_path)
