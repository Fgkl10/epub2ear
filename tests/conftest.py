"""Point the data folder away from the project (D-032).

Tests give every server and conversion a folder of their own in tmp_path. This is the safety net for code that reads
EPUB2EAR_DATA itself (a main(), DataPaths.from_env()): without it, a test could change the real drafts/ and library/.
"""
import os
import tempfile

import pytest

os.environ["EPUB2EAR_DATA"] = tempfile.mkdtemp(prefix="epub2ear-test-")
# A developer's own settings, under the old or the new names (D-048), must not reach the tests
for _name in ("DATA", "TTS", "ADVERTISE"):
    os.environ.pop("EBOOK_AUDIO_" + _name, None)
for _name in ("TTS", "ADVERTISE"):
    os.environ.pop("EPUB2EAR_" + _name, None)


@pytest.fixture
def api(tmp_path):
    """A client of a server of its own, with its workers running, a fake TTS and its data in tmp_path."""
    from desktop.paths import DataPaths
    from desktop.server.context import AppContext
    from tests.helpers import Client, RecordingTTS

    ctx = AppContext(DataPaths(tmp_path))
    ctx.speech.tts = RecordingTTS(ctx.paths)  # backend() returns it; the real Kokoro is never loaded
    with Client(ctx) as client:
        yield client
    assert ctx.close(), "a worker didn't stop at test teardown"  # nothing of this test runs on into the next one


@pytest.fixture(autouse=True)
def _no_zh_model(monkeypatch):
    """Tests see Kokoro v1.0's voices only, whether or not this PC has v1.1-zh installed (D-044). A test that wants
    it installed patches this back."""
    from desktop.tts import kokoro, models

    monkeypatch.setattr(kokoro, "zh_installed", lambda: False)
    monkeypatch.setattr(models, "zh_installed", lambda: False)


@pytest.fixture(autouse=True)
def _keep_kokoro_voice_files(monkeypatch):
    """Unticking a Kokoro voice deletes its cached .pt from models/huggingface/ (D-051). Tests untick voices, so
    they must never reach this PC's real cache: the deletions are recorded instead."""
    from desktop.tts import kokoro

    forgotten = []
    monkeypatch.setattr(kokoro, "forget_voice_file", forgotten.append)
    return forgotten


@pytest.fixture(autouse=True)
def _no_piper(monkeypatch, tmp_path_factory):
    """Tests see Piper as not installed, with no voices downloaded and no own voices, whether or not this PC has it
    (D-050). tests/test_tts_piper.py sets it up with a fake engine."""
    from desktop.tts import piper, piper_voices

    monkeypatch.setattr(piper, "ENGINE_MODULE", "piper_not_installed_in_tests")
    monkeypatch.setattr(piper_voices, "cached_file", lambda file: None)
    monkeypatch.setattr(piper_voices, "OWN_DIR", tmp_path_factory.mktemp("piper-own"))
