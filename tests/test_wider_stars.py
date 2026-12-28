"""Stars outside the Nifty 50 on My summary, shared links and calendar text (F-901..F-903)."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")

