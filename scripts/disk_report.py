"""Print free disk space and the 15 largest paths under data/. Reads sizes only; deletes nothing (T-241)."""
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sizes(base: Path, depth: int = 2) -> dict[str, int]:
    """Bytes per path, down to `depth` levels below `base`; a directory counts everything inside it. Links are not followed."""
    out: dict[str, int] = {}
    for folder, _, files in os.walk(base):
        for name in files:
            path = Path(folder) / name
            if path.is_symlink():
                continue
            parts = path.relative_to(base).parts
            size = path.stat().st_size
            for level in range(1, min(depth, len(parts)) + 1):
                key = "/".join(parts[:level]) + ("/" if level < len(parts) else "")
                out[key] = out.get(key, 0) + size
    return out


def report(root: Path = ROOT, top: int = 15) -> str:
    lines = [f"free: {shutil.disk_usage(root).free / 1e9:.1f} GB", f"largest under data/ (top {top}):"]
    largest = sorted(sizes(root / "data").items(), key=lambda kv: (-kv[1], kv[0]))[:top]
    return "\n".join(lines + [f"{size / 1e6:10.1f} MB  data/{path}" for path, size in largest])


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    print(report())
