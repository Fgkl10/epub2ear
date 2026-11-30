"""The Hugging Face cache inside the project (models/huggingface/, D-028): find, download and delete single files.
Nothing here needs huggingface_hub until it is called, and without it (CI, D-013) nothing is cached."""
from __future__ import annotations

import os
from pathlib import Path


def repo_dir(repo: str) -> Path:
    """The hub's own layout: $HF_HOME/hub/models--<org>--<name> (HF_HOME is set by desktop/__init__.py)."""
    return Path(os.environ["HF_HOME"]) / "hub" / ("models--" + repo.replace("/", "--"))


def cached(repo: str, file: str) -> str | None:
    """The local path of one repo file, or None. Never uses the network."""
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return None
    path = try_to_load_from_cache(repo, file)
    return path if isinstance(path, str) else None


def download(repo: str, file: str) -> str:
    from huggingface_hub import hf_hub_download

    return hf_hub_download(repo, file)


def delete_cached(path: str | Path) -> None:
    """Delete a cached file: a snapshot entry that is a symlink to its blob, or (no symlinks on Windows) the file
    itself."""
    entry = Path(path)
    blob = entry.resolve()
    entry.unlink(missing_ok=True)
    if blob != entry:
        blob.unlink(missing_ok=True)
