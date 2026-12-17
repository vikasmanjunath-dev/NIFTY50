"""Source hygiene: no module imports a name it never uses (found by hand in five files before this guard existed)."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("nifty_analyser", "scripts", "tests")
# imports kept on purpose: `from __future__ import annotations` is a compiler switch, not a name to use
IGNORED = {"annotations"}


def unused_imports(path: Path) -> list[str]:
    source = path.read_text()
    tree = ast.parse(source)
    imported = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                imported[(a.asname or a.name).split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                imported[a.asname or a.name] = node.lineno
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    lines = source.splitlines()
    return [f"{path.relative_to(ROOT)}:{line} {name}" for name, line in imported.items()
            if name not in used and name not in IGNORED and "noqa" not in lines[line - 1] and name not in source.replace(lines[line - 1], "")]


def test_no_module_imports_a_name_it_never_uses():
    found = [hit for folder in FOLDERS for f in sorted((ROOT / folder).rglob("*.py")) if f.name != "__init__.py" for hit in unused_imports(f)]
    assert not found, "unused imports:\n" + "\n".join(found)
