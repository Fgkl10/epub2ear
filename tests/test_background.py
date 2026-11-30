"""What the installers in Settings share (D-056): desktop/core/background.py and desktop/tts/hub.py.
IDs: BG-xx in desktop/docs/test-cases.md. No test here touches the real model folders."""
import threading
import time

import pytest

from desktop.core.background import BackgroundInstall, InstallBusy
from desktop.tts import hub, models


def _until_idle(job):
    end = time.time() + 5
    while job.item is not None:
        assert time.time() < end, "the install didn't end"
        time.sleep(0.01)


def test_bg01_one_install_at_a_time_and_no_delete_under_it():
    job, gate = BackgroundInstall(), threading.Event()
    assert job.start("a", lambda: gate.wait(5), lambda: True, "busy") is True
    try:
        assert job.item == "a"
        with pytest.raises(InstallBusy, match="busy"):
            job.start("b", lambda: None, lambda: pytest.fail("prepared while busy"), "busy")
        with pytest.raises(InstallBusy, match="still installing"):
            with job.deleting("a", "still installing"):
                pytest.fail("deleted while installing")
        with job.deleting("b", "still installing"):  # another item can be deleted meanwhile
            pass
    finally:
        gate.set()
    _until_idle(job)


def test_bg02_nothing_to_install_or_refused_starts_nothing():
    job = BackgroundInstall()
    assert job.start("a", lambda: pytest.fail("started"), lambda: False, "busy") is False

    def refuse():
        raise InstallBusy("being deleted")

    with pytest.raises(InstallBusy, match="being deleted"):
        job.start("a", lambda: pytest.fail("started"), refuse, "busy")
    assert job.item is None and not job.lock.locked()


def test_bg03_errors_are_kept_per_item_until_the_next_try_or_delete():
    job = BackgroundInstall()

    def fail():
        raise OSError("network down")

    for item in ("a", "b"):
        job.start(item, fail, lambda: True, "busy")
        _until_idle(job)
    assert job.errors == {"a": "network down", "b": "network down"}
    job.start("a", lambda: None, lambda: True, "busy")
    _until_idle(job)
    assert job.errors == {"b": "network down"}
    with pytest.raises(OSError):  # a delete that fails keeps the error and frees the lock
        with job.deleting("b", "busy"):
            raise OSError("in use")
    assert job.errors == {"b": "network down"} and not job.lock.locked()
    with job.deleting("b", "busy"):
        pass
    assert job.errors == {}


def test_bg04_kokoro_zh_model_uses_it(monkeypatch, tmp_path):
    """Install, a second install meanwhile, no delete under it, a failure, and delete: in a folder of its own."""
    gate, files = threading.Event(), []
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    monkeypatch.setattr(models, "zh_installed", lambda: len(files) == len(models.ZH_FILES))
    monkeypatch.setattr(hub, "download", lambda repo, file: gate.wait(5) and files.append(file))
    model = models.ZhModel()
    assert model.install() is True and model.install() is False  # already installing
    assert model.status()["installing"] and not model.status()["installed"]
    with pytest.raises(InstallBusy, match="still downloading"):
        model.remove()
    gate.set()
    _until_idle(model.job)
    assert model.status()["installed"] and model.install() is False  # already installed

    folder = hub.repo_dir(models.ZH_REPO)
    assert folder.is_relative_to(tmp_path)
    folder.mkdir(parents=True)
    files.clear()

    def broken(repo, file):
        raise OSError("network down")

    monkeypatch.setattr(hub, "download", broken)
    model.install()
    _until_idle(model.job)
    assert model.status()["error"] == "Download failed: network down"
    model.remove()
    assert not folder.exists() and model.status()["error"] is None


def test_bg05_delete_cached_removes_the_entry_and_its_blob(tmp_path):
    plain = tmp_path / "plain.pt"  # Windows without symlinks: the snapshot entry is the file itself
    plain.write_bytes(b"x")
    hub.delete_cached(str(plain))
    hub.delete_cached(plain)  # gone already: nothing happens
    assert not plain.exists()
    blob, entry = tmp_path / "blob", tmp_path / "entry.pt"
    blob.write_bytes(b"x")
    try:
        entry.symlink_to(blob)
    except OSError:
        pytest.skip("this Windows account can't make symlinks")
    hub.delete_cached(entry)
    assert not entry.is_symlink() and not blob.exists()
