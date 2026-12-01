"""The pinned versions, install.ps1 and start.bat (D-064). IDs: INS-xx in desktop/docs/test-cases.md.

Nothing is installed here: install.ps1 runs only with -CheckOnly, in a copy, with a PATH made by the test.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from desktop import PROJECT

windows = pytest.mark.skipif(sys.platform != "win32", reason="install.ps1 and start.bat are for Windows")
SCRIPT = PROJECT / "install.ps1"
TORCH = {"torch", "torchvision"}


def lines(name: str) -> list[str]:
    text = (PROJECT / name).read_text(encoding="utf-8")
    return [s for s in (re.sub(r"(^|\s)#.*", "", line).strip() for line in text.splitlines()) if s]


def packages(name: str) -> dict[str, str]:
    """The packages a file names itself: normalized name -> the line."""
    return {re.sub(r"[-_.]+", "-", re.match(r"[\w.-]+", line)[0]).lower(): line
            for line in lines(name) if not line.startswith("-")}


def test_ins01_both_installs_share_one_list():
    base = packages("requirements-base.txt")
    assert "-c constraints.txt" in lines("requirements-base.txt") and base["mobi"] == "mobi==0.4.1"
    for name in ("requirements.txt", "requirements-ci.txt"):
        assert "-r requirements-base.txt" in lines(name)
        assert not base.keys() & packages(name).keys()
    assert not {"kokoro", "misaki"} & packages("requirements-ci.txt").keys()  # D-013
    for name in ("requirements-ocr.txt", "requirements-piper.txt"):
        assert "-c constraints.txt" in lines(name)


def test_ins02_every_named_package_is_pinned():
    pins = packages("constraints.txt")
    for name in ("base", "ci", "ocr", "piper"):
        missing = packages(f"requirements-{name}.txt").keys() - pins.keys() - TORCH
        assert not missing, name
    assert not packages("requirements.txt").keys() - pins.keys()
    for line in pins.values():
        assert re.match(r"[\w.-]+==[\w.]+( ;|$)", line), line  # exact, and no extras: pip refuses those here
    assert not [p for p in pins if p in TORCH | {"triton"} or p.startswith("nvidia-")]
    assert pins["sympy"].startswith("sympy==1.13.1 ")  # the only one torch 2.6.0 accepts


def test_ins03_the_same_torch_everywhere():
    script = SCRIPT.read_text(encoding="utf-8")
    torch, vision, build = (re.search(rf"^\${name} = '(.+?)'", script, re.M)[1]
                            for name in ("TorchVersion", "TorchvisionVersion", "CudaBuild"))
    ocr, made_from = packages("requirements-ocr.txt"), packages("constraints.in")
    assert ocr["torch"] == f"torch=={torch}+{build}" and ocr["torchvision"] == f"torchvision=={vision}+{build}"
    assert made_from["torch"] == f"torch=={torch}" and made_from["torchvision"] == f"torchvision=={vision}"
    assert made_from["python-doctr"] == ocr["python-doctr"]


def test_ins04_install_ps1_is_ascii():
    assert SCRIPT.read_bytes().isascii()


# ---------------- install.ps1 -CheckOnly and start.bat, in a folder with a space and brackets in its path

@pytest.fixture
def pc(tmp_path):
    class Pc:
        root = tmp_path / "my books (new) [1]"
        bin = tmp_path / "bin"

        def command(self, name: str, *output: str, code: int = 0) -> None:
            text = "\r\n".join(["@echo off", *(f"echo {line}" for line in output), f"exit /b {code}", ""])
            (self.bin / f"{name}.cmd").write_bytes(text.encode("mbcs"))

        def run(self, *cmd: str) -> tuple[int, str]:
            system = Path(os.environ["SystemRoot"]) / "System32"
            env = {**os.environ, "PATH": os.pathsep.join(map(str, (
                self.bin, system, system / "WindowsPowerShell" / "v1.0", system / "Wbem")))}
            out = subprocess.run(cmd, cwd=tmp_path, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                 text=True, errors="replace", timeout=120)
            return out.returncode, out.stdout + out.stderr

        def check(self, *args: str) -> tuple[int, str]:
            before = sorted(self.root.rglob("*"))
            result = self.run("powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                              str(self.root / "install.ps1"), "-CheckOnly", *args)
            assert sorted(self.root.rglob("*")) == before  # nothing made or removed
            return result

    made = Pc()
    made.root.mkdir()
    made.bin.mkdir()
    for name in ("install.ps1", "start.bat"):
        shutil.copy(PROJECT / name, made.root)
    made.command("ffmpeg")
    made.command("py", f" -V:3.99 *        {made.bin}\\missing.exe", f" -V:3.10          {sys.executable}")
    return made


@windows
def test_ins05_ready_to_install(pc):
    code, out = pc.check()
    assert code == 0 and "Nothing was changed" in out
    assert f"{sys.version_info[0]}.{sys.version_info[1]}, {sys.executable}".lower() in out.lower()


@windows
def test_ins06_what_is_missing_is_listed_together(pc):
    (pc.bin / "ffmpeg.cmd").unlink()
    pc.command("py", " -V:3.14 *        C:\\nowhere\\python.exe")
    pc.command("python", "Python was not found; run without arguments to install from the Microsoft Store", code=9)
    code, out = pc.check()
    assert code == 1 and "Nothing was changed" in out
    assert "winget install Gyan.FFmpeg" in out and "No 64-bit Python 3.10, 3.11 or 3.12 found" in out


@windows
def test_ins07_unsupported_or_32_bit_python(pc):
    (pc.bin / "py.cmd").unlink()
    for answer in ("3.14.True", "3.9.True", "3.12.False"):
        pc.command("python", answer)
        code, out = pc.check()
        assert code == 1 and "No 64-bit Python" in out, answer
    pc.command("python", "3.11.True")
    assert pc.check()[0] == 0


@windows
def test_ins08_a_broken_venv_is_never_replaced(pc):
    (pc.root / ".venv").mkdir()
    code, out = pc.check()
    assert code == 1 and "without Scripts\\python.exe" in out
    (pc.root / ".venv" / "Scripts").mkdir()
    (pc.root / ".venv" / "Scripts" / "python.exe").write_bytes(b"not a program")
    code, out = pc.check()
    assert code == 1 and "The existing .venv doesn't work" in out


@windows
def test_ins09_start_bat_before_the_install(pc):
    code, out = pc.run(str(pc.root / "start.bat"))
    assert code == 1 and "install.ps1" in out and "isn't installed yet" in out
    assert not (pc.root / ".venv").exists()
