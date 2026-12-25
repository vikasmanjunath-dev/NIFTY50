"""Free-space figures for the refresh guard and the reports (T-241, T-243, R-34). Read only: nothing here deletes."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

MIN_FREE_GB = 5.0
WARN_FREE_GB = 8.0   # warn while there is still time to free space before the evening refresh refuses to start


def free_gb(path) -> float:
    return shutil.disk_usage(path).free / 1e9


def warning(path, free=free_gb) -> str | None:
    """What to tell the owner when space is getting low, or None."""
    left = free(path)
    if left >= WARN_FREE_GB:
        return None
    text = f"Only {left:.1f} GB free; the evening refresh will not start under {MIN_FREE_GB:g} GB."
    named = ", ".join(f"data/{name} {size / 1e9:.1f} GB" for name, size in largest(Path(path) / "data", 3))
    return f"{text} Largest: {named}." if named else text


def sizes(root) -> dict[str, int]:
    """Bytes under each immediate child of `root`; symlinks are not followed and unreadable files are skipped."""
    out = {}
    for child in sorted(Path(root).iterdir()) if Path(root).exists() else []:
        total = 0
        if child.is_file() and not child.is_symlink():
            total = child.stat().st_size
        elif child.is_dir() and not child.is_symlink():
            for base, _, names in os.walk(child):
                for name in names:
                    try:
                        total += os.lstat(os.path.join(base, name)).st_size
                    except OSError:
                        continue
        out[child.name] = total
    return out


def largest(root, n: int = 15) -> list[tuple[str, int]]:
    """The n largest paths two levels under `root` (for example processed/vector_index), largest first."""
    found = [(f"{top}/{name}", size) for top in sizes(root) if (Path(root) / top).is_dir() for name, size in sizes(Path(root) / top).items()]
    return sorted(found, key=lambda x: (-x[1], x[0]))[:n]
