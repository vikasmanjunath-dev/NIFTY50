import time

import numpy as np
import pandas as pd
import pytest

from nifty_analyser.ops import intraday_scanner as sc


def _states(n=500):
    rng = np.random.default_rng(0)
    return pd.DataFrame({"symbol": [f"S{i}" for i in range(n)], "segment": rng.choice(["large", "mid", "small"], n), "volume_z": rng.normal(size=n),
                         "ret": rng.normal(size=n) / 100}).assign(volume_z=lambda d: d.volume_z.mask(d.index % 50 == 0))


def test_filters_sort_and_page():
    s = _states()
    r = sc.scan(s, [["volume_z", ">=", 2], ["segment", "in", ["large", "mid"]]], sort="volume_z", page=0, size=5)
    assert all(x["volume_z"] >= 2 and x["segment"] != "small" for x in r["rows"]) and r["total"] >= len(r["rows"])
    assert [x["volume_z"] for x in r["rows"]] == sorted((x["volume_z"] for x in r["rows"]), reverse=True)
    assert sc.scan(s, [], size=100)["pages"] == 5 and sc.scan(s, [["volume_z", ">", -99]])["total"] == 490   # 10 missing values never match


@pytest.mark.parametrize("bad", [dict(conditions=[["nope", ">", 1]]), dict(conditions=[["ret", "~", 1]]), dict(conditions=[], page=-1), dict(conditions=[], sort="zzz"),
                                 dict(conditions=[], size=0), dict(conditions=[["ret", ">", "abc"]]), dict(conditions=[["symbol", "<=", 2.0]])])
def test_bad_input_raises_a_value_error(bad):
    with pytest.raises(ValueError):
        sc.scan(_states(), **bad)


def test_csv_quotes_and_defuses_formulas():
    assert sc.to_csv([{"symbol": "=A,B", "n": 1}]).splitlines() == ['symbol,n', '"\'=A,B",1']


def test_saved_scans_stay_inside_their_folder(tmp_path):
    sc.save(tmp_path, "quiet-1", [["volume_z", "<", 1]], "ret")
    assert sc.load(tmp_path, "quiet-1") == {"conditions": [["volume_z", "<", 1]], "sort": "ret"}
    for bad in ("../x", "a/b", "", "x" * 41):
        with pytest.raises(ValueError):
            sc.save(tmp_path, bad, [])
    with pytest.raises(ValueError):
        sc.load(tmp_path, "missing")


def test_a_scan_of_500_rows_runs_well_under_a_second():
    s, t = _states(), time.perf_counter()
    for _ in range(20):
        sc.scan(s, [["volume_z", ">", 1], ["segment", "==", "mid"]], sort="ret")
    assert (time.perf_counter() - t) / 20 < 1.0
