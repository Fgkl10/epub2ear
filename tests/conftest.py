"""Point the data folder away from the project before anything imports desktop.tts.build (D-032).

desktop/server/service.py loads drafts/ when it is imported. Without this, a test run would read the real drafts/ folder and
rewrite drafts that a running server is converting.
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


@pytest.fixture(autouse=True)
def _no_zh_model(monkeypatch):
    """Tests see Kokoro v1.0's voices only, whether or not this PC has v1.1-zh installed (D-044). A test that wants
    it installed patches this back."""
    from desktop.tts import kokoro, models

    monkeypatch.setattr(kokoro, "zh_installed", lambda: False)
    monkeypatch.setattr(models, "zh_installed", lambda: False)
