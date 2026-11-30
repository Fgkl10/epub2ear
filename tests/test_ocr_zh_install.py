"""The Chinese OCR installed and removed from Settings (desktop/ocr/zh_install.py and assets.py, D-055, D-056).
IDs: OCRZH-xx in desktop/docs/test-cases.md. No real venv or pip: the folders live in tmp_path and the steps are fakes."""
import sys
import threading
import time

import pytest

from desktop.ocr import engine, zh_install
from desktop.ocr.assets import ZH_ASSET, ZhOcrAssets
from tests.test_server import V1, api  # noqa: F401 - api is a fixture


@pytest.fixture
def ocr(tmp_path, monkeypatch):
    """A fresh install state on folders in tmp_path, with steps that make the files a real install leaves."""
    venv, models = tmp_path / ".venv-ocr-zh", tmp_path / "paddlex"
    python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    monkeypatch.delenv("EPUB2EAR_OCR_ZH_PYTHON", raising=False)
    monkeypatch.delenv("EBOOK_AUDIO_OCR_ZH_PYTHON", raising=False)
    monkeypatch.setattr(zh_install, "VENV", venv)
    monkeypatch.setattr(zh_install, "MODELS_DIR", models)
    monkeypatch.setattr(zh_install, "PIP_CACHE", tmp_path / "pip-cache")
    monkeypatch.setattr(engine, "zh_python", lambda: python)
    monkeypatch.setattr(zh_install, "gpu_found", lambda: True)
    state = zh_install.ZhOcr()
    monkeypatch.setattr(zh_install, "zh_ocr", state)
    state.gate = threading.Event()
    state.gate.set()
    state.ran = []

    def venv_step(log):
        state.ran.append("venv")
        python.parent.mkdir(parents=True)
        python.write_bytes(b"python")

    def packages_step(log):
        state.ran.append(("packages", state.build))
        state.gate.wait(5)  # tests hold the install here to look at it while it runs
        site = venv / "Lib" / "site-packages"
        (site / "paddleocr").mkdir(parents=True)
        (site / ("paddlepaddle_gpu-3.3.1.dist-info" if state.build == "gpu" else "paddlepaddle-3.3.1.dist-info")).mkdir()
        (site / "paddle.bin").write_bytes(b"x" * 1000)

    def models_step(log):
        state.ran.append("models")
        models.mkdir()
        (models / "det.bin").write_bytes(b"m" * 100)

    state._step_venv, state._step_packages, state._step_models = venv_step, packages_step, models_step
    state.paths = (venv, models, python)
    return state


def _until(cond, timeout=5.0):
    end = time.time() + timeout
    while not cond():
        assert time.time() < end, "timed out"
        time.sleep(0.02)


def test_ocrzh01_status_not_installed_picks_the_build(ocr, monkeypatch):
    s = ocr.status()
    assert (s["installed"], s["installing"], s["build"], s["managed"], s["in_use"]) == (False, False, "gpu", True, False)
    assert s["total_bytes"] == zh_install.TOTAL_BYTES["gpu"] and s["steps"] == 3
    cpu = zh_install.ZhOcr()
    monkeypatch.setattr(zh_install, "gpu_found", lambda: False)
    assert cpu.status()["build"] == "cpu" and cpu.status()["total_bytes"] == zh_install.TOTAL_BYTES["cpu"]


def test_ocrzh01_gpu_found_needs_nvidia_smi(monkeypatch):
    monkeypatch.setattr(zh_install.shutil, "which", lambda name: None)
    assert zh_install.gpu_found() is False


def test_ocrzh02_install_runs_three_steps_then_reports_installed(ocr):
    ocr.gate.clear()
    ocr.install()
    _until(lambda: ocr.step == "packages")
    s = ocr.status()
    assert s["installing"] and s["step"] == "packages" and not s["installed"] and s["done_bytes"] > 0
    with pytest.raises(RuntimeError, match="being installed"):  # one install at a time
        ocr.install()
    with pytest.raises(RuntimeError, match="being installed"):  # and no delete under it
        ocr.remove()
    ocr.gate.set()
    _until(lambda: not ocr.installing)
    s = ocr.status()
    assert ocr.ran == ["venv", ("packages", "gpu"), "models"]
    assert (s["installed"], s["build"], s["error"], s["step"]) == (True, "gpu", None, None)
    assert ocr.install() is False and len(ocr.ran) == 3  # installed already: nothing happens


def test_ocrzh02_cpu_build_without_nvidia(ocr, monkeypatch):
    monkeypatch.setattr(zh_install, "gpu_found", lambda: False)
    ocr._gpu = None
    ocr.install()
    _until(lambda: not ocr.installing)
    assert ("packages", "cpu") in ocr.ran and ocr.status()["build"] == "cpu"
    assert zh_install.REQUIREMENTS["cpu"].exists() and zh_install.REQUIREMENTS["gpu"].exists()


def test_ocrzh03_failed_step_shows_the_log_and_removes_the_half_made_venv(ocr):
    venv, _, _ = ocr.paths

    def broken(log):
        log.write("ERROR: No matching distribution found for paddlepaddle-gpu==3.3.1\n")
        raise RuntimeError("python.exe exited with code 1")
    ocr._step_packages = broken
    ocr.install()
    _until(lambda: not ocr.installing)
    s = ocr.status()
    assert not s["installed"] and not venv.exists()
    assert "step 'packages'" in s["error"] and "No matching distribution" in s["error"]


def test_ocrzh03_pip_retried_with_a_cache_in_the_project(ocr, tmp_path):
    """A broken download (a 565 MB wheel cut off) fails pip; the step tries again, with the finished downloads in a
    cache inside the project, and deletes that cache once installed."""
    calls = []

    def flaky(cmd, log, env=None):
        calls.append(env["PIP_CACHE_DIR"])
        assert env["TEMP"] == str(tmp_path / "pip-cache" / "tmp")  # partial downloads count in the progress
        zh_install.PIP_CACHE.mkdir(exist_ok=True)
        if len(calls) < 2:
            raise RuntimeError("python.exe exited with code 1")
    ocr._run = flaky
    ocr.build = "gpu"
    zh_install.ZhOcr._step_packages(ocr, open(tmp_path / "log.txt", "w+"))
    assert calls == [str(tmp_path / "pip-cache")] * 2 and not zh_install.PIP_CACHE.exists()
    ocr._run = lambda cmd, log, env=None: (_ for _ in ()).throw(RuntimeError("exited with code 1"))
    with pytest.raises(RuntimeError):  # gives up after PIP_TRIES
        zh_install.ZhOcr._step_packages(ocr, open(tmp_path / "log2.txt", "w+"))


def test_ocrzh04_delete_removes_both_folders_and_waits_for_a_running_ocr(ocr):
    venv, models, _ = ocr.paths
    ocr.install()
    _until(lambda: not ocr.installing)
    engine._count_worker(1)  # a Chinese scan is being read
    try:
        assert ocr.status()["in_use"]
        with pytest.raises(RuntimeError, match="reading a scan"):
            ocr.remove()
    finally:
        engine._count_worker(-1)
    zh_install.PIP_CACHE.mkdir()  # left by an earlier failed install
    ocr.remove()
    assert not venv.exists() and not models.exists() and not zh_install.PIP_CACHE.exists()
    assert not ocr.status()["installed"]


def test_ocrzh04_while_deleting_install_and_new_ocr_are_refused(ocr, monkeypatch):
    """A delete takes a minute or two: a reloaded page must not offer Download into the folder being deleted."""
    ocr.install()
    _until(lambda: not ocr.installing)
    gate, real_rmtree = threading.Event(), zh_install.shutil.rmtree

    def slow_rmtree(path, ignore_errors=False):
        gate.wait(5)
        real_rmtree(path, ignore_errors=ignore_errors)
    monkeypatch.setattr(zh_install.shutil, "rmtree", slow_rmtree)
    worker = threading.Thread(target=ocr.remove)
    worker.start()
    _until(lambda: ocr.removing)
    try:
        s = ocr.status()
        assert s["removing"] and not s["installed"]
        with pytest.raises(RuntimeError, match="being deleted"):
            ocr.install()
        with pytest.raises(RuntimeError, match="being deleted"):
            ocr.remove()
        with pytest.raises(ValueError, match="being deleted"):
            engine.ChineseEngine()
    finally:
        gate.set()
        worker.join(5)
    assert not ocr.removing and not ocr.status()["installed"]


def test_ocrzh04_paddleocr_without_paddle_is_not_installed(ocr):
    """pip may unpack paddleocr before Paddle: an install cut off there (a server restart) is not installed."""
    venv, _, python = ocr.paths
    python.parent.mkdir(parents=True)
    python.write_bytes(b"python")
    (venv / "Lib" / "site-packages" / "paddleocr").mkdir(parents=True)
    assert ocr.installed_build() is None
    (venv / "Lib" / "site-packages" / "paddlepaddle-3.3.1.dist-info").mkdir()
    assert ocr.installed_build() == "cpu"


def test_ocrzh05_a_venv_set_by_the_variable_is_left_alone(ocr, monkeypatch, tmp_path):
    monkeypatch.setenv("EPUB2EAR_OCR_ZH_PYTHON", str(tmp_path / "elsewhere" / "python.exe"))
    assert ocr.status()["managed"] is False
    with pytest.raises(PermissionError):
        ocr.install()
    with pytest.raises(PermissionError):
        ocr.remove()


def test_ocrzh06_api(api, ocr, monkeypatch, tmp_path):  # noqa: F811
    """On the same routes as every engine's assets; /info says which id reads Chinese scans (D-056)."""
    owner = api.get(f"{V1}/info").json()["ocr_assets"]["zh"]
    url = f"{V1}/engines/{owner}/assets"
    item = f"{url}/{ZH_ASSET}"

    def row(r):
        assert r.status_code == 200, r.text
        (group,) = r.json()["groups"]
        (asset,) = group["assets"]
        return asset

    asset = row(api.get(url))
    assert not asset["installed"] and asset["installable"] and asset["scan_languages"] == ["zh"]
    ocr.gate.clear()
    assert row(api.post(item))["installing"] is True
    assert api.post(item).status_code == 409  # installing
    assert api.delete(item).status_code == 409
    ocr.gate.set()
    _until(lambda: not ocr.installing)
    assert row(api.get(url))["installed"] is True
    assert row(api.post(item))["installed"] is True and len(ocr.ran) == 3  # installed already: nothing happens
    # a Chinese scan being cleaned keeps it; an English one doesn't
    drafts = api.ctx.drafts
    with drafts.lock:
        drafts.drafts["x"] = {"id": "x", "status": "cleaning", "ocr_lang": "zh"}
    r = api.delete(item)
    assert r.status_code == 409 and "being cleaned" in r.json()["detail"]
    with drafts.lock:
        drafts.drafts["x"]["ocr_lang"] = "en"
    assert row(api.delete(item))["installed"] is False
    with drafts.lock:
        del drafts.drafts["x"]
    assert api.post(f"{url}/nope").status_code == 404 and api.delete(f"{url}/nope").status_code == 404
    monkeypatch.setenv("EPUB2EAR_OCR_ZH_PYTHON", str(tmp_path / "elsewhere" / "python.exe"))
    assert api.post(item).status_code == 400 and api.delete(item).status_code == 400
    assert owner not in [b["id"] for b in api.get(f"{V1}/settings/tts").json()["backends"]]  # not a speech engine
    assert api.get(f"{V1}/ocr/zh").status_code == 404  # the routes before D-056


def test_ocrzh08_the_row_shows_every_state(ocr, monkeypatch, tmp_path):
    def state():
        (group,) = ZhOcrAssets().asset_groups()
        (asset,) = group.assets
        return group, asset

    group, asset = state()
    assert (group.status_key, group.status_params) == ("assets.ocr_zh.not_installed_gpu", {"mb": 4200})
    ocr.gate.clear()
    ocr.install()
    _until(lambda: ocr.step == "packages")
    group, asset = state()
    assert asset.installing and group.status_key is None and asset.done_bytes > 0
    assert (asset.status_key, asset.status_params) == ("assets.ocr_zh.step_packages", {"n": 2, "steps": 3})
    ocr.gate.set()
    _until(lambda: not ocr.installing)
    group, asset = state()
    assert asset.installed and group.status_key == "assets.ocr_zh.installed_gpu" and asset.status_key is None
    monkeypatch.setattr(zh_install, "in_use", lambda: True)
    assert state()[1].in_use
    monkeypatch.setattr(zh_install, "in_use", lambda: False)
    ocr.removing = True
    group, asset = state()
    assert asset.removing and asset.status_key == "assets.ocr_zh.deleting" and group.status_key is None
    ocr.removing = False
    monkeypatch.setenv("EPUB2EAR_OCR_ZH_PYTHON", str(tmp_path / "elsewhere" / "python.exe"))
    group, asset = state()
    assert group.status_key == "assets.ocr_zh.elsewhere" and not asset.installable and not asset.deletable


def test_ocrzh07_missing_ocr_points_to_settings():
    assert "Settings > Chinese OCR > Download" in engine.INSTALL_HINT_ZH
