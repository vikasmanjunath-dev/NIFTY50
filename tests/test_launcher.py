"""The double-click launcher serves the quant panels, with the Ask page added only when Ollama runs."""
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1] / "Nifty Analyser.command").read_text()


def test_quant_is_on_and_ask_flags_are_added_not_replaced():
    assert "flags=(--quant)" in SCRIPT and "flags+=(--evidence --explain)" in SCRIPT and "serve.py $flags" in SCRIPT
