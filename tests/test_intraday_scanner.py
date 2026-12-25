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


def test_a_missing_value_matches_no_operator():
    s = pd.DataFrame({"symbol": ["A", "B", "C"], "a": [1.0, None, 5.0]})
    for op, val, n in (("!=", 5, 1), ("==", 5, 1), ("<", 9, 2), ("in", [1.0, float("nan")], 1)):
        assert sc.scan(s, [["a", op, val]])["total"] == n, op


@pytest.mark.parametrize("cond", [[5], [["a", ">"]], [[["a"], ">", 1]], [["ret", "in", 5]], [["segment", "in", "large"]], [["ret", ">", None]], [["ret", ">", [1]]],
                                  [["ret", ["x"], 1]], "ret>1"])
def test_malformed_conditions_are_value_errors_not_crashes(cond):
    with pytest.raises(ValueError):
        sc.scan(_states(), cond)


def test_non_integer_paging_is_refused():
    for kw in (dict(page=0.5), dict(size="5")):
        with pytest.raises(ValueError):
            sc.scan(_states(), [], **kw)


def test_a_damaged_saved_scan_says_so_and_saving_leaves_no_temp_file(tmp_path):
    for name, text in (("broken", "{"), ("nocond", '{"sort": "a"}'), ("list", "[1]")):
        (tmp_path / f"{name}.json").write_text(text)
        with pytest.raises(ValueError):
            sc.load(tmp_path, name)
    sc.save(tmp_path, "ok", [["ret", ">", 0]])
    assert sorted(p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")) == []
    with pytest.raises(ValueError):
        sc.save(tmp_path, "bad", [["ret", ">"]])
