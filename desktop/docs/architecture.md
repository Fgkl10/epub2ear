# Desktop component: architecture

The desktop component converts an ebook into a sentence-timestamped audiobook and serves the
library over the LAN. It is a Python package (`desktop/`) split into five parts (D-033), in one project with one
venv:

| Package | Contents | May import |
|---|---|---|
| `desktop/core/` | Book text: parsing, chapter splitting, sentence segmentation, cleaning, language check. No web, GPU, TTS or OCR code | nothing else: `normalize()` is given the function that reads scanned PDFs (D-079) |
| `desktop/ocr/` | Scanned-PDF OCR: detection, page rendering, docTR (English) or PaddleOCR in its own venv (Chinese, D-054), rebuilding chapters from OCR lines, word check, and the `epub2ear-normalize` command | `core` |
| `desktop/tts/` | Kokoro speech and the converter that times every sentence and writes the library | `core` |
| `desktop/server/` | Backend service, JSON API v1, the FastAPI app | `core`, `ocr`, `tts` |
| `desktop/web/` | The page: `index.html`, `app.js`, `app.css`, translations `i18n/*.json` (static files, no Python) | `/api/v1` over HTTP only |

Nothing imports `server` or `web`. `desktop/__init__.py` only sets the model cache folders and `PROJECT`.
`tests/test_layers.py` enforces these rules.

`install.ps1` makes or updates `.venv`, and `start.bat` starts the server in it and opens the page (D-064, workflow
4d).

Three commands, installed into the venv once with `pip install -e .` (`pyproject.toml`), which `install.ps1` runs:

- `epub2ear-normalize <file> [--ocr auto|always|never]` (`desktop.ocr.clean:main`): cleans any EPUB/AZW3/MOBI/PDF/TXT into
  `<name>.std.epub` plus `<name>.std.report.txt` for manual review (D-019). `--ignore-language` skips the language
  check (English or Chinese, D-042).
- `epub2ear-convert <file.std.epub>` (`desktop.tts.build:main`): the command-line converter.
  - It only converts cleaned files, and refuses anything else with the `epub2ear-normalize` command to run.
  - `--list-chapters` prints numbered chapters, and `--ignore-language` skips the language check (D-018); the book is
    then read in the voice's language.
  - A voice that doesn't speak the book's language gives way to that language's default voice (D-043).
  - `--chapters 3` / `2-4` / `1,3,5-6` converts only those chapters (1-based, after front matter is skipped) into
    `library/<book_id>-ch<spec>/`. That is a separate folder, so test conversions never touch the full book.
- `epub2ear-server [--port 8000] [--host 127.0.0.1] [--open]` (`desktop.server.app:main`, also `python -m desktop.server`): one process with three
  layers (D-032):
  - the backend: one module per job (`speech`, `jobs`, `drafts`, `library`, `samples`, `assets`), made and connected
    by `AppContext` (`server/context.py`, D-056);
  - its JSON API under `/api/v1` (`server/api.py`);
  - the web page (`desktop/web/`), which only calls that API.

  Interactive API docs are at `/docs`, and the contract is at `/openapi.json`. `EPUB2EAR_DATA=<folder>` moves
  `library/`, `cache/` and `drafts/` out of the project, for example for a second test server.

## Module diagram

```mermaid
flowchart LR
    subgraph server ["desktop/server (D-032)"]
        SRV["app.py<br/>create_app(ctx), /static, mDNS<br/>(epub2ear-server)"]
        API["api.py<br/>/api/v1 routes + schemas"]
        SVC["context.py AppContext (D-056)<br/>speech, jobs, drafts, library,<br/>samples, assets (no HTTP, see below)"]
        AUTH["auth.py<br/>pairing token (D-037)"]
        NET["network.py<br/>PC addresses, QR codes"]
    end
    SRV --> API --> SVC
    API -- "every /api/v1 route" --> AUTH
    API -- "/info, /qr" --> NET
    SRV --> NET
    TOKEN[("server-token")]
    AUTH --> TOKEN

    subgraph core ["desktop/core"]
        PARSE["parse.py<br/>load_book()"]
        KINDLE["kindle.py<br/>AZW3 / MOBI → temporary EPUB<br/>(mobi package, D-061)"]
        SEG["segment.py<br/>split_text()"]
        NORM["normalize.py<br/>clean → .std.epub"]
        LANG["language.py<br/>check_language() → en / zh"]
    end

    subgraph tts ["desktop/tts"]
        BUILD["build.py<br/>build_book()<br/>(epub2ear-convert)"]
        BACKEND["backend.py<br/>Backend (an AssetOwner),<br/>engines() finds each ENGINE,<br/>which backend (D-045, D-052)"]
        TTS["kokoro.py<br/>KokoroBackend, voices by language"]
        MODELS["models.py<br/>optional Kokoro v1.1-zh<br/>(D-044)"]
        TRAITS[("voice_traits.json<br/>measured pitch and pace<br/>(D-046)")]
    end
    BACKEND -- "create()" --> TTS
    BACKEND -- "create()" --> AZ["azure.py<br/>AzureBackend (D-048)"]
    AZ -- "HTTPS REST, key from env" --> AZURE[["Azure AI Speech<br/>(cloud, optional)"]]
    BACKEND -- "create()" --> PIPER["piper.py<br/>PiperBackend, CPU (D-050)"]
    PIPER --> PVOICES["piper_voices.py<br/>catalog, downloads,<br/>own voices"]
    PIPER -- "optional install" --> PIPERLIB[["piper-tts<br/>(GPL-3.0, onnxruntime)"]]
    TTS --> MODELS
    TTS --> TRAITS
    SVC -- "/settings/tts<br/>/engines/{id}/assets" --> BACKEND
    SVC -- "/engines/{id}/assets<br/>(OCR owners)" --> OCRASSETS
    CLI["epub2ear-convert CLI"] --> BUILD
    CACHE[("cache/&lt;book_id&gt;/<br/>*.npy")]
    FFMPEG[["ffmpeg<br/>(external)"]]

    subgraph ocr ["desktop/ocr (optional docTR / PaddleOCR)"]
        CLEAN["clean.py<br/>(epub2ear-normalize)"]
        SCAN["scanned.py<br/>read_scan(),<br/>rebuild chapters from OCR"]
        SCANZH["scanned_zh.py<br/>Chinese rebuild (D-054)"]
        OCRM["engine.py<br/>scan detection, gutter split,<br/>docTR, ChineseEngine"]
        WORDS["words.py<br/>English word list<br/>(Kokoro's misaki dictionary)"]
        OCRASSETS["assets.py OWNERS → zh_install.py<br/>Chinese OCR in Settings (D-055, D-056)"]
    end
    PADDLE["paddle_worker.py in .venv-ocr-zh<br/>PaddleOCR PP-OCRv5<br/>(child process, JSON lines)"]

    LIB[("library/&lt;book_id&gt;/<br/>book.json, chNNN.m4a, cover")]
    UP[("drafts/&lt;id&gt;/<br/>upload, book.std.epub,<br/>report.json, draft.json")]
    UI["desktop/web: index.html + app.js + app.css<br/>web UI + player (display only)"]
    PHONE["Phone / browser<br/>(Android app, android/)"]
    MDNS["zeroconf<br/>_epub2ear._tcp"]

    CLEAN --> NORM
    NORM -. "PDF: the read_scan it was given<br/>(D-079)" .-> SCAN --> OCRM
    SCAN -- "ocr_lang zh" --> SCANZH
    OCRM -- "stdin/stdout" --> PADDLE
    NORM --> LANG
    BUILD --> LANG
    SCAN --> WORDS
    REVIEW(["you: review .std.epub<br/>(CLI: in a reader / Sigil,<br/>web: review page)"])
    NORM --> REVIEW --> CLI
    SVC -- "Drafts clean worker" --> NORM
    NORM --> PARSE
    NORM -- "Kindle file<br/>(lazy import)" --> KINDLE
    PARSE -- "Kindle file<br/>(lazy import)" --> KINDLE
    CLI --> BUILD
    REVIEW -- "Approve" --> API
    SVC -- "Jobs convert worker<br/>(approved .std.epub)" --> BUILD
    SVC --> UP
    BUILD --> PARSE
    BUILD --> SEG
    BUILD --> CACHE
    CACHE -. miss .-> TTS
    BUILD --> FFMPEG --> LIB
    BUILD --> LIB
    SVC -- "reads" --> LIB
    SRV -- "serves / and /static<br/>from desktop/web" --> UI
    UI -- "JSON /api/v1/*" --> API
    PHONE -- "JSON /api/v1/* + token<br/>(from the QR code)" --> API
    SRV --> MDNS
    MDNS -. discovery .-> PHONE
```

Inside the backend (D-056), an arrow means "is given to it when the context is made". A dotted arrow is a function
passed in, so the module asks a question or hears of a change without knowing who is at the other end:

```mermaid
flowchart LR
    PATHS["DataPaths<br/>(desktop/paths.py)"] --> ALL["every module below<br/>and TokenStore"]
    SPEECH["speech.py"] --> JOBS["jobs.py"] --> DRAFTS["drafts.py"]
    SPEECH --> DRAFTS
    SPEECH --> SAMPLES["samples.py"]
    SPEECH --> ASSETS["assets.py"]
    LIBRARY["library.py"] --> DRAFTS
    POWER["power.py<br/>keep_awake()"] --> WORKER["worker.py<br/>queue + daemon thread"] --> JOBS
    WORKER --> DRAFTS
    JOBS -. "busy()" .-> SPEECH
    JOBS -. "busy_books()" .-> LIBRARY
    JOBS -. "busy_voices()" .-> ASSETS
    DRAFTS -. "busy_scans()" .-> ASSETS
    JOBS -. "job changed (listener)" .-> DRAFTS
```

## Modules

| Module | Responsibility | Key API |
|---|---|---|
| `paths.py` | Where the data folders are (D-056). Only the entry points call `from_env()` (`EPUB2EAR_DATA`, else the project); everything else is given a `DataPaths`. At the `desktop` root, so every package may import it; it imports none (LAY-02). | `DataPaths(root)` (`library`, `drafts`, `cache`, `samples`), `DataPaths.from_env()` |
| `core/assets.py` | The asset types every owner shares (D-052, D-056). `tts` and `ocr` can't import each other, so they are in `core`. | `AssetOwner`, `AssetGroup`, `Asset`, `Fact`, `Voice`, `AssetNotFound`/`AssetRefused`/`AssetBusy` |
| `core/background.py` | What `ZhModel`, `PiperVoices` and `ZhOcr` share (D-056): the lock, the item being installed, an error per item, the thread, and refusing a second install or a delete of the item being installed. Each keeps its own progress, "installed" check and file deletion. | `BackgroundInstall` (`start()`, `deleting()`, `item`, `errors`, `lock`), `InstallBusy` |
| `core/files.py` | Reads or replaces a file that another thread may be using (D-058, D-059). | `read_text(path)`, `replace_file(tmp, target)` |
| `core/kindle.py` | Unpacks AZW3 and MOBI into a temporary EPUB (D-061). Uses the KF8 book when there is one, else rebuilds MOBI6 as an EPUB with one document per page break, and nests the sections of a flat TOC under their chapters. Refuses DRM, Print Replica and damaged files with `ValueError`. Imported only for a Kindle file, and it imports `mobi` only to unpack one. | `as_epub(path)` (context manager), `mobi6_to_epub(folder, out)`, `section_flags(entries, sizes)` |
| `core/parse.py` | Read EPUB / AZW3 / MOBI (through `kindle.py`) / PDF / TXT (`.md` too) into a uniform `Book` of `Chapter`s (D-005). Skips EPUB front matter (D-016), removes footnote paragraphs (D-027) and note-reference markers (D-026), and extracts the cover. A TXT file that isn't UTF-8 is read as GB18030, Big5 or cp1252, by how many of its Chinese characters are common (D-071). | `load_book(path, unpacked=None) -> Book`, `KINDLE_TYPES`; shared with `normalize.py`: `clean_body(html)`, `read_epub(path)` (always closes the file, D-061) |
| `core/segment.py` | Split chapter text into paragraphs of sentences: pysbd for English, a rule of its own for Chinese (after 。！？ with their closing quotes, D-042). Splits sentences over 350 chars (Chinese: 120) at soft breaks. Attaches punctuation-only fragments to the previous sentence. | `split_text(text, lang="en") -> list[list[str]]` |
| `core/normalize.py` | Cleans a book into a standard EPUB (D-019): one XHTML file per chapter, with title, author, language, cover and the markers `ebook-audio:normalized` + `ebook-audio:source-sha1`. EPUBs, and AZW3 and MOBI unpacked into one (D-061), are cut at confirmed headings (D-020, D-024, D-025; flow in `workflow.md` section 0), text PDFs and TXT are repackaged, and scanned PDFs go to `ocr/scanned.py` (imported only when a PDF is read, D-030, D-033), read with the OCR language the user picked (D-054). Writes the review report. | `normalize(source, out, ignore_language, progress, ocr, ocr_lang) -> (path, Report)`, `OCR_MODES`, `OCR_LANGS` |
| `ocr/engine.py` | Detects scanned PDFs (nearly every page one full-page image, or a page with no text and an image covering half of it, D-054), renders pages at 200 dpi, splits two-page scans at the gutter, and runs the OCR engine on each book page: docTR for English, `ChineseEngine` for Chinese. docTR is optional (`requirements-ocr.txt`) and imported only here, so CI and text books never need it; a missing install raises `ValueError` with the install command. Frees the GPU after OCR. `ChineseEngine` starts `paddle_worker.py` with `.venv-ocr-zh`'s Python (`EPUB2EAR_OCR_ZH_PYTHON` overrides it) and returns one `Word` per line, lines below confidence 0.5 dropped. | `is_scanned(path)`, `split_spread(img)`, `ocr_pdf(path, progress, lang) -> (pages, cover)`, `make_engine(lang)` (tests replace it), `zh_python()` |
| `ocr/zh_install.py` | Installs and removes the Chinese OCR from Settings (D-055): `zh_ocr` keeps the state; `install()` runs venv → pip (GPU build when `nvidia-smi` runs, else CPU; cache and temp in `models/pip-cache`, up to 3 tries) → model warm-up in a thread; `remove()` deletes the venv, models and cache, refused while installing or while `engine.zh_workers()` > 0. A venv set by `EPUB2EAR_OCR_ZH_PYTHON` is read-only. | `zh_ocr.status() / install() / remove()`, `gpu_found()` |
| `ocr/assets.py` | The OCR engines as asset owners (D-056): turns `zh_ocr.status()` into one row. Not TTS engines, so they are never in `/settings/tts`. | `OWNERS` (id → owner), `ZhOcrAssets` (`id`, `scan_languages`) |
| `ocr/paddle_worker.py` | A standalone script run by `.venv-ocr-zh`'s Python, never imported by the main venv. Loads PaddleOCR PP-OCRv5 (GPU when available, `enable_mkldnn=False`), then reads JSON lines on stdin: `{"image": "<path>.npy"}` → `{"lines": [{"text", "box" (0..1), "conf"}]}`, `{"quit": true}`. Its first line is `{"ready": true, "device": …}`; anything else it prints goes to stderr. | stdin/stdout JSON lines |
| `ocr/scanned.py` | Pure functions that turn OCR lines (`Line` of `Word`s with boxes) into chapters: page cleanup, paragraphs, word fixes (D-023), chapter cuts and quiz answer placement (D-022). Steps in `workflow.md` section 0b. Returns notes for the report. | `rebuild(pages, lex) -> ScanResult`, `paragraphs(pages, lex, fixes)`, `load_scanned_pdf(path, progress, lang) -> (Book, ScanResult)` |
| `ocr/scanned_zh.py` | The Chinese rebuild (D-054): rows merged, running headers and page numbers, notes and note marks, headings confirmed by running headers, the 目录 page or 第N章 labels, paragraphs, pull quotes. Steps in `workflow.md` section 0c. Pure functions, tested with synthetic OCR lines. | `rebuild_zh(pages) -> ScanResult`, `merge_rows`, `strip_margins`, `drop_notes`, `find_headings` |
| `ocr/words.py` | A yes/no English word check for the OCR fixes: the pronunciation dictionary shipped with Kokoro's G2P (misaki, ~216,000 entries) plus simple inflections ('berries', 'makes'), possessives and hyphenated compounds. Never suggests a replacement. Empty when misaki is not installed (CI), which turns the dictionary fixes off. | `load_lexicon() -> Lexicon`, `Lexicon.knows(word)` |
| `core/language.py` | Tells a book's language from its text: Chinese when most letters are Chinese characters, English by the share of English function words (D-018, D-042). Refuses anything else. Metadata is only a hint. Called by `normalize` and by `build_book` before TTS loads. Holds `SUPPORTED_LANGUAGES` (moved from the TTS module, so core imports nothing else, D-033). | `check_language(book) -> "en" \| "zh"`, `detect_language(book)`, `english_score`, `chinese_share`, `SUPPORTED_LANGUAGES` |
| `tts/backend.py` | The TTS backend interface (D-045): what every engine offers, and which engine to use (`--tts` > `EPUB2EAR_TTS` > `settings.json` > `kokoro`). Engines are found, not listed (D-052): `engines()` imports each module of the package once and keeps every module-level `ENGINE` (`EngineInfo`). Engine modules import nothing heavy at load (LAY-03). The optional asset interface covers what an engine lets the user download, delete or tick in Settings; the server and page show it generically. Engine-specific texts are i18n keys. | `Backend` (`languages()`, `voices(lang)`, `default_voice(lang)`, `synth(text, voice, speed)`, `sample_rate`, `unload()`, `cache_key()`, `sample_name()`, `no_voices_message()`, `asset_groups()`, `install_asset(id)`, `delete_asset(id)`, `voice_ids()`, `voice_for(voice, lang)`, `voice_language(voice)`), `Backend(paths)`, `EngineInfo`, `engines()`, `unavailable(name)`, `create(name, paths)`, `chosen(root, cli)`, `save_setting()` |
| `tts/kokoro.py` | The Kokoro-82M backend. One model on the GPU with one text pipeline per voice language (a/b/z) sharing it; `synth` is locked so a voice sample can run between two sentences of a conversion (D-031). Voices are grouped by language (D-043) and described from their ids plus measured traits (D-046). Of v1.0's 28 English and 8 Chinese voices, it offers those ticked in Settings (`settings.json` `kokoro_voices`, else `SHOWN_BY_DEFAULT`, D-051); `all_voice_ids()` lists all of them for ▶ samples. Chinese text goes through OpenCC `t2s` for pronunciation, and Latin words in it through an English G2P. With v1.1-zh installed, its voices use a second model, loaded on first use (D-044). One call per sentence, mono float32 at 24 kHz. Uses CUDA when available. Its cache key is the pre-D-045 `voice\|speed\|text`, and its sample files keep their pre-D-045 names. Its assets (D-052) are two groups: `models` (download), which is the v1.1-zh model with its `zh_model` installer kept in this module, and `voices` (toggle), the v1.0 voice ticks. | `ENGINE`, `KokoroBackend(paths, device=None)`, the `Backend` methods, `unload(repo=None)`, `zh_model`, `ZH_ASSET`, `V10_VOICES`, `SHOWN_BY_DEFAULT`, `shown_v10(paths)`, `save_shown_v10(paths, shown)`, `forget_voice_file()`, `SAMPLE_RATE` |
| `tts/azure.py` | The Azure AI Speech backend (D-048), opt-in: usable only with `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION` in the environment. Standard library only (`urllib`), no SDK. Fetches the voice list once (kept 7 days in `<data>/cache/azure-voices-<region>.json`) and offers the Neural voices of en-US, en-GB, zh-CN and zh-TW. One POST of SSML per sentence, 24 kHz 16-bit PCM, retries on 429/5xx, fails at once on a rejected key. No lock (stateless). Base-class cache key `azure\|voice\|speed\|text`. | `ENGINE` (with `note_key`), `AzureBackend(paths)`, the `Backend` methods, `unavailable()`, `AzureError`, `voices_from_list()`, `ssml()`, `pcm_to_float()` |
| `tts/piper.py` | The Piper backend (D-050). It is an optional install (`requirements-piper.txt`, GPL-3.0); `unavailable()` checks it with `find_spec` and imports nothing. Runs on the CPU only. Each voice loads on first use and stays loaded until `unload()`; one lock covers synthesis. Speed becomes `length_scale`. Per-sentence normalization is off (Kokoro's level). Output is 22050 Hz, and an own voice at another rate is interpolated to it. Chinese text goes through `to_simplified`. Its voices are the downloaded catalog voices, then the own ones (`gender ""`). Base-class cache key `piper\|voice\|speed\|text`. Its assets (D-052) are one download group of catalog voices plus own voices (not deletable), backed by the module's `voices` downloader. There are no groups without the package. | `ENGINE`, `PiperBackend(paths)`, the `Backend` methods, `voices` (`PiperVoices`), `unload(voice_id=None)`, `unavailable()`, `engine_installed()`, `resample()`, `NOT_INSTALLED`, `NO_VOICES` |
| `tts/piper_voices.py` | Piper's voices (D-050): the committed catalog of 28 single-speaker en_US, en_GB and zh_CN voices (name, gender, size, license from the model cards), whether each is downloaded (HF cache lookup, no network), and a one-at-a-time background download and delete from `rhasspy/piper-voices`. Own voices are listed from `models/piper/*.onnx` with their `.onnx.json`. No piper import. | `CATALOG`, `BY_ID`, `PREFERRED`, `PiperVoices` (`status()`, `install(id)`, `remove(id)`), `installed_paths(id)`, `own_voices()`, `card_url()`, `OWN_DIR` |
| `tts/voice_traits.py` | Measures each Kokoro voice's pitch (median F0) and pace (syllables per second of speech) and turns them into relative words (D-046). Run by hand (`python -m desktop.tts.voice_traits`); the app only reads the committed `voice_traits.json`. Imports Kokoro only inside `main()`. | `load() -> {voice: [traits]}`, `pitch_hz`, `speech_seconds`, `traits(measured)`, `main()` |
| `tts/models.py` | The optional Kokoro v1.1-zh (D-044): its voice list, whether it is installed, and a background install and remove. No torch import. | `ZhModel`, `zh_installed()`, `repo_of(voice)`, `ZH_VOICES` |
| `tts/hub.py` | The Hugging Face cache for the engines (D-056): where a repository is, whether a file is cached (no network), download, and deleting a file with its blob. | `repo_dir`, `cached`, `download`, `delete_cached` |
| `tts/build.py` | Orchestrates the pipeline: plan, synthesize (cached), stitch with silence gaps, compute timestamps, encode m4a with ffmpeg, write `book.json` after each chapter. The caller passes the data folders (`paths`). Stops with `Cancelled` between sentences when its `cancel` event is set (D-038). | `build_book(source, out_root=None, voice=None, speed, progress, backend=None, chapters, ignore_language, merge, cancel, *, paths) -> Path` (no backend: the chosen one, D-045; no `out_root`: `paths.library`), `CachedSynth(backend, voice, speed, dir)`, `Cancelled`, `encode_m4a`, `main()` (`--tts`) |
| `version.py` | The version of this copy (D-063): `git describe`, else the installed package's version, else `unknown`. Never raises. `main()` calls it once and gives the result to `AppContext`. At the `desktop` root, and imports no package (LAY-02). | `app_version(project=PROJECT)` |
| `server/context.py` | The only place that makes the server's parts and connects them (D-056). Making a context starts and writes nothing. `start()` loads the drafts and starts the workers. `close()` is for tests only: a real Ctrl+C must not cancel jobs (D-036). | `AppContext(paths, tts, port, advertise, version, this_pc_only, max_upload_mb)`, `start()`, `close()`, `Ctx` (the routes' dependency) |
| `server/status.py` | Every value the API sends for a draft's status and stage, a job's status and an error's code (D-057). `app.js` and the app's `Statuses.kt` mirror them (RULE-13, RULE-14). Each behaves like its text, also in an f-string, a set or JSON. | `DraftStatus`, `DraftStage`, `JobStatus`, `ErrorCode` |
| `server/rules.py` | The convert rules, as pure functions (D-057). The API sends their results and the write routes check with them. | `stage()`, `default_chapters()`, `can_approve()`, `can_cancel_draft()`, `can_discard()`, `pick_voice()` (D-078), `start_voice()`, `job_active()`, `draft_fields()`, `job_fields()` |
| `server/errors.py` | The backend's refusals, each with its HTTP status and `ErrorCode`: `Invalid` (400), `NotCleaned` (400), `NotPaired` (401), `NotFound` (404), `Conflict` (409), `TooLarge` (413), `Unavailable` (503, a cloud backend's voice list can't be fetched). | `ServiceError` and those seven |
| `server/worker.py` | A queue with one daemon thread. An item that fails is printed and the next one runs. Keeps the PC awake until the queue has been empty for `linger_s` (30 minutes for conversions, 0 for cleaning), with every call in its own thread (D-070). | `Worker(handle, keep_awake=None, linger_s=0)`: `put`, `start`, `close` |
| `server/power.py` | Asks Windows to stay awake, or takes that back, for the thread that calls it (D-070). Does nothing on other systems, and never raises when Windows refuses. | `keep_awake(on)` |
| `server/speech.py` | The speech engine in use: made on first use, what fixed it at start, switching it, voice and speed checks, `/info`'s voices, and the voice a picker shows (D-045, D-078). | `Speech`: `backend()`, `engine(id)`, `setting()`, `choose()`, `check_choice()`, `check_options()`, `start_voice()`, `voices()` |
| `server/jobs.py` | The conversion queue: one worker (D-029), cancel (D-038), and which books and voices are in use. It knows nothing about drafts: it calls its listeners, outside its lock, when a job's status changes. | `Jobs`: `make()`, `submit()`, `get()`, `cancel()`, `subscribe()`, `busy()`, `busy_books()`, `busy_voices()` |
| `server/drafts.py` | Drafts on disk with a clean worker (upload → `normalize` → review), approving, and the parsed-book cache. Hears of job changes and writes the draft's status and message. `approve` marks the draft `queued` before the job reaches the queue, so a fast worker's `converting` is never overwritten. | `Drafts`, `busy_scans()`, `CANCELLED_MESSAGE` |
| `tts/manifest.py` | The one reader and writer of `book.json`, in one format (D-059). `old_books()` is the server's check at start. | `read_manifest(folder)`, `write_manifest(folder, manifest)`, `load()` (any format), `is_old()`, `book_folders(library)`, `old_books(library)`, `OldFormat`, `FORMAT`, `NAME`, `MIGRATE_COMMAND` |
| `tts/migrate_library.py` | Upgrades older `book.json` files once, with backups (D-059). Does nothing at import. | `python -m desktop.tts.migrate_library [--apply]`, `migrate(paths, apply)` |
| `server/library.py` | Converted books: list (kept in memory until a `book.json` changes, D-077), manifest, files, download names, the whole-book zip (D-074), delete, and the leftovers deleted at start (D-036). | `Library`: `books()`, `read()`, `manifest()`, `file()`, `download_name()`, `download_files()`, `delete()`, `clean_leftovers()`; `zip_stream(files)` |
| `server/samples.py` | The cached voice samples (D-031, D-047). | `Samples`: `get()`, `saved()`, `delete()`; `SAMPLE_TEXTS` |
| `server/assets.py` | Finds an asset's owner (an OCR owner, else a speech engine), refuses deleting what a conversion or a scan being cleaned uses, and turns the owner's refusals into `errors.py`'s. Like the rest of the server, it names and imports no engine (D-052, ENG-06). | `Assets`: `ocr_owners()`, `groups()`, `install()`, `delete()` |
| `server/api.py` | The JSON API v1 (`APIRouter(prefix="/api/v1")`): thin routes that take the context (`Ctx`), call its parts and return Pydantic models, which are the written contract for the web page and the Android app. Uploads are multipart and every other body is JSON. Every refusal is `{"detail", "code"}` (D-057). Every route depends on `auth.require_pairing` (D-037). | `router`, `API_VERSION`, models `Draft`, `DraftDetail`, `Job`, `BookSummary`, `Book`, `Info`, `Address`, `ApproveRequest`, `Error` |
| `server/auth.py` | The pairing token (D-037), kept in `<data>/server-token`. Lets a request through from the PC's own page or with the token (`Authorization: Bearer`, or the cookie for files a browser loads itself, D-067); otherwise 401. The exact local-page rule is in D-037; the flow in `workflow.md` 4b. | `TokenStore(paths)` (`path`, `token(new=False)`; the context owns it), `require_pairing(request)`, `set_cookie(response, token)`, `is_local(request)` |
| `server/limits.py` | Middleware for every request under `/api/v1/` (D-066). FastAPI reads a whole upload before it runs a route or dependency, so this checks the pairing first, then the size: by `Content-Length`, and by counting the body as it arrives. | `BodyLimit(app, max_mb)` |
| `server/network.py` | The PC's addresses for the phone (D-037), with no HTTP. It lists IPv4 addresses with adapter names (`ifaddr`, no loopback or link-local) and picks the default (`--advertise`, else `EPUB2EAR_ADVERTISE`, else the default-route address). It also checks a typed address and builds the `#token=` URL and its QR SVG. | `phone_addresses(override)`, `preferred_address()`, `parse_address(text, port)`, `pair_url()`, `qr_svg()` |
| `server/app.py` | Makes the FastAPI app for a context (there is no global `app`, D-056); its lifespan starts the context: includes the router, maps `ServiceError` to its status, serves `/` and `/static` (from `desktop/web/`, with `no-cache`, D-075), advertises mDNS on every IPv4 address (`path=/api/v1`) and prints the page and docs URLs at startup (no phone addresses: a phone scans the QR code on the page, which holds the token). Options: `--port`, `--host 127.0.0.1` (only this PC: no mDNS or QR code, D-066), `--max-upload-mb`, `--open` (opens the page once the server listens, D-064), `--advertise <address>`, `--new-token`, `--tts`. No domain logic. | `create_app(ctx)`, `advertise()`, `main()` |
| `web/` | `index.html` (markup), `app.css`, `app.js`: plain files with no build step. They display data and call only `/api/v1`; they don't clean or convert anything (checked by `test_api03`). Single-page UI with three tabs and a **⚙ Settings** button at the top right (D-030, D-049): **Clean** (upload with OCR mode, clean or clean & convert; the voice shows only for clean & convert; "Cleaning" list), **Convert** (one card with the shared voice picker and the cleaned `.std.epub` upload, "Ready to convert" with a one-click Convert, "Converting & converted", conversion progress; the tab shows how many books are ready), **Library**; the button opens **Settings** as a pop-up `<dialog>` over the tab (Chinese OCR Download / Delete with progress, first (D-055); speech engine, saved samples, Kokoro v1.1-zh, Piper voices while Piper is the engine (D-050); ✕ / Esc / Back close it). Also: review page (check-by-hand list, chapters and their text with a checkbox each to choose what to convert, removed parts, approve / Sigil download and upload / discard), conversion progress, library grid, reader with sentence highlighting and tap-to-seek, previous/next sentence buttons and a text size control kept in `localStorage` (D-039). Home: the QR code, a button for each PC address to switch it, and a field for a typed address (D-037). A token from `#token=` is kept and sent with every API call. Draft and job cards have **Cancel**, and draft cards show "converted N of M" (D-038). Every voice choice is a **Language ▸ Voice** pair (D-043), and a "Better Chinese voices" box in Settings installs or removes Kokoro v1.1-zh (D-044). Text in English, Simplified or Traditional Chinese from `i18n/en.json`, `zh-Hans.json`, `zh-Hant.json`: `data-i18n*` attributes in the markup, `t(key, vars)` in the script; the language follows the browser or the language dropdown at the top (English / 简体中文 / 繁體中文) (`localStorage` `ebookAudioLang`, D-040). Server messages stay English. | served at `/`; `i18n/` at `/static/i18n/` |

### Adding a TTS engine (D-052)

A new engine (IndexTTS is next) is one file, `desktop/tts/<engine>.py`, plus its texts:

1. Subclass `Backend` and implement `languages()`, `voices()`, `default_voice()` and `synth()`. Import the engine's
   packages inside the methods, never at module level.
2. Optionally override `no_voices_message()` and `sample_name()`. If the engine has models or voices to manage, add
   `asset_groups()`, `install_asset()` and `delete_asset()`, keeping their state in the module (the server creates
   fresh instances to manage an engine that isn't in use).
3. Set `ENGINE = EngineInfo(id, name, factory, order, unavailable, note_key)` at module level.
4. Add the `engine.<id>.*` keys the engine names to `desktop/web/i18n/en.json`, `zh-Hans.json` and `zh-Hant.json`
   (I18N-02 checks this).

`desktop/server/` and `app.js` need no change (ENG-04, ENG-06). The Android app reads voices from `/info` and
needs none either.

```mermaid
flowchart LR
    MOD["desktop/tts/&lt;engine&gt;.py<br/>ENGINE = EngineInfo(...)"] -- "found by" --> REG["backend.engines()"]
    REG --> SVC["server/speech.py, server/assets.py"]
    OCR["desktop/ocr/assets.py<br/>OWNERS (D-056)"] --> SVC
    SVC --> API["/settings/tts<br/>/engines/{id}/assets"]
    API --> WEB["app.js<br/>dropdown + generic asset boxes"]
    KEYS[("web/i18n/*.json<br/>engine.&lt;id&gt;.*")] --> WEB
```

## On-disk layout

Data folders sit in the project, or under `EPUB2EAR_DATA` (`library/`, `cache/`, `drafts/`). Model caches always
sit in the project.

```
<name>.std.epub            cleaned book next to its source (e.g. samples/), plus <name>.std.report.txt
library/<book_id>/          book_id = <title-slug, max 40 chars>-<sha1(original file)[:8]>;
                            a .std.epub carries the original's sha1, so cleaning or editing keeps the id
    book.json               manifest (below)
    ch000.m4a, ch001.m4a…   AAC 64 kbps mono at the backend's rate (24 kHz; Piper 22.05 kHz), +faststart
    cover.<ext>             optional
backups/book-json-v1/<book_id>/  the original book.json of each upgraded book (D-059); not in git
server-token                the pairing token (D-037); gitignored. Delete it, or start with --new-token, to unpair
                            every phone
models/huggingface/         Kokoro-82M (HF_HOME), downloaded on first use (D-028); Kokoro-82M-v1.1-zh when installed (D-044)
models/huggingface/hub/models--rhasspy--piper-voices/  Piper voices downloaded in Settings (D-050)
models/piper/               the user's own Piper voices (<name>.onnx + <name>.onnx.json), and g2pW/: the model
                            Piper's pinyin Chinese voices download on their first sentence (D-050)
models/jieba/               jieba's Chinese dictionary cache, made on the first Chinese sentence (D-043)
models/doctr/               docTR OCR models (DOCTR_CACHE_DIR), downloaded on first use
models/paddlex/             PaddleOCR PP-OCRv5 models (PADDLE_PDX_CACHE_HOME), downloaded on first Chinese OCR (D-054)
models/pip-cache/           pip's cache and temp folder while Settings installs the Chinese OCR; deleted after success,
                            kept after a failure so the next Download resumes (D-055)
.venv-ocr-zh/               (in the project folder) the venv for Chinese OCR, from requirements-ocr-zh.txt; gitignored
settings.json               {"tts": "<backend>", "kokoro_voices": [...]}: the engine picked on the page (D-045) and
                            the Kokoro voices ticked there (D-051); not in git
cache/voice-samples/<voice>-<sha1(text)[:8]>.m4a  ~5 s sample per voice, made on first ▶ click and kept
                            (another backend than Kokoro: <backend>-<voice>-…)
cache/<book_id>/<sha1>.npy  per-sentence audio, key = sha1(backend.cache_key(voice, speed, text)): for Kokoro
                            "voice|speed|text", for others "<backend>|voice|speed|text"; after a run, the converted chapters'
                            entries are deleted, and the whole folder once the book is complete (D-035)
drafts/<id>/                one per book uploaded through the server (D-029); removed by Discard
    <name>.<ext>            the upload, under its own sanitized name (stem capped at 80 chars: Windows path limit)
    book.std.report.txt     the same report as text (written by normalize)
    book.std.epub           the cleaned book (replaced by an uploaded edit)
    report.json             the cleaning Report: method, language, chapters, removed, unconfirmed, notes, checks
    draft.json              id, file, status, message, done/total, auto, voice, speed, error,
                            chapters, checks, job_id, book_id (set at approval), source_sha1, created,
                            last_chapters (the last approval's selection; null = all)
```

## `book.json` manifest

```json
{
  "format": 2,
  "id": "my-book-1a2b3c4d",
  "title": "My Book",
  "author": "Someone",
  "language": "en",
  "cover": "cover.jpg",
  "voice": "af_heart",
  "speed": 1.0,
  "complete": true,
  "chapter_selection": null,
  "chapters_total": 12,
  "created": 1764230400,
  "duration_ms": 123456,
  "chapters": [
    {
      "index": 0,
      "number": 1,
      "title": "Chapter 1",
      "audio": "ch000.m4a",
      "duration_ms": 61728,
      "size_bytes": 495310,
      "updated_ms": 1795824078987,
      "voice": "af_heart",
      "speed": 1.0,
      "text_sha1": "5f1e…",
      "sentences": [
        { "i": 0, "p": 0, "text": "It was a dark night.", "start_ms": 300, "end_ms": 1850 }
      ]
    }
  ]
}
```

Invariants:
- `sentences[k].end_ms == sentences[k+1].start_ms`. The pause after a sentence belongs to that
  sentence, so every playback position maps to exactly one sentence.
- Last sentence `end_ms == chapter.duration_ms`. First `start_ms == 300` (chapter lead-in).
- `p` is the paragraph index within the chapter, and `i` is the sentence index within the chapter.
- Chapters are sorted by `number`, their 1-based number in the cleaned book. `index` is the position in this list.
  `audio` is `ch{number-1:03d}.m4a`, so the name doesn't change as more chapters are added (D-035).
- Each chapter has its own `voice`, `speed` and `text_sha1` (`build.chapter_text_sha1` of the chapter text, to spot a
  chapter edited after it was converted). The book-level `voice`/`speed` are those of the latest run.
- `chapters_total` is how many chapters with text the folder should hold: the whole cleaned book, or the selection
  for a CLI `-ch<spec>` test folder. `complete` is true when all of them are converted. The chapters listed so far are
  playable either way. "Converting" is not in the file; `GET /books` reports it from the job queue.
- `size_bytes` and `updated_ms` (the `.m4a`'s size, and its mtime in epoch ms) are the chapter's version. A
  re-converted chapter keeps its file name, so a phone compares these with its copy (D-038).
- `language` is `en` or `zh`, the detected language the book was read in (D-042). Chinese sentences are shown with no
  space between them.
- `chapter_selection` is `null` except in a CLI `--chapters` test folder, where it holds the spec (e.g. `"2-4"`).
- `format` is 2. Only `tts/manifest.py` reads and writes the file, and it refuses older formats (D-059).
  `python -m desktop.tts.migrate_library` upgrades them. In an upgraded book these can be null: `chapters_total`, and a
  chapter's `voice`, `speed` and `text_sha1`. A chapter whose hash is null counts as converted.

## HTTP API v1 (D-032)

The routes, error format, pairing rules and which calls the Android app makes are in [api.md](api.md).

## Concurrency model
- Two background daemon threads, each draining its own `queue.Queue`: the clean worker (`Drafts`) and the
  conversion worker (`Jobs`). Cleaning a new book never waits for a conversion; conversions run one at a time
  (one TTS model in memory). docTR is freed after OCR, so both fit on the GPU.
- The workers start with the app (`AppContext.start()` in the FastAPI lifespan), never at import (D-056).
- Windows' "stay awake" request belongs to the thread that made it, so only the worker threads make and end one, each
  its own (D-070). Never do it from a job listener: cancelling a queued job calls those in a request's thread.
- Windows can't replace a file that is open, or read one while it is being replaced. `tts/manifest.py` uses
  `core/files.py` for `book.json`, which tries both again for up to 2 s (D-058, D-059). Chapter audio isn't covered
  (BLD-G02).
- One backend is made on first use (`Speech.backend()`, its own lock) and kept for every job and voice sample, in
  every voice language. With Kokoro v1.1-zh installed, its model joins on the first sentence of one of its voices and
  leaves when it is removed (D-044). Every call passes its voice and speed, so nothing about a voice is shared state.
  Switching the backend on the page (D-045) is refused while a conversion is queued or running, and frees the old
  backend's model.
- Ctrl+C (D-036): both workers are daemon threads and stop with the process, and every file is written to a temp
  name and renamed (`*.npy.tmp`, `*.tmp.m4a`, `book.tmp`, `draft.tmp`). What an interruption leaves behind is in `workflow.md` 4a. This assumes one server per data
  folder (a second server needs its own `EPUB2EAR_DATA`).
- Cancel (D-038): each job holds a `threading.Event`.
  - For a queued job, `Jobs.cancel` sets the status to `cancelled` under the jobs lock. The worker checks the status
    under the same lock before starting a job.
  - For a running job, it sets the event, and `build_book` raises `Cancelled` at the next sentence.
  - The model stays loaded.
- Drafts are saved to `draft.json` on every change and reloaded at startup. Jobs live in memory only; a draft whose
  conversion was cut off by a restart goes back to review and resumes from the sentence cache when approved again.

## External dependencies
Python 3.10–3.12, PyTorch (CUDA build recommended), `kokoro`, `misaki[zh]` (jieba, pypinyin, cn2an: Chinese
G2P) and `opencc-python-reimplemented` (Traditional → Simplified for pronunciation, D-043), `ebooklib`, `beautifulsoup4`, `lxml`,
`pymupdf`, `pysbd`, `fastapi`, `uvicorn`, `python-multipart`, `zeroconf`, `qrcode`, `ifaddr` (the PC's addresses), and
**ffmpeg on PATH**.

Where they are listed (D-064). `constraints.txt` pins the exact version of each, also of what they need:

```mermaid
flowchart LR
  BASE["requirements-base.txt"] --> FULL["requirements.txt<br/>+ Kokoro"]
  BASE --> CI["requirements-ci.txt<br/>+ numpy, httpx"]
  FULL & CI & PIPER["requirements-piper.txt"] --> IN["constraints.in<br/>+ torch, torchvision, docTR"]
  IN -- "uv pip compile<br/>(options in pyproject.toml)" --> PINS["constraints.txt<br/>without the torch packages"]
  PINS -. "-c" .-> BASE & PIPER & OCR["requirements-ocr.txt<br/>torch+cu124, docTR"]
  FULL --> INSTALL["install.ps1<br/>PyTorch first"]
```

`mobi` (KindleUnpack, GPL-3.0-only) unpacks AZW3 and MOBI. It is pinned to 0.4.1 in `requirements-base.txt`, because
`kindle.py` calls its internals (D-061). The unpacked book is in the system's temp folder (`epub2ear-kindle-*`) only while it is
read. A process that is killed meanwhile leaves that folder behind.

`pip install -e .` builds the package with `setuptools-scm`, which takes its version from the git tags (D-063). pip
downloads it only for the build. git is optional: without it the version can be `unknown`.

For development: ruff and mypy, pinned in `requirements-dev.txt`, with their settings in `pyproject.toml` (D-060).
No module uses another module's `_private` names; `tests/test_layers.py` checks it, also for the tests (LAY-06).
`tests/smoke.py` is a script, not a pytest file: it converts one chapter with the real Kokoro and ffmpeg (D-065).
`tests/web/` has the page's behavior tests. `tests/test_web_behavior.py` runs them with Node, without npm packages
(D-073).

Optional, for the Piper engine only: `piper-tts[zh]` (GPL-3.0, with onnxruntime and g2pW) from
`requirements-piper.txt` (D-050). It is not in `requirements.txt` or `requirements-ci.txt`; the tests use a fake
`piper` module.

Optional, for scanned PDFs only: `python-doctr` from `requirements-ocr.txt`, which pins torch/torchvision to
the CUDA build so the TTS keeps the GPU (D-021). It is not in `requirements-ci.txt`; the tests use a fake engine.

Optional, for Chinese scanned PDFs only: `paddleocr` 3.7 and `paddlepaddle-gpu` 3.3 (CUDA 12.6 wheels) from
`requirements-ocr-zh.txt`, installed into **their own venv** `.venv-ocr-zh`, because their pins clash with the main
venv (D-054). The main venv only starts that venv's Python; the tests use synthetic OCR lines.
