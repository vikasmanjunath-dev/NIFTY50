import importlib.util
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("first_run", next((ROOT / "scripts").rglob("first_run.py")))
fr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fr)


def test_every_step_names_a_real_script():
    for script, _, _ in fr.STEPS:
        assert fr.script_path(script).exists()


def test_resumes_stops_on_a_required_failure_and_goes_past_an_optional_one(tmp_path):
    state, calls, broken = tmp_path / "s.json", [], {"backfill_delivery.py", "backfill_announcements.py"}

    def run(cmd, cwd):
        calls.append(Path(cmd[1]).name)
        return SimpleNamespace(returncode=int(calls[-1] in broken))

    assert fr.setup(state, run=run) == ["backfill_announcements.py"] and calls[-1] == "backfill_announcements.py"
    broken.discard("backfill_announcements.py")
    calls.clear()
    assert fr.setup(state, run=run) == ["backfill_delivery.py"]
    assert calls[0] == "backfill_announcements.py" and calls[-1] == "daily_refresh.py"


def test_missing_and_wrong_libraries_are_named(tmp_path):
    (tmp_path / "requirements.txt").write_text("a==1\nb==2\n")

    def installed(name):
        if name == "b":
            raise metadata.PackageNotFoundError(name)
        return "0"

    found = fr.problems(tmp_path, installed)
    assert any("a 1 needed, 0" in f for f in found) and any("b 2 needed, not installed" in f for f in found)

    def no_openmp():
        raise OSError("libomp")

    assert "libomp" in fr.openmp_problem(no_openmp) and fr.openmp_problem(lambda: None) is None
