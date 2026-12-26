# Desktop component: workflows

## 0. Clean a book, review it, then convert (`epub2ear-normalize`: `desktop/core/normalize.py`, D-019/D-020)

The CLI only converts cleaned files (`.std.epub`). The web UI cleans too and stops for review (section 2, D-029).
EPUBs are cut at confirmed headings, AZW3 and MOBI are first unpacked into an EPUB (0a), scanned PDFs are rebuilt from OCR (0b), and text PDFs and TXT are repackaged.

```mermaid
flowchart TD
    A([book.epub / .azw3 / .mobi / .pdf / .txt]) --> K{"AZW3 / MOBI?"}
    K -- yes --> KU["unpack to a temporary EPUB<br/>(section 0a, D-061)"]
    KU -- "DRM, unsupported, damaged" --> KX([refused])
    KU -- "EPUB" --> L
    K -- no --> SC{"PDF read with OCR?<br/>ocr=always: yes · never: no<br/>auto: when it is a scan (D-030)"}
    SC -- yes --> OCR["OCR rebuild (section 0b)"] --> LANG
    SC -- no --> L["load_book() for metadata, cover,<br/>labelled front matter,<br/>footnote paragraphs removed (D-027), then note markers<br/>stripped (sup, number-only note links, D-026)"]
    L --> LANG{"English or Chinese?<br/>(Chinese characters ≥30 % of letters,<br/>else English function words, D-042)"}
    LANG -- no --> X([refused: error names metadata language<br/>--ignore-language to override])
    LANG -- "yes: en / zh<br/>(in the report and dc:language)" --> F{format}
    F -- "text PDF / TXT" --> P["repackage parsed chapters"]
    F -- "scanned PDF" --> W
    F -- "EPUB (also an unpacked one)" --> B["flatten spine into text blocks<br/>map every id anchor to a block<br/>mark contents pages (≥5 short all-link paragraphs)"]
    B --> C["candidates = navigation TOC + contents-page links<br/>nested TOC: top level only, plus nested entries that open<br/>their own file, and all their siblings (chapters under a part title,<br/>the first sharing the part's file, D-042), no contents-page links (D-024)<br/>drop N.M subsections when chapter N exists"]
    C --> D{"plausible title?<br/>≤120 chars, ≥3 letters or a Chinese character,<br/>capital first, no glued footnote number"}
    D -- no --> IGN["ignored (in report)"]
    D -- yes --> E{"whole-file entry<br/>(no #anchor)?"}
    E -- yes --> CUT["cut at the file start"]
    E -- no --> H["search for a heading equal to the title,<br/>starting at the anchor: a block's opening element,<br/>or its first lines joined (split headings),<br/>a leading label is ignored: '1 X' = 'CHAPTER ONE' + 'X' = '第一章 X'"]
    H -- found --> CUT
    H -- "not found" --> IGN
    CUT --> G{"any cut?"}
    G -- no --> FB["fallback: one chapter per file"]
    G -- yes --> LV["chapter level = heading level of the cuts with real text<br/>(file-opening cuts, single file: highest level with 3+)"]
    LV --> HF["also cut at every file that opens<br/>with &lt;h1&gt;-&lt;h3&gt; at or above the chapter level<br/>(missing from the TOC), except files the TOC labels front matter"]
    HF --> SEC["flat TOC: mid-file cuts below the chapter level<br/>(or on no heading, when most cuts are headings)<br/>stay inside the chapter before them (D-025)"]
    SEC --> R["text before first cut, contents pages,<br/>front-matter titles (版权信息, 目录…), Bibliography / References / Index / Notes / Endnotes<br/>(参考文献, 索引…), a short chapter titled with the book's own title (title page, colophon),<br/>label-only figure lines ('FIGURE' + '1.1', '图 1.1')<br/>→ removed (in report)<br/>short part headings → read with next chapter"]
    R --> W
    P --> W
    FB --> W["write &lt;name&gt;.std.epub (one file per chapter)<br/>+ &lt;name&gt;.std.report.txt"]
    W -.- KEEP["input already .std.epub, no --out:<br/>report only, nothing written"]
    W --> REV(["you: open in a reader, check chapters,<br/>fix in Sigil if needed"])
    REV --> BUILD(["epub2ear-convert &lt;name&gt;.std.epub"])
```

Before `load_book`, a PDF whose pages are nearly all one full-page image is treated as a scan
and read with OCR (section 0b). The language check then runs on the OCR text.

## 0a. AZW3 and MOBI: unpack to a temporary EPUB (`desktop/core/kindle.py`, D-061)

`load_book()` and `normalize()` run this. `normalize()` unpacks the book only once, for both the metadata and the chapters.

```mermaid
flowchart TD
    A([book.azw3 / book.mobi]) --> C["copy to a temp folder under a short name<br/>mobi: unpackBook()"]
    C -- "encrypted" --> D([refused: protected by DRM])
    C -- "any other error" --> X([refused: damaged or not supported])
    C --> K{"KF8 EPUB?"}
    K -- yes --> OUT["the caller reads the EPUB"]
    K -- no --> M{"MOBI6 book.html?"}
    M -- "no, but a PDF" --> P([refused: Print Replica])
    M -- "no" --> X
    M -- yes --> S["decode, cut at page breaks<br/>(an anchor before a break moves past it)"]
    S --> W["point links, TOC and guide at the new documents<br/>put loose text in its own &lt;p&gt;"]
    W --> F{"flat TOC, and page breaks<br/>start its chapters?<br/>(3+ opened documents, 80% of the text)"}
    F -- yes --> N["nest later entries in a document as sections,<br/>unless labelled like the chapters that open documents"] --> E
    F -- no --> E["write the EPUB<br/>(title, authors, language, cover)"]
    E --> OUT
    OUT --> Z["the temp folder is deleted,<br/>also after an error"]
```

## 0b. Scanned PDF: OCR and rebuild (`desktop/ocr/engine.py`, `desktop/ocr/scanned.py`, D-021/D-022)

The server and `epub2ear-normalize` give `normalize()` (core) the function `read_scan()`, which it calls for a PDF unless
the mode is `never` (D-079). The OCR engines are only imported when a page is read. The upload's OCR language (`ocr_lang`, D-054) picks the engine and the rebuild: English (below) or
Chinese (section 0c).

```mermaid
flowchart TD
    S([PDF]) --> MODE{"ocr mode"}
    MODE -- never --> T(["text PDF: load_book() as before"])
    MODE -- always --> LG
    MODE -- auto --> D{"≥80% of pages are one image covering ≥85%,<br/>or ≥50% on a page with no text (D-054)?"}
    D -- no --> T
    D -- yes --> LG{"ocr_lang"}
    LG -- zh --> ZH(["section 0c"])
    LG -- en --> E{"docTR installed?<br/>(requirements-ocr.txt)"}
    E -- no --> ERR(["ValueError with the install command"])
    E -- yes --> R["render each page at 200 dpi"]
    R --> G["two-page scan? split at the widest<br/>ink-free column band near the middle (gutter)"]
    G --> O["docTR on each book page (GPU)<br/>→ lines of words with boxes"]
    O --> FREE["free the OCR model and GPU memory"]
    FREE --> M["remove page numbers, running headers<br/>(repeated, or a chapter title in the top margin)<br/>and pages after the last page number (back cover)"]
    M --> C["contents titles = capitals on pages headed CONTENTS<br/>(contents pages are then removed)"]
    C --> P["paragraphs: new at an indent, a gap or 'N.'<br/>join drop caps ('T he' → 'The') and hyphenated breaks<br/>headings = capitals at the top of a page"]
    P --> H["cut chapters at headings that fuzzy-match a contents<br/>title, in order, 'KEY TO …' opens the answer part"]
    P -. "OCR words" .- FX["hyphen kept when both halves are words (good-luck),<br/>split 'ofthe', 'Ifyou', 'SO' → 'so',<br/>drop a quote mark read as '1', count each fix"]
    P -. "big first letter" .- DC["merge a one-letter line into its line,<br/>join by the book's word counts:<br/>S ome → Some, I he → The, A hospital stays"]
    P -. "no contents page and no heading" .- ONE["whole text = one chapter 'Full Text'<br/>+ a 'Check by hand' item"]
    H --> Q{"quiz items numbered 1..n in both parts<br/>and most items ask a question?"}
    Q -- yes --> I["intro, Q1, Key to …, key intro, A1, Q2, A2, …"]
    Q -- no --> BO["book order: quiz, Key to …, answers"]
    I --> W
    BO --> W["write .std.epub + report<br/>('Check by hand' first, then chapters, removed, notes)"]
```

## 0c. Chinese scanned PDF: PaddleOCR and the Chinese rebuild (`ocr/engine.py` `ChineseEngine`, `ocr/paddle_worker.py`, `ocr/scanned_zh.py`, D-054)

PaddleOCR runs in its own venv (`.venv-ocr-zh`) as a child process; the server's Python never imports it.

```mermaid
sequenceDiagram
    participant N as normalize (main venv)
    participant E as ChineseEngine
    participant W as paddle_worker.py (.venv-ocr-zh)
    N->>E: ocr_pdf(path, progress, "zh")
    E->>W: start with that venv's python -I (models in models/paddlex)
    W-->>E: {"ready": true, "device": "gpu:0"}
    loop each book page (rendered, split at the gutter)
        E->>W: {"image": "<temp>/page.npy"}
        W-->>E: {"lines": [{text, box 0..1, conf}]}
        E->>E: keep lines with conf ≥ 0.5, one Word per line
    end
    E->>W: {"quit": true}
    Note over E,W: no venv: ValueError naming Settings and requirements-ocr-zh.txt. Worker died: the tail of its log
```

### 0d. Installing and deleting the Chinese OCR in Settings (`ocr/zh_install.py`, `ocr/assets.py`, D-055, D-056)

The calls are those of every asset (section 5). The owner id comes from `/info`'s `ocr_assets`.

```mermaid
sequenceDiagram
    participant UI as Settings (web page)
    participant S as server /engines/ocr-zh/assets
    participant Z as zh_install.zh_ocr (thread)
    UI->>S: GET (Settings opens, page load)
    S-->>UI: one row: installed, installable, in_use, and the build (gpu when nvidia-smi runs) as the group's status
    UI->>S: POST /paddleocr (Download)
    S->>Z: install(): nothing when installed, 409 while installing or deleting, 400 for EPUB2EAR_OCR_ZH_PYTHON
    loop every 1.5 s while installing
        UI->>S: GET → "Step n of 3" and MB so far
    end
    Z->>Z: 1 venv: python -m venv .venv-ocr-zh
    Z->>Z: 2 packages: pip -r requirements-ocr-zh(-cpu).txt, cache and temp in models/pip-cache, up to 3 tries
    Z->>Z: 3 models: ChineseEngine reads a blank page (models → models/paddlex)
    Z->>Z: success: delete models/pip-cache. Failure: error with pip's last output, venv removed, cache kept
    UI->>S: DELETE /paddleocr (confirmed)
    S-->>UI: 409 while installing, a Chinese OCR worker runs, or a zh draft is cleaning
    S->>Z: remove(): removing set, then .venv-ocr-zh, models/paddlex, models/pip-cache deleted
    Note over UI,Z: while removing: every page shows Deleting…, install and new Chinese OCR workers refused
```

```mermaid
flowchart TD
    P(["OCR lines of each page"]) --> R["boxes on one row with a small gap = one line<br/>('第一章' + '基本的划分')"]
    R --> M["running headers/footers: a band at one height on ≥ half the pages,<br/>≥ 1.4× the line spacing from the text, page numbers,<br/>pages after the last numbered page = back cover"]
    M --> NT["notes: from a 注释 line, or a note number hanging left of the text,<br/>to the end of the page and on while pages start with a number"]
    NT --> H["headings: large print (≥ 1.25× body), ≤ 25 characters, no sentence end,<br/>confirmed by a running header (this page or the next 2), the 目录 page,<br/>or a 第N章 / Chapter N label. A header naming 版权页 starts a section"]
    H --> F{"the book has 第…章 chapters?"}
    F -- yes --> K["第…节 / 第…部分 / 卷 / 篇 stay in the text"]
    F -- no --> PA
    K --> PA["paragraphs: indent ≥ 0.8 character, gap ≥ 1.7× spacing,<br/>or another print size. Chinese lines joined without a space"]
    PA --> Q["pull quote on an opener: ≥ half of its 4-character pieces<br/>recur later in the chapter → removed"]
    Q --> MK["note marks '[1]' stripped"]
    MK --> NO{"any heading?"}
    NO -- no --> ONE["one chapter '全文' + a 'Check by hand' item"]
    NO -- yes --> W["chapters, text before the first one removed as front matter"]
    ONE --> OUT(["normalize: front matter (目录, 版权页) removed, language check, write .std.epub"])
    W --> OUT
```

## 1. Convert a book (`build_book`)

Used by both the CLI and the server worker.

```mermaid
flowchart TD
    A([source file]) --> B["parse.load_book()<br/>EPUB / AZW3 / MOBI / PDF / TXT → Book"]
    B --> B1{any chapter<br/>≥ 40 chars?}
    B1 -- no --> X1([ValueError: no readable text])
    B1 -- yes --> LG["check_language() → en / zh (D-042)<br/>voice = voice_for(voice, lang): a voice in another<br/>language gives way to that language's default (D-043)"]
    LG --> C["make_book_id()<br/>slug + sha1(file)[:8]"]
    C --> S["select_chapters(chapters)<br/>None = all · spec '2-4' (CLI) · [2, 4] (server)"]
    S --> S1{CLI spec,<br/>merge=False?}
    S1 -- yes --> S2["folder &lt;book_id&gt;-ch&lt;spec&gt;/<br/>(test conversion, D-017)"]
    S1 -- no --> S3["folder &lt;book_id&gt;/"]
    S2 --> M0
    S3 --> M0{"merge=True and<br/>book.json exists?"}
    M0 -- "yes, format 2" --> M1["keep its chapters and created"]
    M0 -- "yes, older" --> M2(["OldFormat: nothing written (D-059)"])
    M0 -- no --> D
    M1 --> D["plan_chapters(book, lang)<br/>segment.split_text per chapter (Chinese rule for zh)<br/>todo = selected chapters with text"]
    D --> E["count todo sentences<br/>report progress 0/total"]
    E --> F{backend passed in?}
    F -- no --> F1["create(chosen()): --tts, EPUB2EAR_TTS,<br/>settings.json, else kokoro (D-045)"]
    F -- yes --> G
    F1 --> G["wrap in CachedSynth(backend, voice, speed)<br/>cache/&lt;book_id&gt;/"]
    G --> H["write cover file (if any)"]
    H --> I{next todo chapter?}
    I -- yes --> J["assemble_chapter()"]
    J --> K["encode_m4a() via ffmpeg<br/>→ ch{number-1:03d}.m4a (tmp then rename)"]
    K --> L["replace or insert the chapter by number<br/>(voice, speed, text_sha1), sort by number<br/>write book.json atomically<br/>complete = every chapter with text present"]
    L --> I
    I -- no --> M{complete?}
    M -- yes --> N["delete cache/&lt;book_id&gt;/"]
    M -- no --> N2["delete only the cache entries<br/>of the chapters just converted"]
    N --> O([library/&lt;book_id&gt;/])
    N2 --> O
```

### 1a. Stitching a chapter (`assemble_chapter`)

```mermaid
flowchart TD
    S([paragraphs → sentences]) --> L0["pieces = [300 ms silence]<br/>pos = lead length"]
    L0 --> N{next sentence?}
    N -- yes --> C{"cache hit?<br/>sha1(backend.cache_key(voice, speed, text))<br/>Kokoro: voice|speed|text"}
    C -- yes --> R["np.load(.npy)"]
    C -- no --> T["backend.synth(text, voice, speed)<br/>(Kokoro zh: Traditional → Simplified, Latin words<br/>via English G2P, D-043)<br/>np.save(.npy)"]
    R --> ST
    T --> ST["record start_ms = pos<br/>append audio, pos += len"]
    ST --> G{last sentence<br/>of paragraph?}
    G -- yes --> PG["append 600 ms gap"]
    G -- no --> SG["append 250 ms gap"]
    PG --> N
    SG --> N
    N -- no --> E["end_ms[k] = start_ms[k+1]<br/>last end_ms = total"]
    E --> O([chapter audio, sentences])
```

### 1b. Resume after interruption
If the process dies mid-book, the next run of the same file (same `book_id`) re-plans everything.
Sentences already in `cache/<book_id>/` load from disk instead of running TTS again, so only the
missing sentences cost GPU time. Without `merge`, the m4a files and `book.json` are rewritten from scratch.
With `merge` (the server), the chapters that finished before the interruption are kept in `book.json`.

Merged runs share one cache folder. A run that succeeds deletes only its own chapters' sentences, so an interrupted
selection (say chapters 3–6) still resumes from its cache after another selection (chapter 9) finished in between
(D-035).

## 2. Clean, review and convert through the server (D-029)

### 2a. Draft states

```mermaid
stateDiagram-v2
    [*] --> cleaning: POST /api/v1/drafts (file, voice, speed, auto, ocr, ocr_lang) · Clean page
    [*] --> queued: POST /api/v1/drafts/cleaned (a cleaned .std.epub) · Convert page
    cleaning --> error: normalize() fails (language, no text, OCR not installed)
    cleaning --> review: .std.epub + report.json written (moves to "Ready to convert", D-049)
    review --> queued: Convert (one click) or Approve & convert on Review (or auto=true right away)
    review --> review: upload edited .std.epub (rewritten with the original sha1)
    queued --> converting: Jobs worker takes it
    converting --> done: book in library/
    converting --> review: conversion failed (error shown)
    queued --> review: Cancel (never starts, D-038)
    converting --> review: Cancel (stops at the next sentence, finished chapters kept)
    done --> queued: convert again (another voice)
    review --> [*]: Discard
    done --> [*]: Discard
    error --> [*]: Discard
    note right of cleaning: after a server restart, cleaning becomes error,<br/>queued/converting go back to review
```

### 2b. Sequence

```mermaid
sequenceDiagram
    actor U as User (browser or Android app)
    participant UI as desktop/web/app.js (or the app)
    participant API as server/api.py (/api/v1)
    participant C as server/drafts.py Drafts: queue + clean worker
    participant Q as server/jobs.py Jobs: queue + convert worker
    participant B as build_book

    U->>UI: Clean tab: pick file, OCR, scan language, (skip review? then also language ▸ voice, speed, D-049) → Clean
    UI->>API: POST /api/v1/drafts (multipart)
    API->>C: Drafts.create(): validate voice, 0.5≤speed≤2, ocr, ocr_lang, ext ∈ {epub,azw3,mobi,pdf,txt}
    C->>C: drafts/<id>/ with the upload + draft.json, status=cleaning
    API-->>UI: {draft_id} (a refusal: 400 {"detail": "...", "code": "invalid"})
    loop every 2 s
        UI->>API: GET /api/v1/drafts, GET /api/v1/jobs (the app may poll GET /jobs/{id})
        API-->>UI: each draft with stage, default_chapters, actions,<br/>each job with visible, actions (rules.py, D-057)
        UI->>API: GET /api/v1/books (first load, when a job's status or a draft's converted count changes,<br/>a job or draft comes or goes, or after a failed load, D-072)
    end
    C->>C: normalize(upload, drafts/<id>/book.std.epub, progress, ocr, ocr_lang)
    C-->>UI: message "Reading scanned pages n/N" (OCR)
    C->>C: report.json, status=review (auto: approve at once)
    UI->>UI: the draft leaves the Clean tab's "Cleaning" list for "Ready to convert" on the Convert tab (count badge on the tab)
    alt one click (D-049)
        U->>UI: Convert tab: shared language ▸ voice, speed → Convert on the book's row
        UI->>UI: chapters = the draft's default_chapters (not converted, after a cut-short run only its chapters),<br/>disabled unless actions.convert, asks first if the library book has another voice/speed
        UI->>API: POST /api/v1/drafts/{id}/approve, JSON {"voice", "speed", "chapters"}
    end
    U->>UI: or Review (voice and speed start on start_voice and start_speed, else the Convert tab's picker,<br/>GET /voices/start checks the voice against the book's language, D-078)
    UI->>API: GET /api/v1/drafts/{id} (report), GET …/chapters/{n} (one chapter's text)
    opt fix in Sigil
        U->>API: GET …/std.epub, edit, PUT …/std.epub
    end
    UI->>UI: chapter checkboxes: ticked = default_chapters (✓ converted ones start unticked),<br/>language = report.language, a warning if voice/speed differ from the library book's
    U->>UI: Approve & convert / Convert N chapters (voice, speed, ticked chapters)
    UI->>API: POST /api/v1/drafts/{id}/approve, JSON {"voice", "speed", "chapters"} (all optional)
    API->>C: approve(): check the status and chapters (409, 400), every chapter → null, book_id = make_book_id(std),<br/>voice = voice_for(voice, report.language) (D-043)
    C->>Q: make(book.std.epub, draft_id, chapters, book_id) → a job that isn't queued yet
    C->>C: draft status=queued, voice, book_id, last_chapters, job_id
    C->>Q: submit(job): only now can the worker take it or a cancel find it (D-056) → {job_id}
    Q-->>C: listener (no lock held): job running → draft status=converting
    Q->>B: build_book(std, ..., progress, the shared model (D-031), chapters, merge=True, cancel=job event, paths)
    B-->>Q: progress(done, total, msg) / out_dir
    Q-->>C: listener: job done → draft status=done + book_id (on error: draft back to review)
    opt Cancel (draft or job card, D-038)
        U->>UI: Cancel → confirm
        UI->>API: POST /api/v1/drafts/{id}/cancel (or /jobs/{job_id}/cancel)
        API->>Q: Jobs.cancel(): queued → cancelled now, running → set the event (409 if ended)
        B-->>Q: raises Cancelled after the current sentence (finished chapters in book.json, sentences cached)
        Q-->>C: listener: job cancelled → draft back to review: "Cancelled: approve again to resume …"
    end
```

While a conversion of a book is queued or running, `DELETE /api/v1/books/{id}` answers 409 (D-038).

There is no separate one-step convert route: `POST /api/v1/drafts` with `auto=true` cleans and converts with no review
stop (D-032).

### 2c. Keeping the PC awake (`server/worker.py`, `server/power.py`, D-070)

The clean worker and the convert worker each do this in their own thread:

```mermaid
flowchart TD
    A["wait for an item<br/>(the PC may sleep)"] --> B["keep_awake(True)"]
    B --> C["clean or convert it<br/>(a cancelled job returns at once, a failure is printed)"]
    C --> D{"another item now, or (conversions only)<br/>within 30 minutes?"}
    D -- "yes: take it" --> C
    D -- no --> E["keep_awake(False)"]
    E --> A
```

## 3. Listen with sentence sync (web player)

```mermaid
flowchart TD
    A([click a book]) --> B["GET /api/v1/books/{id}<br/>→ book.json"]
    B --> C["render chapter list"]
    C --> D["loadChapter(i)<br/>render one span per sentence,<br/>grouped into &lt;p&gt; by p<br/>(no space between them when book.language is zh)"]
    D --> E["audio.src = /files/chNNN.m4a"]
    E --> F["requestAnimationFrame loop"]
    F --> G["i = binary search:<br/>last sentence with start_ms ≤ currentTime"]
    G --> H{i changed?}
    H -- yes --> I["move highlight to span i<br/>scroll into view unless the user<br/>scrolled in the last 4 s"]
    H -- no --> F
    I --> F
    D --> J["click span → currentTime = start_ms, play"]
    E --> K["on ended → loadChapter(i+1) and play"]
    E --> N["‹ Sentence: restart i if > 1.5 s into it, else i-1<br/>Sentence ›: i+1 (none on the last)<br/>→ currentTime, play (D-039)"]
    C --> O["A− / A+: --text-size 12–32 px,<br/>kept in localStorage (D-039)"]
    C --> L["click ⬇ in a chapter row<br/>(stopPropagation: no chapter switch)"]
    L --> M["GET /files/chNNN.m4a?download=1<br/>→ attachment 'Book - Ch 01 - Title.m4a'"]
    C --> P["click Download all<br/>GET /books/{id}/download (D-074)"]
    P --> Q{"every converted chapter's<br/>audio is there?"}
    Q -- yes --> R["'Book.zip', made while it is sent:<br/>chapters so far + cover, not compressed"]
    Q -- no --> S["409, nothing is sent"]
```

## 4. Server startup and discovery

```mermaid
sequenceDiagram
    participant M as epub2ear-server (server/app.py main())
    participant Z as zeroconf
    participant V as uvicorn
    participant P as Phone

    Note over M: importing the server starts, reads and writes nothing (D-056)
    M->>M: parse the arguments
    M->>M: app_version(): git describe, else the installed package's version, else unknown.<br/>Read once, shown at start, in /info and in the page's footer (D-063)
    M->>M: AppContext(DataPaths.from_env(), version, …): nothing started or written yet
    M->>M: check the options (--tts, --advertise, --host, --max-upload-mb): a bad one exits here, with no data changed
    M->>M: old_books(): a book.json in an old format exits here too, and prints the upgrade commands (D-059, 4c)
    M->>M: create library/ if missing
    M->>M: clean_leftovers(): delete *.tmp.m4a and *.npy.tmp under library/ and cache/ (D-036).<br/>Before any worker starts: it could delete a file being written
    M->>M: ctx.tokens.token(): read <data>/server-token, or make it (--new-token: make a new one) (D-037)
    M->>M: phone_addresses(--advertise): the default (local) address first, then the others, for mDNS. The console shows only the page URL, the addresses and their QR codes are on the page
    M->>Z: register _epub2ear._tcp.local. (every IPv4 address, port, path=/api/v1)
    Note over M,Z: on failure: print a hint and keep running without mDNS.<br/>With --host 127.0.0.1: no addresses, mDNS or QR code (D-066)
    M->>V: run create_app(ctx) on 0.0.0.0:port, or 127.0.0.1:port with --host (timeout_graceful_shutdown = 1 s)
    Note over M,V: with --open: once uvicorn listens, a daemon thread opens the page (D-064).<br/>If the port is taken: nothing opens, exit code 3
    V->>V: lifespan: ctx.start() loads the drafts (cleaning → error, queued/converting → review, resume on approve),<br/>then starts the two workers. It stops nothing at shutdown (D-036)
    P->>V: scan the QR code: http://<address>:<port>/#token=… (see 4b)
    P->>V: GET /api/v1/info (check api_version), GET /api/v1/books … with Authorization: Bearer <token>
    Note over P,Z: mDNS discovery (M4+) finds the address, the token still comes from the QR code
    Note over M,V: Ctrl+C: stop accepting, open requests (a chapter download) get 1 s, then are cut off,<br/>daemon worker threads stop with the process
    V-->>M: shutdown
    M->>Z: unregister + close
```

### 4c. Upgrading an older library, once (D-059)

With the server stopped: `python -m desktop.tts.migrate_library`, then the same with `--apply`.

```mermaid
flowchart TD
    A(["for each library/&lt;book_id&gt;/book.json"]) --> B{can it be read?}
    B -- no --> X["report it, leave it as it is<br/>(the run ends with exit code 1)"]
    B -- yes --> C{"format 2?"}
    C -- yes --> S([nothing to do])
    C -- no --> D["work out what is missing:<br/>number, size and time from the audio file,<br/>null for what isn't known"]
    D --> E["print what is added"]
    E --> F{"--apply?"}
    F -- no --> T([dry run: nothing written])
    F -- yes --> G["back up the original byte for byte<br/>backups/book-json-v1/&lt;book_id&gt;/<br/>(never replaces a backup)"]
    G --> H(["write book.json atomically,<br/>audio untouched"])
    D -. any error .-> X
    G -. any error .-> X
```

### 4b. Pairing a phone (D-037)

```mermaid
sequenceDiagram
    actor U as User
    participant W as Web page on the PC (loopback: no token needed)
    participant API as /api/v1 (auth.require_pairing)
    participant P as Phone (browser, or the app in M4)

    W->>API: GET /info → urls: [{address, adapter, url, pair_url, qr_svg}], the default (local) address first
    W->>W: show the QR code of the remembered or first address
    opt the phone uses another network (e.g. ZeroTier)
        U->>W: click "10.251.93.75 ZeroTier Virtual Port" → switch to its QR code (no request)
        U->>W: or type an address → Show QR
        W->>API: GET /qr?address=… → Address (400 for a bad address, shown under the field)
    end
    U->>P: scan the QR code: http://<address>:<port>/#token=<token>
    P->>P: page keeps the token (localStorage) and removes it from the address bar
    opt in a browser, on every page load (D-067)
        P->>API: POST /session with Authorization: Bearer <token>
        API-->>P: an HttpOnly cookie, only for files: <audio>, <img> and downloads send it
    end
    P->>API: every other request, and all of the app's: Authorization: Bearer <token>. Never ?token=
    API-->>P: 200 (a wrong or missing token: 401 "Pair this device: scan the QR code shown on the PC")
    Note over API,P: epub2ear-server --new-token: every phone has to scan again
```

### 4e. Before a request's body is read (`server/limits.py`, D-066)

```mermaid
flowchart TD
  R["Request under /api/v1/"] --> P{"From the PC's own page,<br/>or with the token?"}
  P -- no --> E1["401 not_paired, nothing read"]
  P -- yes --> L{"Content-Length over<br/>--max-upload-mb?"}
  L -- yes --> E2["413 too_large, nothing read"]
  L -- "no, or none (chunked)" --> F["FastAPI reads the body into a temporary file,<br/>each part is counted"]
  F -- "over the limit" --> E3["Stop reading, close the temporary file,<br/>413 too_large instead of FastAPI's 400"]
  F -- "all read" --> D["require_pairing (D-037), then the route"]
```

### 4a. What a Ctrl+C at any point leaves behind (D-036)

| Interrupted while… | On disk afterwards | Next start / next run |
|---|---|---|
| synthesizing a sentence | at most `<key>.npy.tmp` (never a half `<key>.npy`) | the temp file is deleted at start; the sentence is made again |
| ffmpeg writing a chapter | `chNNN.tmp.m4a`; `book.json` lists only finished chapters | deleted at start (and never counted in the book's size); the chapter is encoded again from cached sentences |
| writing `book.json` | the previous `book.json` (written via `book.tmp` + rename, D-008) | unchanged |
| cleaning a book | the draft in `cleaning` | the draft is marked failed: upload again |
| converting | the draft in `queued`/`converting` | the draft is back in review; approving again resumes from the cache |
| a client downloading a chapter | nothing (read-only) | the client resumes with HTTP Range |
| downloading Kokoro v1.1-zh | a `*.incomplete` file in its cache folder | not installed: Install again downloads it again (D-044) |

### 4d. Install, update and start on Windows (D-064)

```mermaid
flowchart TD
  I["install.ps1 (again after each git pull)"] --> C["Check only: Python or the existing .venv, ffmpeg, GPU,<br/>torchvision, and what runs from .venv"]
  C -- "any problem" --> L["List every problem, change nothing, exit code 1"]
  C -- "-CheckOnly" --> OK["Ready, nothing changed"]
  C -- ready --> V["Make .venv if there is none"]
  V --> T{"NVIDIA GPU,<br/>without -Cpu?"}
  T -- yes --> G["torch 2.6.0+cu124 (cu124 index)"]
  T -- no --> P["torch 2.6.0 (CPU index)<br/>An installed CUDA build stays"]
  G & P --> R["pip install -r requirements.txt<br/>(versions from constraints.txt)"] --> E["pip install -e ."]
  E --> K{"Same torch build? pip check?<br/>epub2ear-server --help?"}
  K -- no --> F["Stop and say which step failed"]
  K -- yes --> D["Done: says whether PyTorch can use the GPU"]
  V & G & P & R & E -. "a step fails" .-> F
  S["start.bat (double-click)"] --> X{".venv there?"}
  X -- no --> M["Says to run install.ps1"]
  X -- yes --> O["python -m desktop.server --open, with its options"]
  O -- "exit code not 0" --> W["Window stays open with the error"]
```

## 5. An engine's assets in Settings (D-052)

Every engine's models and voices go through the same calls, and so does the Chinese OCR (D-056). The page knows no
engine: it draws one box per asset group from `/engines/{id}/assets`, first for the OCR owners in `/info`'s
`ocr_assets`, then for the speech engine in use. Each owner has its own boxes, refresh timer and error, so a slow
delete in one never holds up or redraws another. A DELETE also starts a refresh after 1.5 s, which shows `removing`
while the request is still open; an answer older than the latest request is dropped.

```mermaid
sequenceDiagram
    actor U as User (PC's page)
    participant UI as app.js refreshAssets() / changeAsset()
    participant API as /api/v1/engines/{id}/assets
    participant S as server/assets.py
    participant E as the AssetOwner (a Backend, or ocr/assets.py)

    UI->>API: GET
    API->>S: groups(id): an OCR owner, else the backend in use, else create(id, paths)
    S->>E: asset_groups()
    E-->>UI: groups: kind download or toggle, i18n keys, rows
    U->>UI: Download, or tick a toggle row
    UI->>API: POST /{asset}
    S->>E: install_asset(): a download runs in a background thread<br/>AssetRefused 400, AssetBusy 409, AssetNotFound 404
    loop every 1.5 s while a row is installing or removing
        UI->>API: GET → installing or removing, status_key, done_bytes
    end
    UI->>UI: the speech engine's installed or ticked set changed → loadInfo(): the voice lists follow
    U->>UI: Delete (confirm when the group asks), or untick
    UI->>API: DELETE /{asset}
    S->>S: a queued or running job reads with one of the asset's voices,<br/>or a scan in one of its scan_languages is being cleaned → 409
    S->>E: delete_asset(): deletes the files and unloads what it had loaded
```

### 5a. Optional Kokoro v1.1-zh: better Chinese voices (D-044)

Kokoro's `models` group, asset `kokoro-v1.1-zh`:

```mermaid
sequenceDiagram
    actor U as User (PC's page)
    participant API as /engines/kokoro/assets
    participant M as kokoro.zh_model (ZhModel)
    participant T as KokoroBackend (shared, D-031)

    U->>API: POST /kokoro-v1.1-zh
    API->>M: install(): background thread, hf_hub_download(config.json, kokoro-v1_1-zh.pth)<br/>into models/huggingface/
    loop every 1.5 s while installing
        U->>API: GET → installing (done_bytes stays 0 with xet: "Downloading…")
    end
    M-->>API: installed
    U->>API: GET /info → languages.zh = zf_001 … zm_100, default zf_001
    Note over T: first sentence of a v1.1-zh voice loads its KModel<br/>next to v1.0's, English stays on v1.0
    U->>API: DELETE /kokoro-v1.1-zh (409 while a queued/running job uses one of its voices)
    API->>M: delete the model folder → Chinese is v1.0's 8 voices again
    API->>T: unload(v1.1-zh repo)
```

## 6. Picking the speech engine (D-045)

```mermaid
sequenceDiagram
    actor U as User (PC's page)
    participant UI as app.js: "Speech engine" box
    participant API as /api/v1/settings/tts
    participant S as server/speech.py
    participant B as tts/backend.py

    Note over S,B: at start, chosen(): --tts, else EPUB2EAR_TTS,<br/>else settings.json "tts", else kokoro
    UI->>API: GET → {backend, backends, fixed_by}
    alt fixed_by is --tts or EPUB2EAR_TTS
        UI->>UI: dropdown disabled, "Set with --tts when the server started."
    else
        U->>UI: pick another engine
        UI->>API: PUT {backend}
        API->>S: choose(): 400 unknown, 409 while a conversion is queued or running
        S->>B: unavailable(name): Azure without its key → 400 with the reason (D-048)
        S->>B: create(name, paths), voices(): Azure fetches its voice list, a rejected key → 400
        S->>B: the old backend's unload()
        S->>B: save_setting(settings.json)
        UI->>UI: loadInfo() and showAssets(): voices, labels, the note and the asset boxes follow the new engine
    end
```

### 6a. One sentence with Azure AI Speech (D-048)

```mermaid
flowchart TD
    A["CachedSynth(text)"] -- "cached .npy" --> Z(["audio, nothing sent"])
    A -- miss --> B["AzureBackend.synth()<br/>SSML: voice, prosody rate from speed"]
    B --> C["POST https://&lt;region&gt;.tts.speech.microsoft.com/cognitiveservices/v1<br/>key in a header, raw-24khz-16bit-mono-pcm"]
    C -- 200 --> D["int16 → float32 at 24 kHz"] --> E(["saved to the cache, stitched by build.py"])
    C -- "429 / 5xx / network" --> F{"try 5 of 5?"}
    F -- no --> G["wait Retry-After, else 1, 2, 4 s"] --> C
    F -- yes --> X(["AzureError: the job fails, the cache keeps what was made"])
    C -- "401 / 403" --> Y(["AzureError: key rejected for the region"])
```

The voice list comes from `GET /cognitiveservices/voices/list` once and is kept for 7 days in
`cache/azure-voices-<region>.json`. When a refetch fails, the saved list is used.

### 6b. Piper: download a voice, then switch (D-050)

```mermaid
sequenceDiagram
    actor U as User (PC's page)
    participant UI as app.js: "Piper voices" box (section 5)
    participant API as /api/v1/engines/piper/assets
    participant V as piper.voices (PiperVoices)
    participant P as PiperBackend

    Note over UI: Piper can be picked once the piper package is installed<br/>(pip install -r requirements-piper.txt, restart)
    U->>UI: pick Piper under Speech engine (section 6)
    UI->>API: GET → one download group: catalog + own voices (no groups without the package)
    Note over UI: with no voice: "No Piper voice yet", converting is refused (400)
    U->>UI: Download (a voice)
    UI->>API: POST /{voice} (409 while another voice downloads)
    API->>V: install(): background thread, hf_hub_download(.onnx, .onnx.json)<br/>into models/huggingface/
    loop every 1.5 s while downloading
        UI->>API: GET → installing, done_bytes
    end
    UI->>UI: the downloaded set changed → loadInfo(): the voice lists show it
    Note over P: first sentence of a voice: PiperVoice.load(model, CPU)<br/>pinyin voices first fetch g2pW into models/piper/g2pW/
    U->>UI: Delete (confirm)
    UI->>API: DELETE /{voice} (409 while a job uses it, 400 for an own voice)
    API->>V: delete its two files
    API->>P: unload(voice)
```

One Piper sentence: `length_scale = voice's length_scale / speed`, no peak normalization, chunks joined, Chinese
text simplified first, own voices at another rate interpolated to 22050 Hz. The result is cached and stitched by
`build.py` like any backend's.

## 7. Voice names (D-046)

```mermaid
flowchart TD
    A(["python -m desktop.tts.voice_traits<br/>(by hand, GPU)"]) --> B["each voice reads 3 fixed sentences"]
    B --> C["median F0 of voiced frames,<br/>syllables per second of speech"]
    C --> D["rank: pitch within model+language+gender,<br/>pace within model+language"]
    D --> E["lowest third low/slow, highest high/fast,<br/>middle no word"]
    E --> F[("voice_traits.json (committed)")]
    F --> G["KokoroBackend: Voice.traits"]
    G --> H["GET /info: languages[].voice_details"]
    H --> I["web voiceLabel(), app ConvertRules.voiceLabel():<br/>Nicole · American woman, deep, calm (af_nicole)"]
```
