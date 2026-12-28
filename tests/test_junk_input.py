"""F-318: junk in any POST gets a 4xx or a normal answer, never a 500. Every POST route of the app is listed by the app itself."""
import json

import pytest
from fastapi.testclient import TestClient

