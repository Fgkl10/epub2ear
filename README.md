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
- [Connecting a phone](#connecting-a-phone)
- [Get the APK](#get-the-apk)
- [Troubleshooting](#troubleshooting)
- [More documentation](#more-documentation)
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
| **Local, private TTS** | Kokoro-82M on an NVIDIA GPU (CPU works, slowly), or optionally Piper, which is fast on the CPU. Your books never leave your devices, unless you pick the optional Azure engine. |
| **Book cleaning with review** | Headers, footers, page numbers, footnote markers and other clutter are removed. The book is split into chapters, and you review the result before converting. |
| **Scanned PDFs** | Optional OCR for image-only or garbled PDFs: docTR for English, PaddleOCR for Chinese (you pick the scan's language on upload). |
| **Sentence-accurate read-along** | The text follows the audio sentence by sentence, on the phone and in the browser. |
| **Partial conversions** | Convert one chapter to try a voice, add more chapters later, cancel and resume. |
| **Android player** | Offline playback, background and lock-screen controls, a sleep timer (minutes or end of chapter), variable speed, text size. |
| **Works on any Android phone** | Android 8.0 or later. No Google Play services needed. |
| **English and Chinese books** | English books are read by English voices, Chinese books (Simplified or Traditional) by Mandarin voices. The language is detected from the text. Optional: about 100 better Mandarin voices (Kokoro v1.1-zh). |
| **English and Chinese interface** | The app and the web page are in English, Simplified Chinese and Traditional Chinese. |
| **Open API** | Everything the web page does goes through a documented JSON API (`/api/v1`, OpenAPI at `/docs`). |

> **Note:** books in other languages are refused. Scanned Chinese PDFs need the optional Chinese OCR (see the
> [guide](docs/guide.md#ocr-for-scanned-pdfs)) and a scan set in horizontal lines; vertical text is not supported.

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

## Requirements

| Component | Requirement |
|---|---|
| PC operating system | Windows 10/11 (the development and test platform) |
| Python | 3.10, 3.11 or 3.12 |
| ffmpeg | On `PATH` |
| GPU | NVIDIA with CUDA recommended. CPU works but is much slower |
| Disk | About 450 MB for the models (Kokoro ~313 MB, OCR ~120 MB), ~330 MB more for the optional Chinese voices, plus the audiobooks |
| Phone | Any Android phone with Android 8.0 (API 26) or later |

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
`-ExecutionPolicy Bypass` applies to this one run only. To install by hand instead, see the
[guide](docs/guide.md#manual-installation).

**Updating:** install the newest app first ([Get the APK](#get-the-apk)). Then stop the server, and run `git pull` and
the same `install.ps1` command again. To stream, or show covers from the PC, the current server needs app 0.9.0 or
newer. Older apps can still download. Reload the web page if it's open in a browser.

**Optional:** [OCR for scanned PDFs](docs/guide.md#ocr-for-scanned-pdfs),
[better Chinese voices](docs/guide.md#better-chinese-voices), [more Kokoro voices](docs/guide.md#more-kokoro-voices),
and the [Piper](docs/guide.md#piper) and [Azure](docs/guide.md#azure-ai-speech) speech engines.

## Quick start

Double-click **`start.bat`**. It starts the server and opens <http://localhost:8000> in the browser. Keep its window
open while you use epub2ear, and press Ctrl+C there to stop the server. Or start it in a terminal, with any
[options](docs/guide.md#command-line-usage):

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

## Connecting a phone

1. Start `epub2ear-server` and open <http://localhost:8000> on the PC.
2. In the [app](#get-the-apk), scan the QR code on that page. It holds the server's address and an access token. Without
   the token the API answers `401`. The PC's own browser needs no token.
3. **Firewall:** allow inbound TCP on the server's port (8000 by default) for the network the phone uses.

**The phone can't reach the PC?** Some routers isolate Wi-Fi clients ("AP isolation"). In that case, connect both
devices through a VPN such as [ZeroTier](https://www.zerotier.com/). Then open **Other addresses** on the page, pick
the VPN address (or type one and press **Show QR**), and scan again.

**Security:** the server uses plain HTTP. Anyone who can watch the network traffic can read the access token and your
books, and the token also lets them delete books. All paired devices share one token. Use the server only on a network
you trust, or through a VPN that encrypts the traffic, such as ZeroTier, and never open its port to the internet. If
you don't use a phone, start it with `--host 127.0.0.1`.

## Get the APK

Download `epub2ear-<version>.apk` from the [latest release](https://github.com/Fgkl10/epub2ear/releases/latest), copy
it to the phone and open it. Allow "Install unknown apps" for the app you opened it with. No build is needed. Every
APK is signed with the project's key, so a newer one installs over an older one and keeps your downloads and settings.

The newest build of `master`, from after the last release, is under
[Actions → APK](https://github.com/Fgkl10/epub2ear/actions/workflows/apk.yml): open the latest run and
download the artifact (a zip with the APK inside; it requires signing in to GitHub). Its version, such as
`0.8.0-3-gabc1234`, means 3 commits after 0.8.0, built from commit `abc1234`.

The guide explains [installing over USB](docs/guide.md#install-over-usb), [using the app](docs/guide.md#use) and
[background playback](docs/guide.md#background-playback). The app uses **no Google services** (QR scanning uses
ZXing), so it works on phones without Google Play.

## Troubleshooting

| Problem | What to try |
|---|---|
| The phone says it can't reach the PC | Check the firewall rule for port 8000, check that both devices are on the same network, or use a VPN address (see [Connecting a phone](#connecting-a-phone)) |
| "The PC refused this code" | The token changed (`--new-token`). Scan the QR code again |
| Playback stops with the screen off | See [Background playback](docs/guide.md#background-playback) |
| Conversion is slow | Check that PyTorch sees the GPU: `python -c "import torch; print(torch.cuda.is_available())"` |

For refused books, large uploads, scanned PDFs and errors after an update, see
[More troubleshooting](docs/guide.md#more-troubleshooting).

## More documentation

- [Guide](docs/guide.md): manual installation, optional parts, the command line, configuration, the Android app and
  languages.
- [Development](docs/development.md): project structure, tests, building the app, releases and the roadmap.
- [API](desktop/docs/api.md): the HTTP API's routes. While the server runs, its reference is at
  <http://localhost:8000/docs>.

## License

The source code is released under the [MIT License](LICENSE).

Third-party components keep their own licenses. The Kokoro-82M and Kokoro-82M-v1.1-zh models are Apache-2.0. Some Python dependencies are
**AGPL-3.0**, notably [PyMuPDF](https://pymupdf.readthedocs.io/) and [EbookLib](https://github.com/aerkalov/ebooklib).
[mobi](https://github.com/iscc/mobi) (KindleUnpack), which reads AZW3 and MOBI, is **GPL-3.0-only**. If you redistribute a bundled build, check that those terms fit your use. The optional Piper engine
(`requirements-piper.txt`) is **GPL-3.0** and not part of this project. Each Piper voice has its own license: see
its model card.
