import json
from pathlib import Path

import pytest

from nifty_analyser.ops import thresholds as th
from nifty_analyser.ops.wording import banned


def stocks(value):
    return {"X": {"facts": {"vol_20d": {"value": value, "as_of": "2027-01-04"}}}}


def test_fires_once_per_crossing_and_rearms(tmp_path):
    (tmp_path / "thresholds.json").write_text(json.dumps([{"id": "X", "measure": "vol_20d", "above": 0.3}]))
    sent = []
    for value in (0.2, 0.4, 0.5, None, 0.45, 0.2, 0.31):
        (tmp_path / "quant.json").write_text(json.dumps({"stocks": stocks(value)}))
        th.run(tmp_path, sent.append)
    assert len(sent) == 2 and "0.4," in sent[0] and "0.31," in sent[1]
    assert all(banned(t) == [] for t in sent + list(th.MEASURES.values()))


@pytest.mark.parametrize("rule", [{"id": "X", "measure": "close", "above": 1}, {"id": "X", "measure": "return_1m", "below": 0},
                                  {"id": "X", "measure": "vol_20d"}, {"id": "X", "measure": "vol_20d", "above": "1"}])
def test_price_alerts_and_bad_rules_are_refused(rule):
    with pytest.raises(ValueError):
        th.evaluate([rule], {}, {})


def test_the_daily_refresh_checks_the_limits_after_the_values_are_rebuilt():
    source = (Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py").read_text()
    assert source.index('("build_quant.py", ["--500"], 120)') < source.index('"check_thresholds.py"')
