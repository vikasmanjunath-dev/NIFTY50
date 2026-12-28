import json
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
