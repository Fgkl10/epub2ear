# epub2ear guide

**English** · [简体中文](guide.zh-CN.md) · [繁體中文](guide.zh-TW.md)

This guide has the details that the [README](../README.md) leaves out. Start there to install epub2ear, convert a
first book and connect a phone.

## Contents

- [Manual installation](#manual-installation)
- [Optional parts](#optional-parts)
- [Command-line usage](#command-line-usage)
- [Configuration](#configuration)
- [Android app](#android-app)
- [Languages](#languages)
- [More troubleshooting](#more-troubleshooting)

## Manual installation

`install.ps1` does this for you (see [Installation](../README.md#installation-pc)). By hand, in the project folder,
with Python 3.10, 3.11 or 3.12:

```powershell
py -3.10 -m venv .venv
.venv\Scripts\pip install torch==2.6.0+cu124 --index-url https://download.pytorch.org/whl/cu124   # PyTorch with CUDA first
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .            # installs epub2ear-server, epub2ear-normalize and epub2ear-convert
```

The models download on first use into `models/` inside the project. Set `HF_HOME` / `DOCTR_CACHE_DIR` to keep them
somewhere else.

## Optional parts

### OCR for scanned PDFs

```powershell
# OCR for scanned PDFs (docTR; keeps the CUDA build of PyTorch)
.venv\Scripts\pip install -r requirements-ocr.txt

# OCR for scanned Chinese PDFs (PaddleOCR, in a venv of its own, about 4 GB).
# Easier: the PC's page, ⚙ Settings ▸ Chinese OCR ▸ Download (and Delete). By hand:
python -m venv .venv-ocr-zh
.venv-ocr-zh\Scripts\pip install -r requirements-ocr-zh.txt
```

Chinese OCR runs PaddleOCR in its own venv, `.venv-ocr-zh`, because its packages clash with the main one; the
server starts it only while it reads a Chinese scan. It needs an NVIDIA GPU (CUDA 12.6 wheels) to be fast: about
1–3 s a page, against about a minute a page on the CPU. The Download in Settings picks the GPU build when it finds an
NVIDIA driver and the CPU build (`requirements-ocr-zh-cpu.txt`) otherwise. Set `EPUB2EAR_OCR_ZH_PYTHON` to use a
Python somewhere else; Settings then leaves that install alone.

### Better Chinese voices

Chinese books work out of the box with Kokoro's 8 built-in Mandarin voices.
For clearly better ones, open the web page's **⚙ Settings** (top right), find **Better Chinese voices (Kokoro v1.1-zh)** and click
**Install** (~330 MB download; it also uses more GPU memory). The Chinese voice list then shows its 100 voices.
**Remove** takes it away again.

### More Kokoro voices

Kokoro has 28 English voices; the voice lists offer 14 of them at first. Under **⚙ Settings**
▸ **Kokoro voices**, tick the ones you want offered; ▶ plays a voice before you tick it.

### Piper

[Piper](https://github.com/OHF-Voice/piper1-gpl) is a second local engine. It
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

### Azure AI Speech

**Experimental: not yet tested against the real service.** To use Microsoft's neural voices, from the cloud, instead of Kokoro, create a Speech resource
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

Each converted book is a folder `library/<book_id>/` with one AAC audio file per chapter (`ch000.m4a`, `ch001.m4a`,
…) and a `book.json` manifest. The manifest lists chapters → sentences with `start_ms` / `end_ms`, so the timing
needs no forced alignment.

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

## Android app

To download and install the app, see [Get the APK](../README.md#get-the-apk).

### Install over USB

Instead of copying the APK to the phone, you can install it with adb. Enable *Developer options* (Settings → About
phone → tap **Build number** 7 times), turn on **USB debugging**, connect the cable, then run this with the path of
the APK you downloaded:

```powershell
adb install -r path\to\epub2ear.apk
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
- **Conversion notices:** the app shows a conversion's progress as a notification, then says when it has finished or
  failed. **Download** on the "finished" notice gets just the chapters that were converted. (If the whole book was
  converted, or the PC runs an older version, it gets every chapter that is missing or changed on the phone.) The app
  follows conversions you start in it, and others it sees while the **Convert** screen is open. Allow notifications
  for the app. The phone may delay the notice or the download, or stop the checks, for example to save battery (see
  below). Opening the app can start them again. If the PC's server restarts during a conversion, there is no notice.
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

## Languages

| | English | 简体中文 | 繁體中文 |
|---|:---:|:---:|:---:|
| Android app | ✓ | ✓ | ✓ |
| Web page | ✓ | ✓ | ✓ |
| README and this guide | ✓ | ✓ | ✓ |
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

## More troubleshooting

For connection, playback and speed problems, see the README's [Troubleshooting](../README.md#troubleshooting).

| Problem | What to try |
|---|---|
| The PC goes to sleep during a conversion | On Windows, the server keeps the PC awake while it cleans or converts, and for 30 minutes after the last conversion so that a phone can download it (the screen can still turn off). A longer download doesn't extend this. Keep the PC plugged in, because on battery Windows may still put it to sleep. Closing the lid or choosing Sleep can also stop the work, and the command-line tools don't keep the PC awake |
| A book is refused as "not English or Chinese" | Only English and Chinese voices exist. If the book really is in one of them, use `--ignore-language` on the command line |
| "The upload is too large" | Start the server with a higher limit, e.g. `--max-upload-mb 2048` |
| An AZW3 or MOBI book is refused | Books protected by DRM, KFX books and Print Replica books aren't supported |
| `epub2ear-normalize` stops with "cannot import name 'main'" after an update | Run `install.ps1` again (or `.venv\Scripts\pip install -e .`) |
| "No module named 'mobi'" after an update | Stop the server and run `install.ps1` again (or `.venv\Scripts\pip install -r requirements.txt`) |
| A scanned PDF has no text | Install `requirements-ocr.txt` and choose OCR **Always** |
| A scanned Chinese book is refused or garbled | Choose **Chinese** as the scan language, and install the Chinese OCR (⚙ Settings ▸ Chinese OCR ▸ Download) |
