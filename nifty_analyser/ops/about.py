"""What the System page says about this computer: disk use, which data files are there, and which version is running
(F-213 to F-215). Names, sizes and ages only; no file is opened for its contents."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from nifty_analyser.ops import disk
