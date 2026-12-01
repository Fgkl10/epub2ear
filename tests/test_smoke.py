"""The smoke script's own checks, without Kokoro (D-065). IDs refer to desktop/docs/test-cases.md (SMK-xx).
ffmpeg is real. The speech is a tone, as long as a voice would take."""
import sys
import types

import numpy as np
import pytest

from desktop.paths import DataPaths
from desktop.tts.kokoro import SAMPLE_RATE
from desktop.tts.manifest import read_manifest, write_manifest
from tests import smoke
from tests.helpers import FakeTTS

PER_SECOND = {"en": 15, "zh": 5}
NO_GPU = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False))  # stands in for torch


class ToneTTS(FakeTTS):
    """A tone for each sentence. `quiet`: the number of the sentence that is silent."""

    def __init__(self, paths, per_second, quiet=None):
        super().__init__(paths)
        self.per_second, self.quiet, self.made = per_second, quiet, 0

    def synth(self, text, voice="af_heart", speed=1.0):
        self.made += 1
        t = np.arange(len(text) * SAMPLE_RATE // self.per_second) / SAMPLE_RATE
        return (0 if self.made == self.quiet else 0.3) * np.sin(2 * np.pi * 220 * t).astype(np.float32)


def converted(tmp_path, lang="en", per_second=None, quiet=None):
    paths = DataPaths(tmp_path)
    return smoke.convert(lang, ToneTTS(paths, per_second or PER_SECOND[lang], quiet), paths)


@pytest.mark.parametrize("lang", list(smoke.BOOKS))
def test_smk01_a_good_book_passes(tmp_path, lang):
    folder, expected = converted(tmp_path, lang)
    assert len(expected) >= 6
    assert smoke.problems(folder, lang, expected) == []


def test_smk02_bad_speech_is_found(tmp_path):
    for name, options, message in (("silent", {"quiet": 3}, "sentence 3 is silent"),
                                   ("short", {"per_second": 100}, "characters per second"),
                                   ("long", {"per_second": 3}, "characters per second")):
        (tmp_path / name).mkdir()
        found = smoke.problems(*_args(converted(tmp_path / name, **options)))
        assert len(found) == 1 and message in found[0], (name, found)


def _args(result):
    folder, expected = result
    return folder, "en", expected


def test_smk03_a_bad_manifest_is_found(tmp_path):
    folder, expected = converted(tmp_path)

    def found_after(change):
        book = read_manifest(folder)
        original = read_manifest(folder)
        change(book, book["chapters"][0])
        write_manifest(folder, book)
        try:
            return " / ".join(smoke.problems(folder, "en", expected))
        finally:
            write_manifest(folder, original)

    assert "expected one finished chapter" in found_after(lambda b, c: b.update(complete=False))
    assert "expected one finished chapter" in found_after(lambda b, c: b["chapters"].append(c))
    assert "the language is zh" in found_after(lambda b, c: b.update(language="zh"))
    assert "aren't the cleaned book's" in found_after(lambda b, c: c["sentences"].pop())
    assert "size_bytes is 1" in found_after(lambda b, c: c.update(size_bytes=1))
    assert "duration_ms is" in found_after(lambda b, c: c.update(duration_ms=c["duration_ms"] + 1000))
    assert "don't span the chapter" in found_after(lambda b, c: c["sentences"][-1].update(end_ms=1))
    assert "sentence 2 ends before it starts" in found_after(lambda b, c: c["sentences"][1].update(end_ms=0))
    assert "sentence 1 doesn't end where" in found_after(lambda b, c: c["sentences"][1].update(start_ms=1))
    assert smoke.problems(folder, "en", expected) == []  # every change was undone


def test_smk04_skipped_without_a_gpu(monkeypatch, capsys):
    def no_conversion(*args):
        raise AssertionError("it must not convert")

    monkeypatch.setattr(smoke, "convert", no_conversion)
    monkeypatch.setitem(sys.modules, "torch", None)  # importing it raises ModuleNotFoundError
    for args in ([], ["--cpu"]):
        assert smoke.main(args) == smoke.SKIPPED
        assert "PyTorch isn't installed" in capsys.readouterr().out
    monkeypatch.setitem(sys.modules, "torch", NO_GPU)
    assert smoke.main([]) == smoke.SKIPPED
    assert "can't use a GPU" in capsys.readouterr().out


def test_smk06_a_broken_pytorch_is_not_skipped(monkeypatch, tmp_path):
    (tmp_path / "torch.py").write_text("import a_package_that_is_missing\n", encoding="utf-8")
    monkeypatch.delitem(sys.modules, "torch", raising=False)
    monkeypatch.syspath_prepend(str(tmp_path))
    for args in ([], ["--cpu"]):
        with pytest.raises(ModuleNotFoundError, match="a_package_that_is_missing"):  # Python exits with 1
            smoke.main(args)


def test_smk05_exit_codes_and_cleanup(monkeypatch, capsys):
    """--cpu works with a PyTorch that can't use a GPU. The temporary folder is deleted, also after a failure."""
    roots, devices, rate = [], [], PER_SECOND["en"]

    def fake_kokoro(paths, device):
        roots.append(paths.root)
        devices.append(device)
        return ToneTTS(paths, rate)

    monkeypatch.setitem(sys.modules, "torch", NO_GPU)
    monkeypatch.setattr(smoke, "KokoroBackend", fake_kokoro)
    assert smoke.main(["--cpu"]) == smoke.PASSED
    assert "PASSED: en" in capsys.readouterr().out
    rate = 100
    assert smoke.main(["--cpu"]) == smoke.FAILED
    assert "FAILED: en" in capsys.readouterr().out
    assert devices == ["cpu", "cpu"] and len(roots) == 2
    assert not any(root.exists() for root in roots)
