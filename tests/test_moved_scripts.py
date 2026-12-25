"""The study and one-off scripts still find their imports from their folders. Only the import and path lines are run: many of these files
have no main guard, so importing one would run the whole study and overwrite its report."""
import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = """
import ast, importlib, sys, traceback
bad = []
for path in sys.argv[1:]:
    before, loaded = list(sys.path), set(sys.modules)
    tree = ast.parse(open(path).read())
    keep = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) or ast.unparse(n).startswith(("sys.path", "ROOT = ", "root = "))]
    sys.path.insert(0, path.rsplit("/", 1)[0])
    try:
        exec(compile(ast.Module(body=keep, type_ignores=[]), path, "exec"), {"__file__": path, "__name__": "start_check"})
    except ModuleNotFoundError as exc:
        if exc.name.split(".")[0] not in ("torch", "chronos", "sentence_transformers", "transformers", "reportlab", "PIL", "catboost"):
            bad.append(f"{path}: {exc}")
    except Exception as exc:
        bad.append(f"{path}: {type(exc).__name__}: {exc}")
    sys.path[:] = before
print("\\n".join(bad))
"""


def test_every_moved_script_resolves_its_imports():
    scripts = [str(p) for d in ("study", "oneoff") for p in sorted((ROOT / "scripts" / d).glob("*.py"))]
    done = subprocess.run([sys.executable, "-c", RUN, *scripts], cwd=ROOT / "tests", capture_output=True, text=True, timeout=600)
    assert done.returncode == 0 and not done.stdout.strip(), done.stdout + done.stderr[-2000:]
