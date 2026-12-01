"""Install and remove the Chinese OCR from the web page's Settings (D-055).

The Chinese OCR is PaddleOCR in a venv of its own, .venv-ocr-zh in the project, with its models in models/paddlex
(D-054). Installing it is three steps in a background thread:
  1. venv:     the server's Python makes the venv (python -m venv)
  2. packages: pip installs requirements-ocr-zh.txt (GPU build) or requirements-ocr-zh-cpu.txt (CPU build); the GPU
               build is picked when an NVIDIA driver is found (nvidia-smi runs)
  3. models:   the OCR reads one blank page, which downloads the models, so the first scan doesn't wait for them
Progress is the size of both folders against an estimate. Removing deletes both folders; it is refused while an
install runs or while Chinese OCR reads a scan. A venv set with EPUB2EAR_OCR_ZH_PYTHON is the user's own: it is shown
but never installed over or removed.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .. import MODELS, PROJECT, env
from ..core.background import BackgroundInstall, InstallBusy

VENV = PROJECT / ".venv-ocr-zh"
MODELS_DIR = MODELS / "paddlex"
# pip's downloads during an install: inside the project (D-028), not the user's pip cache. A broken download of a
# large wheel (cuDNN is 565 MB) fails pip; a retry then takes the finished wheels from here. Deleted after success;
# kept after a failure, so the next Download resumes.
PIP_CACHE = MODELS / "pip-cache"
PIP_TRIES = 3
REQUIREMENTS = {"gpu": PROJECT / "requirements-ocr-zh.txt", "cpu": PROJECT / "requirements-ocr-zh-cpu.txt"}
# Bytes on disk after an install, venv + models: measured for the GPU build (2026-11-30: 4.06 GB venv, of it 2.3 GB
# CUDA libraries and 1.1 GB Paddle, + 0.14 GB models). The CPU build is an estimate: without the CUDA libraries and
# with a smaller Paddle. Progress is capped at the total, so a wrong estimate only shows a wrong "of N MB".
TOTAL_BYTES = {"gpu": 4_200_000_000, "cpu": 1_200_000_000}
STEPS = ("venv", "packages", "models")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _folder_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for f in path.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:  # a file pip is writing or removing right now
            pass
    return total


def _site_packages(venv: Path) -> list[Path]:
    return [p for p in (venv / "Lib" / "site-packages", *venv.glob("lib/python3*/site-packages")) if p.is_dir()]


def gpu_found() -> bool:
    """An NVIDIA driver is installed: nvidia-smi runs and exits with 0."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return False
    try:
        return subprocess.run([exe, "-L"], capture_output=True, timeout=20, creationflags=_NO_WINDOW).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


ITEM = "ocr-zh"  # the one thing ZhOcr's BackgroundInstall installs


class ZhOcr:
    """The install state of the Chinese OCR. One install at a time, in the background."""

    def __init__(self) -> None:
        self.job = BackgroundInstall()
        self.removing = False  # a delete takes a minute or two (about 25 000 files)
        self.step: str | None = None
        self.build: str | None = None  # the build being installed
        self._gpu: bool | None = None  # nvidia-smi checked once

    # ------------------------------------------------------------ state

    @property
    def installing(self) -> bool:
        return self.job.item is not None

    @staticmethod
    def managed() -> bool:
        """True when the venv is the project's own .venv-ocr-zh, which Settings may install and remove."""
        value, _ = env("OCR_ZH_PYTHON")
        return not value

    @staticmethod
    def venv() -> Path:
        from .engine import zh_python

        python = zh_python()
        return python.parents[1]  # <venv>/Scripts/python.exe or <venv>/bin/python

    def installed_build(self) -> str | None:
        """'gpu' / 'cpu' when PaddleOCR and Paddle are installed in the venv, else None. Both are needed: pip may
        unpack paddleocr before Paddle, and an install cut off there must not look installed."""
        from .engine import zh_python

        if not zh_python().exists():
            return None
        for site in _site_packages(self.venv()):
            if not (site / "paddleocr").is_dir():
                continue
            if any(site.glob("paddlepaddle_gpu-*.dist-info")):
                return "gpu"
            if any(site.glob("paddlepaddle-*.dist-info")):
                return "cpu"
        return None

    def wanted_build(self) -> str:
        if self._gpu is None:
            self._gpu = gpu_found()
        return "gpu" if self._gpu else "cpu"

    def status(self) -> dict:
        installing = self.installing  # read once: the install thread can end while this runs
        installed = None if installing or self.removing else self.installed_build()
        build = (self.build if installing else installed) or self.wanted_build()
        total = TOTAL_BYTES[build]
        # pip downloads into the cache first, then unpacks into the venv: the larger of the two, so nothing counts twice.
        done = max(_folder_bytes(VENV), _folder_bytes(PIP_CACHE)) + _folder_bytes(MODELS_DIR) if installing else 0
        return {"installed": installed is not None, "installing": installing, "removing": self.removing,
                "step": self.step,
                "steps": len(STEPS), "build": build, "done_bytes": min(done, total), "total_bytes": total,
                "error": self.job.errors.get(ITEM), "managed": self.managed(), "in_use": in_use()}

    # ------------------------------------------------------------ install

    def install(self) -> bool:
        """Start the install. False when it is installed already. Raises PermissionError for a venv set by
        EPUB2EAR_OCR_ZH_PYTHON, InstallBusy while an install or a delete runs."""
        if not self.managed():
            raise PermissionError("The Chinese OCR is set by EPUB2EAR_OCR_ZH_PYTHON; install it there by hand")
        return self.job.start(ITEM, self._install, self._prepare, "The Chinese OCR is being installed")

    def _prepare(self) -> bool:
        if self.removing:
            raise InstallBusy("The Chinese OCR is being deleted: wait for it to finish")
        if self.installed_build():
            return False
        self.step, self.build = STEPS[0], self.wanted_build()
        return True

    def _install(self) -> None:
        log = tempfile.NamedTemporaryFile("w+", prefix="epub2ear-ocr-zh-", suffix=".log", delete=False,
                                          encoding="utf-8", errors="replace")
        try:
            for step in STEPS:
                self.step = step
                getattr(self, f"step_{step}")(log)
        except Exception as e:
            log.flush()
            log.seek(0)
            tail = log.read()[-1500:].strip()
            shutil.rmtree(VENV, ignore_errors=True)  # a half-made venv would look installed to a later check
            raise RuntimeError(f"Installing the Chinese OCR failed at step '{self.step}': {e}"
                               + (f"\n{tail}" if tail else "")) from e
        finally:
            log.close()
            Path(log.name).unlink(missing_ok=True)
            self.step = None

    @staticmethod
    def run_command(cmd: list[str], log, env: dict | None = None) -> None:
        log.write("$ " + " ".join(cmd) + "\n")
        log.flush()
        done = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=_NO_WINDOW)
        if done.returncode:
            raise RuntimeError(f"{Path(cmd[0]).name} exited with code {done.returncode}")

    def step_venv(self, log) -> None:
        shutil.rmtree(VENV, ignore_errors=True)
        self.run_command([sys.executable, "-m", "venv", str(VENV)], log)

    def step_packages(self, log) -> None:
        import os

        from .engine import zh_python

        cmd = [str(zh_python()), "-m", "pip", "install", "--disable-pip-version-check", "--retries", "10",
               "--timeout", "60", "-r", str(REQUIREMENTS[self.build])]
        # pip downloads each wheel into a temp folder before it reaches the cache: with the temp folder inside the
        # cache, the progress line moves during a 1 GB wheel too, and nothing is left in the system's temp folder.
        tmp = PIP_CACHE / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        environ = dict(os.environ, PIP_CACHE_DIR=str(PIP_CACHE), TMP=str(tmp), TEMP=str(tmp), TMPDIR=str(tmp))
        for attempt in range(1, PIP_TRIES + 1):
            try:
                self.run_command(cmd, log, environ)
                break
            except RuntimeError:
                if attempt == PIP_TRIES:
                    raise
                log.write(f"\n--- try {attempt + 1} of {PIP_TRIES}: finished downloads come from the cache ---\n")
        shutil.rmtree(PIP_CACHE, ignore_errors=True)  # installed: the 4 GB of wheels are not needed again

    def step_models(self, log) -> None:
        import numpy as np

        from .engine import ChineseEngine

        engine = ChineseEngine()  # downloads the models into models/paddlex while it starts
        try:
            engine(np.full((200, 200, 3), 255, dtype=np.uint8))
        finally:
            engine.close()

    # ------------------------------------------------------------ remove

    def remove(self) -> None:
        """Delete the venv and the models. Raises PermissionError for a venv set by EPUB2EAR_OCR_ZH_PYTHON,
        InstallBusy while installing, deleting or reading a scan, RuntimeError when files are left. The folders go
        outside the lock, with `removing` set: meanwhile status() says so, install() and a new Chinese OCR worker
        (engine.ChineseEngine) are refused."""
        if not self.managed():
            raise PermissionError("The Chinese OCR is set by EPUB2EAR_OCR_ZH_PYTHON; remove it there by hand")
        with self.job.deleting(ITEM, "The Chinese OCR is being installed"):
            if self.removing:
                raise InstallBusy("The Chinese OCR is being deleted already")
            if in_use():
                raise InstallBusy("The Chinese OCR is reading a scan: wait for it to finish")
            self.removing = True
        try:
            shutil.rmtree(VENV, ignore_errors=True)
            shutil.rmtree(MODELS_DIR, ignore_errors=True)
            shutil.rmtree(PIP_CACHE, ignore_errors=True)  # left by a failed install
        finally:
            self.removing = False
        if VENV.exists():  # Windows keeps a file that another program holds open
            raise RuntimeError(f"Some files could not be deleted; close programs using {VENV} and try again")


def in_use() -> bool:
    from .engine import zh_workers

    return zh_workers() > 0


zh_ocr = ZhOcr()
