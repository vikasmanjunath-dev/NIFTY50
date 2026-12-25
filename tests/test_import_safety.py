"""B-125: importing a script must not run it. Checked from the syntax tree; no script is ever executed."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Calls allowed in a module-level assignment: they build values and do no work.
SAFE = {"Path", "resolve", "next", "exists", "is_file", "set", "dict", "list", "tuple", "frozenset", "compile", "timedelta", "ZoneInfo", "timezone",
        "getLogger", "date", "datetime", "str", "int", "float", "range", "len", "join", "get", "replace", "split", "namedtuple", "items", "sorted", "zip",
        "Timestamp", "Timedelta", "time", "array", "FastAPI", "Lock", "CostAssumption", "spec_from_file_location", "module_from_spec"}


def _safe(node) -> bool:
    if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return True
    if isinstance(node, ast.Expr):
        return isinstance(node.value, ast.Constant) or ast.unparse(node).startswith(("sys.path.", "warnings.", "spec.loader.exec_module("))
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        return all(ast.unparse(c.func).split(".")[-1] in SAFE for c in ast.walk(node) if isinstance(c, ast.Call))
    return isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'"


def test_importing_a_script_does_no_work():
    bad = []
    for path in sorted((ROOT / "scripts").rglob("*.py")):
        first = next((n for n in ast.parse(path.read_text()).body if not _safe(n)), None)
        if first:
            bad.append(f"{path.relative_to(ROOT)}:{first.lineno}")
    assert not bad, bad
