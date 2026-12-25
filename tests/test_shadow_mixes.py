"""100 seeded 10-name mixes recorded beside the reference mixes and graded the same way (T-347)."""
from nifty_analyser.ops import mix_ledger as m
from nifty_analyser.ops.audit import AuditLog
from tests.test_mix_ledger import NAMES, VALUES, VOLS, bars


def test_same_seed_gives_the_same_mixes():
    mixes = m.shadow_mixes(NAMES)
    assert mixes == m.shadow_mixes(NAMES[::-1]) != m.shadow_mixes(NAMES, seed=2)
    assert len(mixes) == 100 and all(len(set(x)) == 10 for x in mixes)


def test_recorded_once_beside_the_reference_mixes_and_graded_apart(tmp_path):
    log = AuditLog(tmp_path / "mix_ledger.jsonl")
    assert m.record(log, VALUES, VOLS)
    assert m.record(log, VALUES, VOLS, m.SHADOW_KIND) and not m.record(log, VALUES, VOLS, m.SHADOW_KIND)
    assert log.verify()[0] and [len(e["payload"]["mixes"]) for e in log.read()] == [m.MIXES, m.SHADOWS]
    for kind in (m.KIND, m.SHADOW_KIND):
        graded = m.graded(log, bars(80.0), kind)
        assert len(graded) == 1 and graded.breach.iloc[0] == 1.0
