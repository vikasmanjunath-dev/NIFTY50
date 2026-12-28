"""F-318: junk in any POST gets a 4xx or a normal answer, never a 500. Every POST route of the app is listed by the app itself."""
import json

import pytest
from fastapi.testclient import TestClient

from nifty_analyser.desk.core import CARDS, Store
from nifty_analyser.ops.desk_api import attach_desk
from nifty_analyser.ops.quant_api import attach_quant
from tests.test_web import site  # noqa: F401  (fixture)

LONG = "x" * 100_000
