"""Walks a repo directory and yields .py file paths, respecting common ignore patterns."""
import os
from pathlib import Path
from typing import Iterator

DEFAULT_IGNORE_DIRS = {
    ".git", "__pycache__", "venv", ".venv", "env",
    "node_modules", "build", "dist", ".tox", ".mypy_cache",
    ".pytest_cache", "site-packages", "egg-info",
}


def walk_python_files(repo_path: str, ignore_dirs: set[str] | None = None) -> Iterator[Path]:
    """Yield Path objects for every .py file under repo_path, skipping ignored dirs."""
    ignore = ignore_dirs if ignore_dirs is not None else DEFAULT_IGNORE_DIRS
    root = Path(repo_path).resolve()

    for dirpath, dirnames, filenames in os.walk(root):
        # prune ignored dirs in-place so os.walk doesn't descend into them
        dirnames[:] = [d for d in dirnames if d not in ignore and not d.endswith(".egg-info")]

        for fname in filenames:
            if fname.endswith(".py"):
                yield Path(dirpath) / fname


def relative_path(file_path: Path, repo_path: str) -> str:
    """Return file_path as a string relative to repo_path, using forward slashes."""
    root = Path(repo_path).resolve()
    return str(file_path.resolve().relative_to(root)).replace(os.sep, "/")