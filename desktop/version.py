"""The version of this copy of epub2ear, from the git tags (D-063).

The installed package's version is the one it had at `pip install -e .`, so after a `git pull` it is out of date.
git gives the real one, in the same form as the Android app's (A-031): 0.8.0 on a tag, 0.8.0-9-gc1eb469 nine commits
after it. Like the app's, it doesn't show uncommitted changes.
"""
from __future__ import annotations

import os
import subprocess
from importlib import metadata
from pathlib import Path

from . import PROJECT

UNKNOWN = "unknown"
NO_GIT_VERSION = "0+unknown"  # fallback_version in pyproject.toml: installed without git, e.g. from a ZIP download
GIT_TIMEOUT_S = 5
DESCRIBE = ("git", "describe", "--tags", "--match", "v[0-9]*", "--always")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def app_version(project: Path = PROJECT) -> str:
    """git's version, else the installed package's (in Python's form, such as 0.8.0.post1.dev9+gc1eb469), else
    "unknown". Never raises. It reads the files as they are now: the server calls it once, when it starts."""
    return _from_git(project) or _from_package() or UNKNOWN


def _from_git(project: Path) -> str:
    if not (project / ".git").exists():  # a file in a git worktree
        return ""
    # A broken .git must not make git use the repository of a folder further up.
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(project.parent)}
    try:
        out = subprocess.run(DESCRIBE, cwd=project, env=env, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=GIT_TIMEOUT_S, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):  # no git, or too slow
        return ""
    return out.stdout.strip().removeprefix("v") if out.returncode == 0 else ""


def _from_package() -> str:
    try:
        version = metadata.version("epub2ear")
    except metadata.PackageNotFoundError:
        return ""
    return "" if version == NO_GIT_VERSION else version
