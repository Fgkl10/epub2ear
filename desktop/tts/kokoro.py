"""The Kokoro backend (D-045): Kokoro-82M (https://huggingface.co/hexgrad/Kokoro-82M) and, when installed,
Kokoro-82M-v1.1-zh (D-044). Nothing heavy at import: torch, kokoro and misaki load with the first sentence."""
from __future__ import annotations

import re
import threading

import numpy as np

from .. import MODELS
from . import voice_traits
from .backend import (Asset, AssetBusy, AssetGroup, AssetNotFound, AssetRefused, Backend, EngineInfo, Fact,
                      Voice)
from .models import V10_REPO, ZH_REPO, ZH_SIZE, ZH_VOICES, ZhModel, repo_of, zh_installed

SAMPLE_RATE = 24000
REPO = V10_REPO

# Every v1.0 voice by the language it speaks (D-043): all English and Chinese files in the repo's voices/ (checked
# 2026-11-29). The voice's first letter is its language: a = American English, b = British English, z = Mandarin
# Chinese; f/m = female/male. The language codes match desktop/core/language.py.
V10_VOICES = {
    "en": ["af_heart", "af_bella", "af_nicole", "af_sarah", "af_sky",
           "af_alloy", "af_aoede", "af_jessica", "af_kore", "af_nova", "af_river",
           "am_michael", "am_fenrir", "am_puck", "am_adam",
           "am_echo", "am_eric", "am_liam", "am_onyx", "am_santa",
           "bf_emma", "bf_isabella", "bf_alice", "bf_lily",
           "bm_george", "bm_fable", "bm_lewis", "bm_daniel"],
    "zh": ["zf_xiaoxiao", "zf_xiaobei", "zf_xiaoni", "zf_xiaoyi", "zm_yunxi", "zm_yunjian", "zm_yunxia", "zm_yunyang"],
}
# Settings picks which v1.0 voices the voice lists offer (D-051), saved under SHOWN_SETTING. Until then: the ones
# offered before D-051. v1.1-zh's voices are always all offered.
SHOWN_SETTING = "kokoro_voices"
SHOWN_BY_DEFAULT = {
    "en": ["af_heart", "af_bella", "af_nicole", "af_sarah", "af_sky", "am_michael", "am_fenrir", "am_puck", "am_adam",
           "bf_emma", "bf_isabella", "bm_george", "bm_fable", "bm_lewis"],
    "zh": list(V10_VOICES["zh"]),
}
LANGUAGES = list(V10_VOICES)
DEFAULT_VOICES = {"en": "af_heart", "zh": "zf_xiaoxiao"}  # when shown; else the language's first shown voice
ZH_DEFAULT_V11 = "zf_001"
DEFAULT_VOICE = DEFAULT_VOICES["en"]


_t2s = None


def to_simplified(text: str) -> str:
    """Traditional -> Simplified characters, for pronunciation only: jieba's word list is Simplified, and its word
    splits choose the reading of characters with several (行, 了). The text shown on the phone stays as printed."""
    global _t2s
    if _t2s is None:
        import opencc

        _t2s = opencc.OpenCC("t2s")
    return _t2s.convert(text)


_LANGUAGE = {"a": "en", "b": "en", "z": "zh"}
_ACCENT = {"a": "us", "b": "gb"}


def _voice(voice_id: str) -> Voice:
    """Kokoro's ids say it all: language and accent (a = American, b = British, z = Mandarin), f/m, then a name
    (af_heart, zf_xiaoxiao) or a number (v1.1-zh's zf_001)."""
    tail = voice_id[3:]
    return Voice(id=voice_id, language=_LANGUAGE[voice_id[0]], gender="female" if voice_id[1] == "f" else "male",
                 accent=_ACCENT.get(voice_id[0]), name=None if tail.isdigit() else tail.capitalize(),
                 number=int(tail) if tail.isdigit() else None,
                 traits=tuple(voice_traits.load().get(voice_id, ())))  # measured pitch and pace (D-046)


def shown_v10() -> set[str]:
    """The v1.0 voices the lists offer (D-051): the saved choice, else SHOWN_BY_DEFAULT. A language left with none
    (a hand-edited settings.json) gets its defaults back, so every language keeps a voice."""
    from .backend import read_settings
    from .build import ROOT

    saved = read_settings(ROOT).get(SHOWN_SETTING)
    saved = {v for v in saved if isinstance(v, str)} if isinstance(saved, list) else None
    shown: set[str] = set()
    for lang, ids in V10_VOICES.items():
        mine = [v for v in ids if saved is None or v in saved]
        shown.update(mine if saved is not None and mine else SHOWN_BY_DEFAULT[lang])
    return shown


def save_shown_v10(shown: set[str]) -> None:
    from .backend import save_setting
    from .build import ROOT

    save_setting(ROOT, SHOWN_SETTING, [v for ids in V10_VOICES.values() for v in ids if v in shown])


def _v10_language(voice_id: str) -> str | None:
    return next((code for code, ids in V10_VOICES.items() if voice_id in ids), None)


ZH_ASSET = "kokoro-v1.1-zh"
zh_model = ZhModel()  # one install at a time, for every KokoroBackend


def forget_voice_file(voice_id: str) -> None:
    """Delete a v1.0 voice's cached .pt (about 0.5 MB); Kokoro fetches it again the next time it reads."""
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:  # CI installs no TTS packages (D-013)
        return
    p = try_to_load_from_cache(V10_REPO, f"voices/{voice_id}.pt")
    if isinstance(p, str):  # a snapshot entry: a symlink to its blob, or (no symlinks on Windows) the file itself
        from pathlib import Path

        path = Path(p)
        blob = path.resolve()
        path.unlink(missing_ok=True)
        if blob != path:
            blob.unlink(missing_ok=True)


class KokoroBackend(Backend):
    """One Kokoro model on the GPU, with one text pipeline per voice language that shares it (D-031). Chinese voices
    of v1.1-zh load that second model on first use (D-044). synth() is locked, so a voice sample can be made between
    two sentences of a conversion."""

    id = "kokoro"
    name = "Kokoro-82M"
    sample_rate = SAMPLE_RATE

    def __init__(self, device: str | None = None):
        self.device = device
        self.models: dict = {}
        self.pipelines: dict = {}
        self.lock = threading.Lock()

    # ---- voices (no model needed)

    def languages(self) -> list[str]:
        return list(V10_VOICES)

    def voices(self, lang: str | None = None) -> list[Voice]:
        """The v1.0 voices picked in Settings (D-051), except that Chinese uses all of v1.1-zh's once it is
        installed (D-044)."""
        return [_voice(v) for v in self._ids(lang, shown_v10())]

    def all_voice_ids(self) -> list[str]:
        """Every voice, offered or not: ▶ plays one before it is ticked in Settings."""
        return self._ids(None, None)

    def _ids(self, lang: str | None, shown: set[str] | None) -> list[str]:
        ids = {code: [v for v in vs if shown is None or v in shown] for code, vs in V10_VOICES.items()}
        if zh_installed():
            ids["zh"] = list(ZH_VOICES)
        return [v for code, vs in ids.items() if lang in (None, code) for v in vs]

    def default_voice(self, lang: str) -> str:
        if lang == "zh" and zh_installed():
            return ZH_DEFAULT_V11
        ids = self.voice_ids(lang)
        return DEFAULT_VOICES[lang] if DEFAULT_VOICES[lang] in ids else ids[0]

    def voice_language(self, voice_id: str) -> str | None:  # without the list: v1.1-zh's ids too when removed
        return _LANGUAGE.get(voice_id[:1])

    def cache_key(self, voice: str, speed: float, text: str) -> str:
        return f"{voice}|{speed}|{text}"  # the key from before D-045, so existing caches stay valid

    def sample_name(self, voice: str, digest: str) -> str:
        return f"{voice}-{digest}.m4a"  # the name from before D-045, so kept samples stay valid

    # ---- assets (D-052): the optional v1.1-zh model (D-044), and which v1.0 voices the lists offer (D-051)

    def asset_groups(self) -> list[AssetGroup]:
        m = zh_model.status()
        v11 = zh_installed()  # as the voice lists see it
        model = Asset(id=ZH_ASSET, label_key="engine.kokoro.zh.name", size_bytes=ZH_SIZE,
                      facts=(Fact(key="assets.size", params={"mb": round(ZH_SIZE / 1e6)}),), installed=m["installed"],
                      installing=m["installing"], done_bytes=m["done_bytes"], total_bytes=m["total_bytes"],
                      error=m["error"], voices=tuple(ZH_VOICES))
        shown = shown_v10()
        # Chinese v1.0 voices only while v1.1-zh isn't installed: with it, Chinese books use all of its voices
        voices = tuple(Asset(id=v, language=lang, voice=_voice(v), installed=v in shown, hearable=True, voices=(v,))
                       for lang, ids in V10_VOICES.items() if not (lang == "zh" and v11) for v in ids)
        return [
            AssetGroup(id="models", kind="download", title_key="engine.kokoro.zh.title",
                       about_key="engine.kokoro.zh.about", assets=(model,),
                       status_key=None if m["installing"] or m["error"] else
                       "engine.kokoro.zh.installed" if m["installed"] else "engine.kokoro.zh.not_installed",
                       confirm_delete_key="engine.kokoro.zh.confirm_remove"),
            AssetGroup(id="voices", kind="toggle", title_key="engine.kokoro.voices.title",
                       about_key="engine.kokoro.voices.about", assets=voices,
                       status_key="engine.kokoro.voices.v11_zh" if v11 else None),
        ]

    def install_asset(self, asset_id: str) -> None:
        if asset_id == ZH_ASSET:
            zh_model.install()  # nothing happens when it is installed or installing
            return
        if _v10_language(asset_id) is None:
            raise AssetNotFound(asset_id)
        save_shown_v10(shown_v10() | {asset_id})

    def delete_asset(self, asset_id: str) -> None:
        if asset_id == ZH_ASSET:
            try:
                zh_model.remove()
            except RuntimeError as e:
                raise AssetBusy(str(e)) from None
            self.unload(ZH_REPO)  # the loaded copy leaves the GPU
            return
        lang = _v10_language(asset_id)
        if lang is None:
            raise AssetNotFound(asset_id)
        now = shown_v10()
        if asset_id not in now:
            return
        if not any(v in now for v in V10_VOICES[lang] if v != asset_id):
            raise AssetRefused("Keep at least one voice for each language")
        now.discard(asset_id)
        forget_voice_file(asset_id)
        save_shown_v10(now)

    # ---- speech

    def synth(self, text: str, voice: str, speed: float = 1.0) -> np.ndarray:
        """Return mono float32 audio at SAMPLE_RATE for one sentence."""
        with self.lock:
            return self._synth(text, voice, speed)

    def unload(self, repo: str | None = None) -> None:
        """Forget one model (and its pipelines), e.g. after v1.1-zh is removed, or all of them."""
        with self.lock:
            for r in [r for r in self.models if repo in (None, r)]:
                del self.models[r]
            for key in [k for k in self.pipelines if repo is None or k[1] == repo]:
                del self.pipelines[key]

    def _model(self, repo: str):
        if repo not in self.models:
            import torch
            from kokoro import KModel

            self.device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
            self.models[repo] = KModel(repo_id=repo).to(self.device).eval()
        return self.models[repo]

    def _english_phonemes(self, text: str) -> str:
        """Latin words inside Chinese text ('eBay') are read in English, through a pipeline that only does G2P."""
        from kokoro import KPipeline

        key = ("g2p-a", None)
        if key not in self.pipelines:
            self.pipelines[key] = KPipeline(lang_code="a", repo_id=V10_REPO, model=False)
        return next(self.pipelines[key](text)).phonemes

    def _pipeline(self, voice: str):
        from kokoro import KPipeline

        lang = voice[0] if voice[:1] in ("a", "b", "z") else "a"
        repo = repo_of(voice)
        if (lang, repo) not in self.pipelines:
            if lang == "z":
                _jieba_cache_in_project()
            pipeline = KPipeline(lang_code=lang, repo_id=repo, model=self._model(repo), device=self.device,
                                 en_callable=self._english_phonemes if lang == "z" else None)
            if lang == "z" and repo == V10_REPO:
                pipeline.g2p = _v10_zh_g2p(pipeline.g2p, self._english_phonemes)
            self.pipelines[(lang, repo)] = pipeline
        return self.pipelines[(lang, repo)]

    def _synth(self, text: str, voice: str, speed: float) -> np.ndarray:
        if self.voice_language(voice) == "zh":
            text = to_simplified(text)
        chunks = []
        # split_pattern=None: we already split into sentences; Kokoro still
        # chunks internally if the phoneme sequence is too long.
        for result in self._pipeline(voice)(text, voice=voice, speed=speed, split_pattern=None):
            audio = result.audio
            if audio is None:
                continue
            if hasattr(audio, "detach"):
                audio = audio.detach().cpu().numpy()
            chunks.append(np.asarray(audio, dtype=np.float32).reshape(-1))
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(chunks)


_LATIN_OR_NOT = re.compile(r"([A-Za-z '-]*[A-Za-z][A-Za-z '-]*)|([^A-Za-z]+)")  # misaki's own split (zh.py, v1.1)


def _v10_zh_g2p(g2p, english):
    """misaki reads Latin words inside Chinese ('eBay', 'Gamification') in English only for v1.1-zh; for v1.0 it
    passes the letters to the model as if they were phonemes. Do v1.1's split for v1.0 too: Chinese runs through
    v1.0's own G2P, Latin runs through the English one. Left as it is if misaki changes its internals."""
    from misaki import zh

    legacy, punct = getattr(zh.ZHG2P, "legacy_call", None), getattr(zh.ZHG2P, "map_punctuation", None)
    if legacy is None or punct is None:
        return g2p

    def call(text: str):
        import cn2an

        if not text.strip():
            return "", None
        text = punct(cn2an.transform(text, "an2cn"))
        parts = []
        for latin, chinese in _LATIN_OR_NOT.findall(text):
            if chinese.strip():
                parts.append(legacy(chinese.strip()))
            elif latin.strip():
                parts.append(english(latin.strip()))
        return " ".join(p for p in parts if p), None

    return call


def _jieba_cache_in_project() -> None:
    """jieba (Chinese word splitting) writes its ~9 MB dictionary cache to the system temp folder by default; keep it
    with the other model caches inside the project (D-028)."""
    import jieba

    (MODELS / "jieba").mkdir(parents=True, exist_ok=True)
    jieba.dt.tmp_dir = str(MODELS / "jieba")


ENGINE = EngineInfo("kokoro", "Kokoro-82M", KokoroBackend, order=0)
