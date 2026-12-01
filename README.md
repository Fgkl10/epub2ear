<div align="center">

# epub2ear

**Turn your ebooks into audiobooks on your own PC, then listen on any Android phone with the text highlighted as it is read.**

[![CI](https://github.com/Fgkl10/epub2ear/actions/workflows/ci.yml/badge.svg)](https://github.com/Fgkl10/epub2ear/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10–3.12](https://img.shields.io/badge/Python-3.10–3.12-3776AB)
![Android 8.0+](https://img.shields.io/badge/Android-8.0%2B-3DDC84)

**English** · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)

</div>

---

## Contents

- [Overview](#overview)
- [Features](#features)
- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation (PC)](#installation-pc)
- [Quick start](#quick-start)
- [Command-line usage](#command-line-usage)
- [Configuration](#configuration)
- [Connecting a phone](#connecting-a-phone)
- [Android app](#android-app)
- [Languages](#languages)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [Development](#development)
- [Roadmap](#roadmap)
- [License](#license)

## Overview

epub2ear converts EPUB, AZW3, MOBI, PDF and TXT books into audiobooks **locally**. Despite the name, it is not only for EPUB: **AZW3, MOBI, PDF and TXT work too** (Kindle books must be DRM-free; scanned PDFs with the optional OCR). It uses the
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) text-to-speech model, so no cloud service and no account
are needed. Two other engines are optional: [Piper](https://github.com/OHF-Voice/piper1-gpl), also local, and
Azure AI Speech, a cloud service that needs your own key. Each sentence is synthesized separately, so the app knows exactly when each sentence starts and ends. The
Android app uses this to **highlight the sentence being read**, and you can tap any sentence to jump to it.

A small server on the PC holds the library. You control it from a web page or from the phone. The phone downloads
books over Wi-Fi (or a VPN) and plays them offline.

## Features

| | |
|---|---|
| **Local, private TTS** | Kokoro-82M on an NVIDIA GPU (CPU works, slowly), or optionally Piper, which is fast on the CPU. Your books never leave your devices. |
| **Book cleaning with review** | Headers, footers, page numbers, footnote markers and other clutter are removed. The book is split into chapters, and you review the result before converting. |
| **Scanned PDFs** | Optional OCR for image-only or garbled PDFs: docTR for English, PaddleOCR for Chinese (you pick the scan's language on upload). |
| **Sentence-accurate read-along** | The text follows the audio sentence by sentence, on the phone and in the browser. |
| **Partial conversions** | Convert one chapter to try a voice, add more chapters later, cancel and resume. |
| **Android player** | Offline playback, background and lock-screen controls, a sleep timer (minutes or end of chapter), variable speed, text size. |
| **Works on any Android phone** | Android 8.0 or later. No Google Play services needed. |
| **English and Chinese books** | English books are read by English voices, Chinese books (Simplified or Traditional) by Mandarin voices. The language is detected from the text. Optional: about 100 better Mandarin voices (Kokoro v1.1-zh). |
| **English and Chinese interface** | The app and the web page are in English, Simplified Chinese and Traditional Chinese. |
| **Open API** | Everything the web page does goes through a documented JSON API (`/api/v1`, OpenAPI at `/docs`). |

> **Note:** books in other languages are refused. Scanned Chinese PDFs need the optional Chinese OCR (see
> [Installation](#installation-pc)) and a scan set in horizontal lines; vertical text is not supported.

## How it works

```mermaid
flowchart LR
  subgraph PC["Windows PC"]
    SRC["EPUB / AZW3 / MOBI / PDF / TXT"] --> CLEAN["Clean & split<br/>(desktop/core, desktop/ocr)"]
    CLEAN --> REVIEW["Review<br/>(web page or phone)"]
    REVIEW --> TTS["Kokoro TTS<br/>sentence by sentence<br/>(desktop/tts)"]
    TTS --> LIB[("library/<br/>chNNN.m4a + book.json")]
    LIB --> API["epub2ear-server<br/>FastAPI /api/v1"]
    API --> WEB["Web page"]
  end
  API -- "Wi-Fi or VPN<br/>(token-protected)" --> APP["Android app<br/>download · play · read along"]
```

Each converted book is a folder `library/<book_id>/` with one AAC audio file per chapter (`ch000.m4a`, `ch001.m4a`,
…) and a `book.json` manifest. The manifest lists chapters → sentences with `start_ms` / `end_ms`, so the timing
needs no forced alignment.

## Requirements

| Component | Requirement |
|---|---|
| PC operating system | Windows 10/11 (the development and test platform) |
| Python | 3.10, 3.11 or 3.12 |
| ffmpeg | On `PATH` |
| GPU | NVIDIA with CUDA recommended. CPU works but is much slower |
| Disk | About 450 MB for the models (Kokoro ~313 MB, OCR ~120 MB), ~330 MB more for the optional Chinese voices, plus the audiobooks |
| Phone | Any Android phone with Android 8.0 (API 26) or later |
| Building the app (optional; [releases](https://github.com/Fgkl10/epub2ear/releases/latest) have the APK) | JDK 21 (for example Android Studio's bundled `jbr`) and the Android SDK |

## Installation (PC)

Install Python and ffmpeg first (see [Requirements](#requirements)). Then, in PowerShell:

```powershell
git clone https://github.com/Fgkl10/epub2ear.git
cd epub2ear
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` checks the PC first and says what is missing before it changes anything. Then it installs everything
into `.venv`, in this folder: PyTorch (about 2.5 GB with an NVIDIA GPU, else the smaller CPU build) and the package
versions pinned in `constraints.txt`. `-CheckOnly` only checks, and `-Cpu` picks the CPU build.
`-ExecutionPolicy Bypass` applies to this one run only.

**Updating:** install the newest app first ([Get the APK](#get-the-apk)). Then stop the server, and run `git pull` and
the same `install.ps1` command again. App 0.8.0 and older can't stream, or show covers from the PC, with the current
server. Downloads still work. Until a newer release is out, use the `master` build from Actions. Reload the web page
if it's open in a browser.

By hand, instead of `install.ps1` (Python 3.10, 3.11 or 3.12):

```powershell
py -3.10 -m venv .venv
.venv\Scripts\pip install torch==2.6.0+cu124 --index-url https://download.pytorch.org/whl/cu124   # PyTorch with CUDA first
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .            # installs epub2ear-server, epub2ear-normalize and epub2ear-convert
```

Optional parts:

```powershell
# OCR for scanned PDFs (docTR; keeps the CUDA build of PyTorch)
.venv\Scripts\pip install -r requirements-ocr.txt

# OCR for scanned Chinese PDFs (PaddleOCR, in a venv of its own, about 4 GB).
# Easier: the PC's page, ⚙ Settings ▸ Chinese OCR ▸ Download (and Delete). By hand:
python -m venv .venv-ocr-zh
.venv-ocr-zh\Scripts\pip install -r requirements-ocr-zh.txt
```

The models download on first use into `models/` inside the project. Set `HF_HOME` / `DOCTR_CACHE_DIR` to keep them
somewhere else.

Chinese OCR runs PaddleOCR in its own venv, `.venv-ocr-zh`, because its packages clash with the main one; the
server starts it only while it reads a Chinese scan. It needs an NVIDIA GPU (CUDA 12.6 wheels) to be fast: about
1–3 s a page, against about a minute a page on the CPU. The Download in Settings picks the GPU build when it finds an
NVIDIA driver and the CPU build (`requirements-ocr-zh-cpu.txt`) otherwise. Set `EPUB2EAR_OCR_ZH_PYTHON` to use a
Python somewhere else; Settings then leaves that install alone.

**Better Chinese voices (optional).** Chinese books work out of the box with Kokoro's 8 built-in Mandarin voices.
For clearly better ones, open the web page's **⚙ Settings** (top right), find **Better Chinese voices (Kokoro v1.1-zh)** and click
**Install** (~330 MB download; it also uses more GPU memory). The Chinese voice list then shows its 100 voices.
**Remove** takes it away again.

**More Kokoro voices.** Kokoro has 28 English voices; the voice lists offer 14 of them at first. Under **⚙ Settings**
▸ **Kokoro voices**, tick the ones you want offered; ▶ plays a voice before you tick it.

**Piper (optional, local, CPU).** [Piper](https://github.com/OHF-Voice/piper1-gpl) is a second local engine. It
needs no GPU and reads a chapter in well under real time on the CPU. Install it into the same venv and restart the
server:

```powershell
.venv\Scripts\pip install -r requirements-piper.txt
```

Then open **⚙ Settings** and pick **Piper** under **Speech engine** (or start the server with `--tts piper`). A
**Piper voices** box appears below it. Download the voices you want there: about 30 English (US, UK) and Chinese
voices, each 60–120 MB. Until you have one, books can be cleaned but not converted.
To use your own Piper voices, put each `.onnx` file with its `.onnx.json` in `models/piper/`. They are listed too,
by file name.

Piper is **GPL-3.0** software. This project stays MIT because it doesn't ship Piper: you install it yourself, and
the app loads it only when Piper is picked. Each voice also has its own license, shown next to it with a link to its
model card. Some voices are for non-commercial or research use only.

**Azure AI Speech (optional, cloud, experimental: not yet tested against the real service).** To use Microsoft's neural voices instead of Kokoro, create a Speech resource
in the Azure portal and set its key and region before you start the server:

```powershell
$env:AZURE_SPEECH_KEY = "<your key>"
$env:AZURE_SPEECH_REGION = "westeurope"
epub2ear-server
```

Then pick **Azure AI Speech** under **Speech engine** in the page's **⚙ Settings** (top right) (or start with `--tts azure`). The English (US, UK)
and Chinese (Mainland, Taiwan) neural voices are offered. Note that with Azure **the book text is sent to
Microsoft** and billed per character. The free tier covers about 0.5 million characters a month, and after it the cost is about $15 per million
characters, roughly one book. Sentences already made are cached, so a cancelled conversion that resumes isn't billed twice.

## Quick start

Double-click **`start.bat`**. It starts the server and opens <http://localhost:8000> in the browser. Keep its window
open while you use epub2ear, and press Ctrl+C there to stop the server. Or start it in a terminal, with any options:

```powershell
.venv\Scripts\activate
epub2ear-server --open
```

Then follow the tabs:

1. **Clean**: upload a book. It is cleaned and split into chapters. When it's done it moves to the Convert tab. Tick
   "skip review" (and pick a voice) to have it converted right away instead.
2. **Convert**: choose the language and the voice (▶ plays a sample) and the speed, then click **Convert** next to
   the cleaned book. To check the report and the chapter text or to pick chapters first, click **Review**. Progress
   is shown live, and you can cancel and resume later.
3. **Library**: play a book in the browser with the sentence highlighting, or open it on your phone.


**⚙ Settings** at the top right holds the speech engine, saved voice samples and the optional better Chinese voices.

> **Tip:** to try a voice, convert a single chapter first.

## Command-line usage

You can clean and convert without the server:

```powershell
epub2ear-normalize path\to\book.epub                   # writes book.std.epub + book.std.report.txt
epub2ear-convert path\to\book.std.epub --voice af_heart   # Chinese book: e.g. --voice zf_xiaoxiao
epub2ear-convert path\to\book.std.epub --list-chapters # numbered chapter list
epub2ear-convert path\to\book.std.epub --chapters 1    # one chapter (also 2-4 or 1,3,5-6)
```

| Command | Main options |
|---|---|
| `epub2ear-server` | `--port` (default 8000), `--host 127.0.0.1` (only this PC can connect), `--max-upload-mb MB` (default 1024), `--open` (opens the page), `--advertise ADDRESS`, `--new-token`, `--tts BACKEND` |
| `epub2ear-normalize` | `--out`, `--ocr auto\|always\|never`, `--ocr-lang en\|zh` (the scan's language), `--ignore-language` |
| `epub2ear-convert` | `--voice`, `--speed`, `--chapters`, `--list-chapters`, `--out`, `--ignore-language`, `--tts BACKEND` |

The project used to be called Ebook Audio. The old command names (`ebook-server`, `ebook-normalize`, `ebook-convert`)
and environment variables (`EBOOK_AUDIO_DATA`, `EBOOK_AUDIO_ADVERTISE`, `EBOOK_AUDIO_TTS`) still work; when both are
set, the new variable wins. Run `install.ps1` again after updating (or `pip install -e .`) to get the new commands.

**Upgrading an older library:** if the server says that books are in an old format, run
`.venv\Scripts\python -m desktop.tts.migrate_library` in the project folder to see what would change. Then run it
again with `--apply`. It backs up each `book.json` to `backups/` in the data folder first, and doesn't change the audio.

## Configuration

| Setting | Purpose |
|---|---|
| `EPUB2EAR_DATA=<folder>` | Keep `library/`, `cache/`, `drafts/` and the pairing token outside the project folder |
| `EPUB2EAR_ADVERTISE=<address>` / `--advertise` | The address the pairing QR code shows by default |
| `EPUB2EAR_TTS=<backend>` / `--tts` | The speech engine: `kokoro` (Kokoro-82M, local), `piper` (Piper, local, optional install) or `azure` (Azure AI Speech, cloud). Without it, the engine picked in the page's **Speech engine** box is used |
| `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` | Your Azure AI Speech resource's key and region (e.g. `westeurope`). Needed only for the `azure` engine |
| `HF_HOME`, `DOCTR_CACHE_DIR` | Where the TTS and OCR models are stored |
| `EPUB2EAR_OCR_ZH_PYTHON=<python.exe>` | The Python of the Chinese OCR venv, if it isn't `.venv-ocr-zh` in the project |
| `epub2ear-server --new-token` | Make a new pairing token. This unpairs every phone |

The API reference is at <http://localhost:8000/docs> while the server runs. The full route table is in
[`desktop/docs/api.md`](desktop/docs/api.md).

## Connecting a phone

1. Start `epub2ear-server` and open <http://localhost:8000> on the PC.
2. In the app, scan the QR code on that page. It holds the server's address and an access token. Without the token
   the API answers `401`. The PC's own browser needs no token.
3. **Firewall:** allow inbound TCP on the server's port (8000 by default) for the network the phone uses.

**The phone can't reach the PC?** Some routers isolate Wi-Fi clients ("AP isolation"). In that case, connect both
devices through a VPN such as [ZeroTier](https://www.zerotier.com/). Then open **Other addresses** on the page, pick
the VPN address (or type one and press **Show QR**), and scan again.

**Security:** the server uses plain HTTP. Anyone who can watch the network traffic can read the access token and your
books, and the token also lets them delete books. All paired devices share one token. Use the server only on a network
you trust, or through a VPN that encrypts the traffic, such as ZeroTier, and never open its port to the internet. If
you don't use a phone, start it with `--host 127.0.0.1`.

## Android app

### Get the APK

Download `epub2ear-<version>.apk` from the [latest release](https://github.com/Fgkl10/epub2ear/releases/latest).
No build is needed. Every APK is signed with the project's key, so a newer one installs over an older one and keeps
your downloads and settings.

The newest build of `master`, from after the last release, is under
[Actions → APK](https://github.com/Fgkl10/epub2ear/actions/workflows/apk.yml): open the latest run and
download the artifact (a zip with the APK inside; it requires signing in to GitHub). Its version, such as
`0.8.0-3-gabc1234`, means 3 commits after 0.8.0, built from commit `abc1234`.

Or build it yourself:

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"   # wherever Android Studio is installed
cd android
.\gradlew :app:assembleDebug        # -> app\build\outputs\apk\debug\app-debug.apk
```

A build made without the project's key can't install over a downloaded APK, or the other way round. Android then
asks you to uninstall first, which deletes the app's downloads and settings.

### Install

Install the APK on your phone either way:

- **Copy the APK** to the phone and open it. Allow "Install unknown apps" for the app you opened it with.
- **Over USB with adb:** enable *Developer options* (Settings → About phone → tap **Build number** 7 times), turn on
  **USB debugging**, connect the cable, then:
  ```powershell
  adb install -r app\build\outputs\apk\debug\app-debug.apk
  ```

<details>
<summary>Vendor notes for installing over USB</summary>

| Vendor | Notes |
|---|---|
| Xiaomi / Redmi / POCO (HyperOS, MIUI) | Developer options: tap **OS version** (MIUI: **MIUI version**) 7 times under *About phone* / *All specs*. Also turn on **Install via USB** (needs a Mi account) and tap **Install** on the phone's prompt within 10 seconds |
| OPPO / OnePlus / realme (ColorOS) | Turn off **Permission monitoring** in Developer options if the install is blocked |
| vivo / iQOO (OriginOS) | Turn on **Install via USB** in Developer options |
| Huawei / Honor | Allow **"Allow ADB debugging in charge only mode"** if the phone doesn't show up |

</details>

### Use

- **Library:** books on the PC can be streamed or downloaded. Downloaded books play offline.
- **Convert:** everything the web page does. Add a book (`.epub`, `.azw3`, `.mobi`, `.pdf`, `.txt`, or an already-cleaned `.std.epub`),
  review the cleaning report and chapters, pick voice, speed and chapters, convert, follow the progress, cancel or
  discard. You can also send books to the app with **Open with** or **Share** from a file manager, chat app or browser.
- **Player:** shows the chapter text with the current sentence highlighted. Tap a sentence to play from it. There are
  previous/next sentence buttons, text size, a cover view and a **sleep timer** (15–60 minutes, any number of
  minutes, or the end of the chapter, with a 10-second fade-out). The screen stays on while the text is shown.

### Background playback

Android, and many vendor skins even more, may stop apps in the background to save battery. If playback stops when the
screen is off, exempt the app from battery optimization. The app's **Settings** screen shows the steps for your phone's
maker and has a button to open the app's system settings.

| Vendor | What to change |
|---|---|
| Xiaomi / Redmi / POCO (HyperOS, MIUI) | Battery saver → **No restrictions**; **Autostart** on; lock the app in Recents |
| Huawei / Honor (HarmonyOS, EMUI, MagicOS) | App launch → turn off *Manage automatically*, allow background activity |
| Samsung (One UI) | Battery → **Unrestricted**; keep the app out of *Sleeping apps* / *Deep sleeping apps* |
| OPPO / OnePlus / realme | Battery usage → allow background activity and auto launch |
| vivo / iQOO | Background power consumption → **Allow**; Autostart on |
| Pixel and stock Android | Battery → **Unrestricted** |

See [dontkillmyapp.com](https://dontkillmyapp.com/) for other devices.

The app uses **no Google services** (QR scanning uses ZXing), so it works on phones without Google Play.

## Languages

| | English | 简体中文 | 繁體中文 |
|---|:---:|:---:|:---:|
| Android app | ✓ | ✓ | ✓ |
| Web page | ✓ | ✓ | ✓ |
| Documentation (README) | ✓ | ✓ | ✓ |
| Speech (voices) | ✓ | ✓ (Mandarin) | ✓ (Mandarin) |

- **Android:** the app follows the phone's language. To use another language, open the app's **Settings →
  Language**. This also works on phones like Xiaomi's that hide the system's per-app language screen. It has been
  tested on Android 14; on Android 8–12 it is untested, and there the download notification may stay in the
  phone's language.
- **Web page:** follows the browser's language. Use the language dropdown at the top (English / 简体中文 / 繁體中文) to switch. The browser
  remembers the choice.
- **Books:** English and Chinese, detected from the text. Traditional Chinese books are read in Mandarin, and the
  text on screen stays Traditional. A voice in the wrong language for a book is swapped for that language's default
  voice.
- **Voice names:** the page and the app describe each voice in their own language, e.g. "Nicole · American woman,
  deep, calm (af_nicole)". "Deep/bright" and "calm/lively" were measured from each voice's pitch and pace, compared
  with the other voices of the same model, language and gender; voices in the middle get no word.
- Messages that come from the PC (error details, cleaning-report entries) are still in English.

## Troubleshooting

| Problem | What to try |
|---|---|
| The phone says it can't reach the PC | Check the firewall rule for port 8000, check that both devices are on the same network, or use a VPN address (see [Connecting a phone](#connecting-a-phone)) |
| "The PC refused this code" | The token changed (`--new-token`). Scan the QR code again |
| A book is refused as "not English or Chinese" | Only English and Chinese voices exist. If the book really is in one of them, use `--ignore-language` on the command line |
| "The upload is too large" | Start the server with a higher limit, e.g. `--max-upload-mb 2048` |
| Playback stops with the screen off | See [Background playback](#background-playback) |
| An AZW3 or MOBI book is refused | Books protected by DRM, KFX books and Print Replica books aren't supported |
| "No module named 'mobi'" after an update | Stop the server and run `install.ps1` again (or `.venv\Scripts\pip install -r requirements.txt`) |
| A scanned PDF has no text | Install `requirements-ocr.txt` and choose OCR **Always** |
| A scanned Chinese book is refused or garbled | Choose **Chinese** as the scan language, and install the Chinese OCR (⚙ Settings ▸ Chinese OCR ▸ Download) |
| Conversion is slow | Check that PyTorch sees the GPU: `python -c "import torch; print(torch.cuda.is_available())"` |

## Project structure

| Path | Contents |
|---|---|
| `desktop/core/` | Book text: parsing, chapter splitting, cleaning (no web or GPU code) |
| `desktop/ocr/` | Scanned-PDF OCR (optional: docTR for English, PaddleOCR in `.venv-ocr-zh` for Chinese) |
| `desktop/tts/` | The speech engines (Kokoro, Piper, Azure), sentence timing, the converter |
| `desktop/server/` | Backend and the JSON API under `/api/v1` |
| `desktop/web/` | The web page (HTML/JS/CSS) and its translations (`i18n/`) |
| `android/` | Android app (Kotlin, Jetpack Compose, Media3) |
| `tests/` | Python tests (pytest), including the contract tests between server and app |

Each component documents its workflows, architecture, design decisions and test cases:

- Desktop: [`desktop/docs/`](desktop/docs/) ([workflow](desktop/docs/workflow.md) ·
  [architecture](desktop/docs/architecture.md) · [decisions](desktop/docs/decisions.md) ·
  [test cases](desktop/docs/test-cases.md))
- Android: [`android/docs/`](android/docs/) ([workflow](android/docs/workflow.md) ·
  [architecture](android/docs/architecture.md) · [decisions](android/docs/decisions.md) ·
  [test cases](android/docs/test-cases.md))

## Development

```powershell
# Python: tests (no GPU needed; a fake TTS is used)
.venv\Scripts\python -m pytest tests/ -v

# Python: convert one made-up chapter with the real Kokoro (needs a GPU, or --cpu; --lang zh for Chinese)
.venv\Scripts\python -m tests.smoke

# Python: lint and types
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m mypy

# Android: unit tests, lint, debug APK
cd android
.\gradlew :app:testDebugUnitTest :app:lintDebug :app:assembleDebug
```

CI (GitHub Actions) runs all of these on every pull request, except the real Kokoro conversion. Work happens in one branch and one pull request per milestone.
A change to a flow, a module boundary, a data format or a design choice updates the component docs (`desktop/docs/`,
`android/docs/`) in the same pull request.

**Releasing the app:** each push to `master` that changes `android/` builds a signed APK (workflow `apk.yml`). To
publish a release, tag the commit and push the tag:

```powershell
git tag v0.5.0
git push origin v0.5.0      # -> a GitHub Release with epub2ear-0.5.0.apk
```

## Roadmap

- [x] M1 TTS proof of concept · M2 converter CLI · M3 server and web UI
- [x] M4a Android player (pairing, downloads, background playback) · M4b manage conversions from the phone
- [x] M5 read-along on the phone, sleep timer, web reader controls
- [x] M6a interface in Simplified and Traditional Chinese; support for all Android phones
- [x] M7 Chinese voices: convert Chinese books (Simplified and Traditional), optional Kokoro v1.1-zh voices
- [x] M8 speech engines behind one interface (Kokoro the first), voice names from measured pitch and pace
- [x] M9 Azure AI Speech as an optional cloud speech engine
- [x] M10 Simpler web flow: cleaned books go straight to Convert; Settings as a pop-up
- [x] M11 Piper as an optional local speech engine, with voice downloads in Settings
- [x] M12 Android app follows the web flow: cleaned books wait under Ready to convert, the voice is picked on Convert, the PC's speech engine in Settings
- [x] M13 Chinese scanned PDFs: Chinese OCR (PaddleOCR), with the scan's language picked on upload
- [ ] Further polish

## License

The source code is released under the [MIT License](LICENSE).

Third-party components keep their own licenses. The Kokoro-82M and Kokoro-82M-v1.1-zh models are Apache-2.0. Some Python dependencies are
**AGPL-3.0**, notably [PyMuPDF](https://pymupdf.readthedocs.io/) and [EbookLib](https://github.com/aerkalov/ebooklib).
[mobi](https://github.com/iscc/mobi) (KindleUnpack), which reads AZW3 and MOBI, is **GPL-3.0-only**. If you redistribute a bundled build, check that those terms fit your use. The optional Piper engine
(`requirements-piper.txt`) is **GPL-3.0** and not part of this project. Each Piper voice has its own license: see
its model card.
