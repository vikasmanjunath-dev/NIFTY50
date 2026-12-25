"""The run tells a person when it failed or left a session unrecorded (T-216)."""
from nifty_analyser.ops.notify import message, notify


def test_messages():
    assert message([], False) is None
    assert "failed step" in message(["a.py"], False)
    assert "No forecast" in message(["a.py"], True)


def test_quotes_cannot_break_out_of_the_script():
    calls = []
    notify('x" & do shell script "y', which=lambda n: "/usr/bin/osascript", run=calls.append)
    assert calls[0][2].count('"') == 4
    notify("x", which=lambda n: None, run=calls.append)
    assert len(calls) == 1
