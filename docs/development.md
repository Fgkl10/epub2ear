# Development

For developers, in English only. To use epub2ear, see the [README](../README.md) and the [guide](guide.md).

## Project structure

| Path | Contents |
|---|---|
| `desktop/core/` | Book text: parsing, chapter splitting, cleaning (no web or GPU code) |
| `desktop/ocr/` | Scanned-PDF OCR (optional: docTR for English, PaddleOCR in `.venv-ocr-zh` for Chinese) |
| `desktop/tts/` | The speech engines (Kokoro, Piper, Azure), sentence timing, the converter |
| `desktop/server/` | Backend and the JSON API under `/api/v1` |
| `desktop/web/` | The web page (HTML/JS/CSS) and its translations (`i18n/`) |
| `android/` | Android app (Kotlin, Jetpack Compose, Media3) |
| `tests/` | Python tests (pytest), including the contract tests between server and app, and the web page's tests (`tests/web/`, run with Node) |
| `docs/` | The user guide in three languages, and this page |

Each component documents its workflows, architecture, design decisions and test cases:

- Desktop: [`desktop/docs/`](../desktop/docs/) ([workflow](../desktop/docs/workflow.md) ·
  [architecture](../desktop/docs/architecture.md) · [decisions](../desktop/docs/decisions.md) ·
  [test cases](../desktop/docs/test-cases.md) · [API](../desktop/docs/api.md))
- Android: [`android/docs/`](../android/docs/) ([workflow](../android/docs/workflow.md) ·
  [architecture](../android/docs/architecture.md) · [decisions](../android/docs/decisions.md) ·
  [test cases](../android/docs/test-cases.md))

## Tests and checks

```powershell
# Python: tests (no GPU needed; a fake TTS is used). They include the web page's, which are skipped without Node
.venv\Scripts\python -m pytest tests/ -v

# Only the web page's tests (Node, no npm packages; CI uses 24.22.0)
node --test tests/web/app.test.cjs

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
`android/docs/`) in the same pull request. A change to the README or the guide is made in all three languages. The
tests compare their structure, commands, code, links and numbers, but not their wording.

## Building the app

You need JDK 21 (for example Android Studio's bundled `jbr`) and the Android SDK:

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"   # wherever Android Studio is installed
cd android
.\gradlew :app:assembleDebug        # -> app\build\outputs\apk\debug\app-debug.apk
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

Set up the phone first, as in [Install over USB](guide.md#install-over-usb). A build made without the project's key
can't install over a downloaded APK, or the other way round. Android then asks you to uninstall first, which deletes
the app's downloads and settings.

## Releasing the app

Each push to `master` that changes `android/` builds a signed APK (workflow `apk.yml`). To publish a release, tag the
commit and push the tag:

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
