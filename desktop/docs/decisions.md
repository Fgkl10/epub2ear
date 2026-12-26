# Desktop component: decision log

Each entry records why a design choice was made. Entries D-001 to D-012 were written after M1–M3
and reconstructed from the code and its comments. Add new entries at the bottom and never
renumber old ones. If a decision is reversed, add a new entry that supersedes the old one and
mark the old one `Superseded by D-xxx`.

Template:

```
## D-NNN Title
Status: Accepted | Superseded by D-xxx · Milestone: Mx
Context: what problem or constraint forced a choice
Decision: what we chose
Why: reasons, alternatives rejected
Consequences: trade-offs we accept
```

## Index

One row per entry, in both files; add a row when you add an entry. "Parts" names the subpackages the decision
touches, so decisions about one part can be found without reading the whole log. "Relation" shows how an entry
changes another. "File": *here* entries are below; settled entries that are unlikely to change are in
[`decisions-archive.md`](decisions-archive.md) and still in force. New entries go here. Search this table for a
keyword, then read only that entry.

| ID | Title | Parts | Relation | File |
|---|---|---|---|---|
| D-001 | Local TTS with Kokoro-82M | tts | | here |
| D-002 | Synthesize one sentence at a time for exact timestamps | tts | | here |
| D-003 | Gap ownership: end_ms equals the next start_ms | tts | | [archive](decisions-archive.md) |
| D-004 | pysbd segmentation, 350-character cap | core | | here |
| D-005 | Uniform `Book` model | core | Extended by D-061 (AZW3, MOBI) | here |
| D-006 | One m4a per chapter, AAC 64 kbps mono | tts | | [archive](decisions-archive.md) |
| D-007 | Per-sentence disk cache for resumable builds | tts | | [archive](decisions-archive.md) |
| D-008 | Write the manifest after every chapter | tts | | [archive](decisions-archive.md) |
| D-009 | `book_id` = title slug + file hash | tts | | [archive](decisions-archive.md) |
| D-010 | Single-worker in-memory job queue | server | | [archive](decisions-archive.md) |
| D-011 | LAN discovery via mDNS plus a QR code | server | | [archive](decisions-archive.md) |
| D-012 | Dependency-free single-file web UI | web | | [archive](decisions-archive.md) |
| D-013 | CI with a lighter dependency set | tests, CI | Extended by D-060 (ruff, mypy), D-064 (pinned versions), D-065 (smoke test); amended by D-062 (systems, Python versions) | [archive](decisions-archive.md) |
| D-014 | Synthetic EPUB fixtures built at test time | tests | | [archive](decisions-archive.md) |
| D-015 | Lenient HTML parser for XHTML | core | | [archive](decisions-archive.md) |
| D-016 | Skip EPUB front matter | core | Amended by D-042 (Chinese titles) | [archive](decisions-archive.md) |
| D-017 | `--chapters` conversions go to their own folder | tts | Amended by D-035 | [archive](decisions-archive.md) |
| D-018 | Refuse unsupported languages, judged from the text | core, tts | Amended by D-042 (Chinese) | here |
| D-019 | Clean every book into a standard EPUB | core, server | Web part superseded by D-029; extended by D-061 (AZW3, MOBI) | [archive](decisions-archive.md) |
| D-020 | Cut chapters only at confirmed headings | core | Refined by D-024, D-025 | here |
| D-021 | Scanned PDFs read with docTR (optional) | ocr | Extended by D-030, D-054, D-064 (pinned versions) | [archive](decisions-archive.md) |
| D-022 | Quiz answers read right after each question | ocr | | [archive](decisions-archive.md) |
| D-023 | OCR word fixes by rules and a word list | ocr | | [archive](decisions-archive.md) |
| D-024 | A nested TOC's top level is the chapter list | core | Refines D-020 | here |
| D-025 | Cut fewer rather than too many | core | Refines D-020, D-024 | here |
| D-026 | Note-reference links stripped from running text | core | | [archive](decisions-archive.md) |
| D-027 | Footnote paragraphs removed | core | Extends D-025, D-026 | [archive](decisions-archive.md) |
| D-028 | Model caches live inside the project | tts, ocr | Amended by D-044 (jieba, v1.1-zh) | [archive](decisions-archive.md) |
| D-029 | Cleaning is its own step on the website | server, web | Supersedes the web part of D-019 | [archive](decisions-archive.md) |
| D-030 | OCR mode, Clean and Convert pages | ocr, server, web | Extends D-021, D-029; extended by D-054 | [archive](decisions-archive.md) |
| D-031 | One TTS model for both voice languages; voice samples | tts, server | Amended by D-043, D-044 | here |
| D-032 | Backend, JSON API v1 and web page as layers | server, web | Changes routes of D-029 to D-031; routes in [api.md](api.md) | here |
| D-033 | Subpackages and one-way imports | all | Amended by D-056 (`desktop/paths.py`); extended by D-060 (private names), D-063 (the package's version); amended by D-079 (`core` and OCR) | [archive](decisions-archive.md) |
| D-034 | Per-chapter download with a readable name | server, web | Amended by D-074 (a zip of the whole book) | [archive](decisions-archive.md) |
| D-035 | Choose chapters; add them to one library entry | tts, server, web | Amends D-017; older books amended by D-059 | here |
| D-036 | Safe to stop with Ctrl+C | tts, server | | [archive](decisions-archive.md) |
| D-037 | Pairing a phone: token and address choice | server, web | Extended by D-066 (checked before the body is read, `--host`); amended by D-067 (`?token=` removed) | here |
| D-038 | Cancel a conversion, chapter versions | tts, server, web | Older books amended by D-059 | here |
| D-039 | Web reader: sentence buttons and text size | web | same rules as android A-015 | here |
| D-040 | Web page in English, Simplified and Traditional Chinese | web | android A-017 | here |
| D-041 | README in three languages; MIT license | repo | exception to "everything in English"; checked by DOC-03; amended by D-069 (shorter READMEs, user guide) | here |
| D-042 | Chinese books: detection, cleaning rules, sentences | core | Amends D-018, D-016; older books amended by D-059; TXT encodings amended by D-071 | here |
| D-043 | Voices by language: two pickers, fallback, Chinese pronunciation | tts, server, web | Amends D-031; android A-021; amended by D-078 (who picks the voice) | here |
| D-044 | Optional Kokoro v1.1-zh for better Chinese voices | tts, server, web | Amends D-031, D-028 | here |
| D-045 | TTS behind a backend interface; a setting picks the backend | tts, server, web | Amends D-031 | here |
| D-046 | Voice names from measured pitch and pace | tts, server, web | android A-022 | here |
| D-047 | Voice samples: "Preparing sample…", cancel, delete the saved ones | server, web | android A-023 | here |
| D-048 | Azure AI Speech as a second, opt-in backend | tts, server, web | Amends D-001, D-045 | here |
| D-049 | Cleaned books wait on the Convert page; voice picked there; ⚙ Settings button | web | Amends D-030; its rules moved to the server by D-057 | here |
| D-050 | Piper as a third, optional local backend; voices downloaded in Settings | tts, server, web | Amends D-045; extended by D-064 (pinned versions) | here |
| D-051 | Settings picks which Kokoro voices the lists offer | tts, server, web | Amends D-043, D-046 | here |
| D-052 | Engines own their code: discovered, with generic Settings assets | tts, server, web | Amends D-044, D-045, D-050, D-051; removes their routes; amended by D-056 | here |
| D-053 | Renamed to epub2ear; old commands and variables still work | all, repo | Amends D-033 (command names); android A-024 | here |
| D-054 | Chinese scanned PDFs: PaddleOCR in its own venv, the user picks the OCR language | ocr, core, server, web | Extends D-021, D-030; closes ZH-G01 (D-042); android A-026 | here |
| D-055 | Chinese OCR installed and removed from Settings | ocr, server, web | Extends D-054; routes amended by D-056 | here |
| D-056 | One context made at start, `service.py` split; the Chinese OCR is an asset owner | all | Amends D-032, D-033, D-052, D-055; removes `/ocr/zh`; extended by D-063 (`desktop/version.py`) | here |
| D-057 | The server owns the convert rules, statuses and error codes | server, web | Amends D-032 (errors), D-049 (`defaultChapters()`); android A-028; extended by D-066 (`too_large`), D-078 (the voice for a language) | here |
| D-058 | Replacing `book.json` waits for a reader (Windows) | core, tts | Extends D-008; extended by D-059 (reads) | here |
| D-059 | One `book.json` format, and a one-time upgrade | tts, server, core | Amends D-035, D-038, D-042 (older books); extends D-058 | here |
| D-060 | ruff and mypy in CI, and no private names across modules | all | Extends D-013, D-033; amended by D-062 (where CI runs them), D-064 (pinned versions), D-076 (`server` is checked too) | here |
| D-061 | AZW3 and MOBI unpacked into a temporary EPUB | core, server, web | Extends D-005, D-019; uses D-020, D-024; android A-032 | here |
| D-062 | CI on Windows and Ubuntu, with Python 3.10 and 3.12 | tests, CI | Amends D-013, D-060; extended by D-065 | here |
| D-063 | One version number, from the git tags | server, web, CI | Extends D-033 (`pyproject.toml`), D-056 (`desktop/version.py`); android A-033 | here |
| D-064 | `install.ps1`, `start.bat`, `--open` and pinned package versions | install, server, CI | Extends D-013, D-021, D-050 (pins); amends D-060 (CI's packages are pinned); extended by D-066 (`--host` with `--open`) | here |
| D-065 | A smoke test with the real Kokoro, run by hand | tests | Extends D-013, D-062 | here |
| D-066 | `--host`, an upload limit, pairing checked before the upload is read; plain HTTP stays | server, web | Extends D-037, D-057 (`too_large`), D-064 (`--open`) | here |
| D-067 | The token is never in a URL the server reads: a cookie for browser files, a header in the app | server, web | Amends D-037; extended by D-074 (one more path); android A-035 | here |
| D-068 | Dependabot for the actions and the app's libraries, not for Python | CI, android | Related to D-062 (required check), D-064 (Python pins), android A-002, A-020 | here |
| D-069 | Short READMEs; a user guide in three languages; developer docs only in English | repo | Amends D-041; checked by DOC-03, DOC-04 | here |
| D-070 | The PC stays awake while a book is cleaned or converted (Windows) | server | Related to D-010, D-029 (the two workers) | here |
| D-071 | TXT encodings: GB18030, Big5 or cp1252, by how many characters are common | core | Amends D-042 | here |
| D-072 | The page loads the library again only when a status or a chapter count changes | web | Related to D-049, D-057 | here |
| D-073 | The page's behavior is tested with Node and a small fake page, without npm packages | tests, web, CI | Related to D-013, D-062 | here |
| D-074 | Download a whole book as a zip, made while it is sent | server, web | Amends D-034; extends D-067 | here |
| D-075 | Browsers check for new page files on every load | server, web | Related to D-074 | here |
| D-076 | mypy checks the server too | server, CI | Amends D-060 | here |
| D-077 | The library list reads a `book.json` again only when it changed | server | Related to D-058, D-072 | here |
| D-078 | The server picks the voice for a language | server, web | Extends D-057; amends D-043; android A-037 | here |
| D-079 | `core` is given the function that reads scanned PDFs | core, ocr, server | Amends D-033 | here |

---

## D-001 Local TTS with Kokoro-82M
Status: Accepted · Milestone: M1
**Context:** Books are long (hundreds of thousands of words). Cloud TTS costs scale per character, and
the book text would leave the machine.
**Decision:** Run Kokoro-82M locally through the `kokoro` package, on CUDA when available and on the CPU otherwise.
**Why:** It is free to run, private, and offline. Its English quality is high for its size, and 82M parameters fit easily on a
consumer GPU.
**Consequences:** It needs PyTorch and a GPU for reasonable speed. It supports English voices only (American `a*`, British `b*`).
The first run downloads the model from Hugging Face.

## D-002 Synthesize one sentence at a time for exact timestamps
Status: Accepted · Milestone: M2
**Context:** The player must highlight the sentence being read and let the user tap a sentence to seek.
**Decision:** Call TTS once per sentence and stitch the results. The timestamp of each sentence is its sample offset.
**Why:** The timestamps are exact by construction, so no forced-alignment model (e.g. aeneas/WhisperX) and
no extra dependency or error source are needed.
**Consequences:** Prosody does not flow across sentence boundaries. There are more TTS calls, each with some overhead.
Segmentation quality directly drives both audio and highlight quality (see D-004).

## D-004 pysbd segmentation with a 350-character cap and punctuation-only merging
Status: Accepted · Milestone: M2
**Context:** A naive split on `.` breaks on "Mr.", ellipses, and quotes. Very long sentences give coarse highlighting and
worse TTS quality. Fragments like `* * *` produce empty or odd audio.
**Decision:** Use pysbd (`clean=False`). Split sentences over 350 chars at the last soft break (`, ; : — – ( )`)
in the second half of the window, falling back to the last space and then to a hard cut. Attach fragments with no
letters or digits to the previous sentence, or drop them if they open a paragraph.
**Why:** pysbd is rule-based and fast, and it handles abbreviations and quotes well. `clean=False` keeps the text faithful.
**Consequences:** Segmentation is English-only. A hard cut can split a word in the rare case of 175+ characters without a space.

## D-005 Uniform `Book` model with paragraph-per-line chapter text
Status: Accepted · Milestone: M2
**Context:** EPUB, PDF, and TXT expose structure differently.
**Decision:** Every loader produces `Book(title, author, chapters[Chapter(title, text)], cover)`, where
`text` has one paragraph per line. Chapters shorter than 40 chars are dropped.
**Why:** Downstream code (segmentation, build) stays format-agnostic. The 40-char floor removes cover pages and blank
separators that would become near-empty chapters.
**Consequences:** Since D-019, "one file = one chapter" holds by construction for cleaned books. The
normalizer writes exactly one XHTML file per chapter. Format-specific chapter heuristics live only in `parse.py`:
- EPUB: chapters follow the spine, with front matter skipped (D-016). Titles come from the TOC, then the first heading.
- PDF: chapters come from the level-1 outline, falling back to 15-page parts. The cover is a render of page 1.
  Scanned PDFs skip this: `normalize` rebuilds them from OCR (D-021, D-022).
- TXT: chapters come from heading lines ("Chapter N", "Part", "Prologue", …), falling back to ~20k-char parts. The encoding is tried as UTF-8, UTF-16, cp1252, then latin-1.

## D-018 Refuse books in languages the voices can't speak, judged from the text
Status: Accepted, amended by D-042 (Chinese is detected and accepted too) · Milestone: M3
**Context:** All voices are English (`a*`/`b*`), and the sentence splitter is English-only. A Hungarian book
would be read with English pronunciation. Internet books often have wrong `dc:language` metadata (the
Hungarian Kokology's chapter files say `lang="en"` while its OPF says `hu`), and PDF/TXT usually have none.
**Decision:** `language.check_language` samples up to 400 words from each of about 6 chapters spread across the book,
and computes the share that are common English function words. Below 0.15 it raises `ValueError` naming the metadata
language (if any) and `tts.SUPPORTED_LANGUAGES`. Under 100 sampled words, the book is accepted, because there is too little to judge.
`build_book` calls it right after loading, before any TTS or file writes.
**Why:** It needs no new dependency, and the measured separation is wide. English is 0.32 (noisy OCR scan) to 0.44, while Hungarian
is 0.00 and German/French/Spanish/Dutch prose 0.00 to 0.08. Words common in other languages ("a", "i", "is", "in")
are excluded. The text decides because metadata is unreliable.
**Consequences:** Only English versus not-English is detected, with no identification of the actual language. A wrongly refused English book can be
forced through with the CLI flag `--ignore-language` (LANG-07). The web UI has no override. Adding a language means adding voices and a detector for it.

## D-020 Chapters are cut only at headings confirmed in the text
Status: Accepted · Milestone: M3
**Context:** In Smart Notes, TOC and contents-page anchors are page markers (`#page_76`) from the print edition,
not chapter starts. "12 Develop Ideas" points mid-list on the page where chapter 12 begins. The navigation TOC
missed chapters 5 and 9, and the book's own contents page listed all of them.
**Decision:** Candidates come from the navigation TOC plus links on contents pages (≥5 contents entries making up ≥60% of the
page; an entry is a paragraph of at most 150 chars whose text is ≥80% link text into another file, so endnotes
that open with a backlink are not mistaken for a contents page). Links in one paragraph sharing an href are joined, as when one title is split over two links. Candidates are
dropped if implausible (over 120 chars, fewer than 3 letters, lowercase first letter, ending in a glued footnote number
like `)11`) or if they are an `N.M` subsection of an existing chapter `N`. A whole-file entry cuts at the
file start, unless the file is a contents page or listed in the guide as front matter. Otherwise the cleaner
searches from the anchor for a block whose opening element, or first lines joined (up to 3), equals the
title. Unconfirmed candidates are ignored and reported. Entries with the same title are kept as separate chapters
when they land on different blocks. A spine file that opens with a real `<h1>`–`<h3>` also starts a chapter
even when the TOC leaves it out (sparse TOCs, TOCs listing only parts); Calibre's mid-text splits don't open
with h-tags, so they are unaffected. With no confirmed cut, it falls back to one chapter per file.
A heading that opens a paragraph gets its own line, so it is spoken with a pause. Part headings under 40 chars
are read with the next chapter.
**Why:** Text confirmation is also the junk filter, and nothing relies on Calibre class names (the test fixture
uses random ones). On the real books, Smart Notes gives Preface, Introduction, 1 to 14, Afterword and Appendix,
and Counselling for Toads comes out identical (16 chapters, same text).
**Consequences:** Text before the first confirmed chapter is removed as front matter, so a prologue missing from
the TOC would be dropped, though it is shown in the report. Footnote texts inside chapters are still read aloud. An empty file
(only labelled front matter) is skipped, so a TOC entry for it can't borrow the next file's start.

## D-024 A nested TOC's top level is the chapter list; its children are sections
Status: Accepted · Milestone: M3 · Refines D-020
**Context:** The Art of Game Design (publisher EPUB, one file per chapter) has 35 chapters, but the cleaner gave 647
pieces. Its TOC nests sections (and sub-sections) under each chapter, all pointing into the chapter's file, and D-020
treated every entry as a chapter. A second contents page, the "Table of Lenses", linked to boxes inside the chapters
and added more cuts. The chapter titles were also lost: the TOC says "1 In the Beginning, There Is the Designer" while
the page prints "CHAPTER ONE" over "In the Beginning, There Is the Designer", so the entry never matched, and the h-tag
rule named the chapter "CHAPTER ONE". The half-title page's own `<h1>` ("Tenth Anniversary") became a chapter, and
"Copyright Page" was not a known front-matter title. One "missing" section, "Problem #3", is printed as body text with
no heading or TOC entry in the source; its text was there, inside the "Problem #2" piece.
**Decision:**
- With a nested TOC, candidates are its top-level entries plus nested entries that open a file of their own (no
  anchor, or an anchor on the file's first block), which is how chapters sit under part titles. Other nested entries
  are sections and stay inside their chapter. Contents-page links are not used, since the nested TOC already gives the
  structure. A flat TOC works as before (D-020), including contents-page links.
- Matching a title to a heading ignores one leading label on either side: "chapter/part/book" plus a word, or a bare
  number. "1 In the Beginning" matches "CHAPTER ONE" + "In the Beginning". The chapter keeps the TOC's title.
- Files that a TOC entry labels as front matter ("Half Title", "Copyright Page", "Dedication Page", "Cover") never
  start a chapter through the h-tag rule, and the front-matter titles gain those names.
**Why:** In a nested TOC the publisher already says what is a chapter and what is a section; splitting every section
off produces hundreds of 300-character "chapters" with no chapter names. Entries that open their own file are still
chapters, so books with parts at the top level keep their chapters (NORM-13). The other samples (Smart Notes,
Counselling for Toads) have flat TOCs and give the same chapters and text as before.
**Consequences:** The Art of Game Design gives 39 chapters: Hello, 1–35, Goodbye, Acknowledgments and Endnotes, with all
the text the old cut had except the half-title and copyright pages. Section headings are read inside the chapter,
each on its own line. A book whose nested TOC lists chapters as anchors inside one big file (a single-file book with
parts at the top) would now get only the parts as chapters; no sample has that shape (NORM-19, a known gap). Figure
labels ("FIGURE 1.1") and the Endnotes chapter are still read aloud (both removed by D-025).

## D-025 Cut fewer rather than too many: chapters are cut at the chapter heading level; endnotes and figure labels go
Status: Accepted · Milestone: M3 · Refines D-020, D-024
**Context:** D-024 fixed The Art of Game Design for its nested TOC, but the same book with a flat TOC (chapters and
sections side by side, as many books list them) would still give hundreds of pieces. The user asked to make the
cleaner general and stated the principle: "宁可少分一点也不要切得太碎" (rather cut a bit less than chop the book
into fragments). They also asked to drop the Endnotes chapter and the figure labels ("FIGURE" over "1.1", 145 in
that book).
**Decision:**
- **Chapter level.** The heading level chapters use is taken from the confirmed cuts that carry real text (at least
  `MIN_CHAPTER_CHARS`, not front or back matter). For a book with a file per chapter, it is the most common level among
  cuts that open a file; for a single-file book, it is the highest level with 3 or more such cuts, so a lone h1
  "Introduction" and "Epilogue" don't outrank twelve h2 chapters. Short part titles never set it.
- **Sections stay inside.** With a flat TOC, a mid-file cut on a heading below the chapter level is a section and
  stays in the chapter before it. So is a mid-file cut on no heading at all (a box, a `<p>` line), but only when most
  cuts are on headings: Calibre books put their chapters on `<p>` lines, and Smart Notes must keep its 14 chapters.
  A cut that opens a file is never dropped, because text before the first cut would be lost as front matter. The
  report lists what was kept inside.
- **h-tag rule.** A spine file opening with a heading below the chapter level no longer starts a chapter.
- **Back matter.** "Notes", "Endnotes", "End notes" and "Footnotes" join Bibliography, References and Index. They are
  removed in every format, not only EPUB.
- **Figure labels.** A line that is only a label ("Figure 2.1", "Fig. 4b", or "FIGURE" over "17.3a") is removed in
  every format, and the count is shown in the report. A label followed by a caption or prose ("Figure 17.4 shows…")
  stays.
- An already-cleaned `.std.epub` is left as it is, so edits made in Sigil survive.
**Why:** A heading level is a general signal, set by the publisher, that does not depend on any one book's titles. When
unsure, merging keeps the listening order and loses nothing; an extra cut adds a tiny "chapter" with no name. Endnotes
read in a row are meaningless as audio, and figure labels point at pictures the listener cannot see.
**Consequences:** The Art of Game Design gives 38 chapters, and still 38 when its TOC is flattened; the only text removed is
the Endnotes chapter and the 145 labels. Smart Notes and Counselling for Toads give the same chapters and text as before.
A single-file book whose parts carry intro text (3 or more) is cut by part only, a deliberate under-split. In-text note
references ("…as Jung showed.12") are still read aloud and now point at notes that are not read (NORM-11; removed by D-026).

## D-031 One TTS model for both voice languages; cached voice samples
Status: Accepted, amended by D-043 (a Chinese pipeline on the same model) and D-044 (an optional second model) · Milestone: M3
**Context:** The user wants to hear each voice before choosing one. A sample needs the TTS model, which may be busy
with a conversion in the other voice language; before, the server reloaded the whole model whenever the language
(American a / British b) changed, which would also break a running conversion.
**Decision:** `KokoroTTS` loads one `KModel` and makes a `KPipeline` per language on first use, passing the model in.
`synth(text, voice=None, speed=None)` runs under a lock, so a sample is made between two sentences of a conversion and
passes its own voice instead of changing the conversion's. `Jobs.model()` loads it once, under its own lock (not the
job-list lock, so loading never freezes the progress display). `GET /api/voices/{voice}/sample` reads one fixed
made-up sentence (~5 s), encodes it with `encode_m4a` into `cache/voice-samples/<voice>-<sha1(text)[:8]>.m4a` once,
and serves the file afterwards. The page has a ▶ button next to every Voice list.
**Why:** Sharing the model keeps one copy on the GPU and makes language switches free. Caching makes every later
click instant. The text hash in the file name means changing the sentence makes new samples without manual cleanup.
**Consequences:** The first ▶ of a session waits for the model to load (~10 s), and the first sample of each voice
~4 s (it downloads the voice file into `models/`). During a conversion a sample waits for the current sentence.
Samples are never deleted automatically (about 50 kB each).

## D-032 Backend, JSON API v1 and web page as separate layers in one server
Status: Accepted · Milestone: M3 · Changes the routes of D-029, D-030 and D-031
**Context:** The Android app (M4+) will do everything the web page does: upload, clean, review the report, approve,
follow the conversion, list the library and download audio. In `server.py` the domain logic (`Drafts`, `Jobs`,
library reading, voice samples) was mixed with the HTTP routes and raised `HTTPException`. The URLs had no version,
approve took HTML form fields, and the responses had no written schema. The page held its HTML, CSS and JS in one
file. The user wanted the backend and the frontend apart while keeping one server and one start command, and no
separate frontend project or build step.
**Decision:**
- **`service.py`** is the backend, with no FastAPI import. It holds `Drafts`, `Jobs`, the library functions and the
  voice samples. All input checks live there (voice, speed, OCR mode, file type), and refusals raise `Invalid`,
  `NotFound` or `Conflict`, each carrying its HTTP status.
- **`api.py`** is the JSON API, `APIRouter(prefix="/api/v1")`. Its routes are thin, and its Pydantic response models
  are the contract (`/openapi.json`, browsable at `/docs`). One exception handler turns a `ServiceError` into
  `{"detail": msg}`, the same shape FastAPI uses for its own errors.
- **`server.py`** builds the app, serves `/` and `/static`, advertises mDNS with `path=/api/v1`, and starts uvicorn.
- **`static/`** is `index.html`, `app.css` and `app.js`. The page only displays data and calls `/api/v1`.
- The routes follow resources:
  - `POST /drafts` replaces `/api/clean`, and `/api/convert` is dropped, since it is the same call with `auto=true`;
  - `POST /drafts/cleaned` replaces `/api/convert-std`;
  - the edited std is replaced with `PUT /drafts/{id}/std.epub`;
  - `GET /jobs/{id}` is new, so a client can follow one conversion.
- Uploads stay multipart; every other body is JSON. Approve takes `{voice?, speed?}`, and a field left out falls back
  to the choice made at upload.
- Downloads stay per file: the manifest lists each chapter's `.m4a`, fetched with HTTP Range. There is no zip.
- The old unversioned routes are removed rather than kept as aliases. This page was their only client.
- `EBOOK_AUDIO_DATA` (read by `build.ROOT`) moves `library/`, `cache/` and `drafts/` out of the project.
  `tests/conftest.py` sets it before anything is imported.
**Why:**
- A versioned prefix lets installed copies of the app keep working when the API changes: a breaking change goes into
  `/api/v2`, and `/info` reports `api_version` so the app can refuse a server it doesn't support.
- JSON bodies are what Android HTTP clients (Retrofit, Ktor) send by default.
- Per-file downloads resume chapter by chapter over flaky Wi-Fi, and a finished chapter plays while the rest is still
  downloading.
- With no HTTP in the backend, it can be tested and reused (the CLI, a later desktop app) without a server.
- `test_api01` pins the exact route list, so any change to the contract shows up as a failing test that has to be
  changed on purpose.
- The data-folder override fixes a real incident: a test server, and even importing the server module in a test run,
  shared and rewrote the drafts of the user's running server.
**Consequences:**
- Bookmarks or scripts that call `/api/...` must move to `/api/v1/...`.
- The page is still served by the same process, so the web UI and the API always match in version.
- A new endpoint needs a model in `api.py`, a line in `EXPECTED_ROUTES` and a test.
- There is still no authentication (D-011): the API is for a trusted home network.

*Follow-up (page only):*
- The Clean and Convert forms show their progress and errors under themselves instead of in pop-ups. A slow reply,
  such as a refused upload arriving after a tab switch, can then never look as if the other form sent it.
- An original book uploaded on the Convert page brings up "Clean it now?", which sends it to the Clean step.
- The OCR menu reads "OCR (PDF only)". Disabled controls are visibly greyed out in both themes, and a line explains
  that EPUB and TXT need no OCR.

## D-035 Choose which chapters to convert; they are added into the book's one library entry
Status: Accepted · Milestone: M3
**Context:** Approve on the web page always converted the whole book. The CLI's `--chapters` (D-017) writes a
separate `-ch<spec>` test folder, so converting a book a few chapters at a time made one library entry per batch.
The user wanted to tick chapters on the Review page and add them to the same book, converting more later.
**Decision:**
- **Web page and API.** Each chapter on the Review page has a checkbox, and `POST /drafts/{id}/approve` takes
  `chapters`, a list of 1-based numbers (null means all).
  - The chosen chapters go into `library/<book_id>/` with `build_book(..., merge=True)`. A chapter converted before
    is replaced; all the others are kept.
  - `book_id` is computed at approval, so the library can say "converting" while the job is still queued.
- **Numbering.** Chapters keep their number in the cleaned book.
  - In `book.json` each chapter has `number`, and its audio is `ch{number-1:03d}.m4a`. It is shown in the reader and
    used in download names (this changes D-034's position numbering).
  - Books from before D-035 have no `number` (since D-059 the one-time upgrade adds it): it comes from the audio name for a full book, which stays exact when an
    empty chapter was skipped. Position + 1 would be off by one there, and a merge would overwrite the wrong file.
- **Voice.** Each chapter records its own `voice` and `speed`.
  - The Review page defaults to the library book's voice and speed.
  - When the user picks another voice while converted chapters stay, a line warns that the book will mix voices. It
    doesn't block.
- **Edited chapters.** Each chapter stores `text_sha1`. On Review, a converted chapter whose cleaned text has
  changed since (a Sigil edit) is not marked "converted", so it is ticked again by default. A chapter with no hash
  (older books) counts as converted.
- **Default ticks.** Every chapter not converted yet. After an interrupted or failed run, only that run's chapters
  that are still missing (`last_chapters` on the draft, cleared by a Sigil upload).
- **Cache.** Merged runs share `cache/<book_id>/`. A run that succeeds deletes only its own chapters' sentences. The
  whole folder goes when the book is complete. Without this, finishing chapter 9 would wipe the cache of an
  interrupted run of chapters 3–6, and that run could no longer resume.
- **`complete`** now means "every chapter with text is converted". It used to mean "the run finished".
  - `chapters_total` and a `converting` flag (from the job queue) were added to `BookSummary`.
  - This is a deliberate change of meaning inside v1, against the rule in `api.py` that breaking changes go to
    v2. It is made in v1 because no Android client exists yet. For a full conversion the value is the same as
    before.
- **The CLI stays separate** (the user's choice). `--chapters` still writes the `-ch<spec>` test folder, so test
  conversions never touch the real book. Its files and numbers now use the original chapter numbers too.
**Why:**
- One entry per book matches how a listener thinks of it, and the library doesn't fill up with fragments.
- Original numbers keep a chapter's name, download name and audio file the same no matter which chapters were
  converted first.
- Per-chapter voice keeps the choice with the user: re-converting the whole book in one voice is one click
  ("all").
**Consequences:**
- Old `-ch` test folders get their numbers from the stored spec, so the user's `…-ch4` Kokology book now reads
  "Ch 04". If an empty chapter inside the spec was skipped, the spec and the folder don't line up, and the position
  is used. Checked read-only against the 3 real library books: `-ch1` → 1, `-ch4` → 4, the full book → 1–38.
- A Sigil edit that adds or removes chapters shifts the numbers. Chapters converted earlier keep their old number and
  audio. Only the `text_sha1` check flags them (as not converted), and they are not removed. Delete the book and
  convert again to start clean.
- No way yet to delete one chapter from a book.
- The default ticks after an interrupted run are covered by the API data (`last_chapters`) but were not clicked in a
  browser.

## D-037 Pairing a phone: a token in the QR code, and a choice of the PC's addresses
Status: Accepted · Milestone: M3 (wrap-up before M4)
**Context:**
- M4's Android app will be the second client of `/api/v1`. Until now anyone who could reach the port could list,
  download and delete books.
- The user's router has AP isolation, so the phone reaches the PC over **ZeroTier One**, not the local Wi-Fi.
  The old `lan_ip()` picked the default-route address (the Wi-Fi, 192.168.24.154), and the QR code pointed there.
- A PC can have several adapters: Wi-Fi, ZeroTier, other VPNs, Wi-Fi Direct.
**Decision:**
- **Token.** `server/auth.py` makes `<data>/server-token` (`secrets.token_urlsafe(24)`) at first start and reuses
  it. `ebook-server --new-token` replaces it, which unpairs every phone. The file is gitignored.
- A router-level dependency on `/api/v1` lets a request through in two cases:
  - it comes from the PC's own page: a loopback client (or TestClient's `testclient`) **whose `Host` is
    `localhost`, `127.0.0.1` or `[::1]` and whose `Origin`, if sent, is one of those too**. The client address
    alone isn't enough: a web page open in the PC's browser can send cross-site requests to localhost (a foreign
    `Origin`), or point its own domain at 127.0.0.1 by DNS rebinding and read `/info`'s token (a foreign `Host`);
  - it carries the token as `Authorization: Bearer <token>` or `?token=<token>` (**D-067 replaced the second with a
    cookie**).
  The query form is for URLs the browser loads by itself (`<audio src>`, `<img>`, download links), which can't
  send headers. Anything else gets 401 "Pair this device: scan the QR code shown on the PC". The comparison uses
  `secrets.compare_digest`.
- `/`, `/static/*`, `/docs` and `/openapi.json` stay open: they are the page and the contract, with no data.
  `/info` is protected because its QR codes hold the token.
- **QR code** = `http://<address>:<port>/#token=<token>`. The page reads the token from the hash, keeps it in
  `localStorage`, removes it from the address bar (`history.replaceState`), then sends the header on every `fetch`
  and adds `?token=` to src/href URLs (until D-067). The Android app reads the same QR code.
- **Addresses.** `server/network.py` lists the PC's IPv4 addresses with their adapter names (`ifaddr`), skipping
  loopback and link-local. The default stays the local (default-route) address, as before, unless
  `ebook-server --advertise <address>` or `EBOOK_AUDIO_ADVERTISE` names another. `/info.urls` lists every address,
  each with its own `pair_url` and QR SVG.
- **Home page.** Every address is a button under "Other addresses"; a click switches the QR code and the address
  text, without a request or a server restart. A field takes a typed address (host name, IPv4 or `[IPv6]`, optional
  `:port`); **Show QR** calls `GET /api/v1/qr?address=` for its QR code, and a bad value shows the 400 message under
  the field. The choice is remembered per browser by its full URL (a typed address can share its host with a
  listed one and differ only in the port).
- mDNS now registers every IPv4 address, not only the default one.
**Why:**
- A token in the QR code costs the user nothing: scanning it is the pairing step the phone needs anyway.
- Loopback needs no token: the PC's own browser is the owner, and the token file is readable on the PC anyway.
- ZeroTier gets no automatic preference (the user's choice): adapter names vary, and the default-route address is
  right for most setups. One click picks another address; the typed field covers addresses the PC doesn't list
  (a port forward, a DNS name).
**Consequences:**
- After this change, a phone or a bookmark without the token gets 401 until it scans the new QR code once.
- **Known limits:**
  - The server speaks plain HTTP. ZeroTier encrypts its traffic, but on a plain Wi-Fi network the token can be
    sniffed. The token guards against other devices on the network, not against someone watching it.
  - Every program on the PC itself is trusted (loopback with a local `Host`); web pages in its browser are not
    (`Host`/`Origin` check, AUTH-05).
  - Opening the page on the PC by one of its network addresses (not `localhost`) counts as another device: it
    needs the token like a phone.
  - The access log is off (`log_level="warning"`). Since D-067, the page and a current app don't put the token in the
    URLs they request, so it wouldn't show up there. An older app still does.
  - `GET /qr` doesn't check that the phone can reach the typed address.

## D-038 Cancel a conversion, chapter versions, no delete while converting
Status: Accepted · Milestone: M3 (wrap-up before M4)
**Context:**
- A conversion could only be stopped by stopping the server.
- Since D-035 a re-converted chapter keeps its `chNNN.m4a` name. An offline copy on the phone (M4) can't tell from
  the name that it is stale.
- Deleting a book while its conversion ran was undefined (SRV-16): the worker could recreate the folder or fail.
**Decision:**
- **Cancel.** `build_book(..., cancel=threading.Event)` checks the event before each chapter and after each
  sentence, and raises `build.Cancelled`. The checks sit between sentences, so ffmpeg is never cut off and no
  `.tmp.m4a` is left.
  - `Jobs.cancel(job_id)`: a **queued** job becomes `cancelled` at once, and the worker skips it when it comes off
    the queue (both under the jobs lock). A **running** job gets its event set; the worker catches `Cancelled` and
    sets `cancelled`. An ended job → `Conflict` (409).
  - The draft goes back to review with "Cancelled: approve again to resume (finished chapters and sentences are
    kept)". Finished chapters stay in `book.json` (D-035) and the sentence cache stays, so approving again resumes.
    The server and the loaded model keep running.
  - Routes: `POST /jobs/{id}/cancel` and `POST /drafts/{id}/cancel` (the draft's own job; simpler for the phone),
    both returning the `Job`. `JobStatus` gains `cancelled`.
  - The page has a **Cancel** button on the draft card and on the job card while queued or running, with a
    confirmation.
- **Chapter versions.** Each chapter in `book.json` gets `size_bytes` and `updated_ms` (the `.m4a`'s mtime in epoch
  milliseconds), and `read_book()` fills both from the file for older books (since D-059, the one-time upgrade does). The phone compares them with its copy.
- **Delete while converting.** `delete_book()` raises `Conflict` ("cancel the conversion first") while the book is
  in `jobs.busy_books()`. `DELETE /books/{id}` documents 409.
- **"Converted N of M".** `GET /drafts` items now carry `converted` too (moved from `DraftDetail` to `Draft`). The
  draft card shows "converted 1 of 2" when some chapters are in the library. `Drafts.library_state()` computes it,
  cached per draft by the cleaned file's and `book.json`'s mtimes, because the page asks every 2 s.
**Why:**
- A cancel checked between sentences stops within one sentence (about 0.5 s live) and needs no process killing.
- Milliseconds, not seconds: two runs in the same second (tests, a quick re-convert of a short chapter) would look
  the same. Size and time together are cheap and need no hashing of the audio.
**Consequences:**
- A cancel that comes while the model loads or while the last chapter is being encoded takes effect only after that
  step (a few seconds).
- Cancelled jobs, like done ones, stay in `GET /jobs` until the server restarts (jobs live in memory).
- Checked live (real Kokoro, scratch data folder): cancel in chapter 2 → stopped in 0.5 s, chapter 1 kept, no
  leftovers, a second cancel → 409, the server kept serving; approving again finished the book. Delete while
  converting → 409.

## D-039 Web reader: sentence buttons and text size, same rules as the phone
Status: Accepted · Milestone: M5
**Context:** M5 added a read-along view to the Android app (android A-015). The user asked for the web reader to get
the same text size control and previous/next sentence buttons (not the sleep timer).
**Decision:**
- The player bar has **‹ Sentence**, **Sentence ›**, **A−** and **A+**.
- ‹ Sentence restarts the current sentence when more than 1.5 s (`RESTART_MS`) into it, else goes to the one before.
  Sentence › does nothing on the last sentence. Both start playback when paused. The same `sentenceAt` binary search
  as the highlight (D-012) is used.
- Text size 12–32 px in steps of 2, default 18 (`TEXT_SIZE`), set as the `--text-size` CSS variable on `#text` and
  remembered in `localStorage` (a private window just doesn't remember it).
**Why:** The phone and the PC readers behave alike. The numbers are written in both places; AND-11
(`tests/test_android_contract.py`) fails if they drift apart.
**Consequences:** No server change. The size is per browser, not per book or user.

## D-040 Web page in English, Simplified and Traditional Chinese
Status: Accepted · Milestone: M6a
**Context:** The user asked for Simplified and Traditional Chinese support. For now that means the interface; Chinese
voices come later (the language check, D-018, still accepts English books only). The Android app gets the same three
languages (android A-017).
**Decision:**
- The page's text lives in `desktop/web/i18n/en.json`, `zh-Hans.json` and `zh-Hant.json`: flat `key → text` maps with
  `{name}` placeholders. `index.html` marks static text with `data-i18n` (and `data-i18n-html`, `-title`,
  `-placeholder`, `-aria`); `app.js` builds its dynamic text with `t(key, vars)`. Keys are written as literals, so a
  test can find every one.
- The language is a saved choice (`localStorage` `ebookAudioLang`), else the browser's `navigator.languages`:
  zh-TW / zh-HK / zh-MO / zh-Hant → Traditional, any other `zh` → Simplified, else English. A language dropdown at the
  top (English / 简体中文 / 繁體中文, each in its own script; three buttons until after M7, changed at the user's request)
  saves the choice and reloads the page, which redraws every list in the new language.
- The page loads English plus the chosen language before its first render. A missing key falls back to English,
  then to the key itself.
- The files are served by the existing `/static` mount (open to every device, like `app.js`); they are package data
  in `pyproject.toml`. No server change.
- Traditional Chinese uses Taiwan wording (檔案, 設定, 網路, 伺服器, 權杖). The Android strings use the same words for
  shared labels, such as "Other addresses" → 其他地址 / 其他位址, which the app's pairing messages refer to.
**Why:** No build step and no library (the page is plain files, D-032). JSON files can be checked by pytest.
Reloading on a switch is simpler and safer than re-rendering every list by hand.
**Consequences:**
- Text that comes from the server stays English: error `detail`s, draft and job `message`s, the cleaning report's
  checks, method and removed-item reasons. Translating those means message codes in the API (a later change).
- `tests/test_web_i18n.py` fails when a language misses a key, a placeholder differs, the page or script uses an
  unknown key, or a key is unused.
- A switch reloads the page: an open review or reader is left (the tab in the URL hash stays).

## D-041 README in three languages; MIT license
Status: Accepted · Milestone: M6a · Amended by D-069: the READMEs are shorter, and the install and
background-playback tables are in the user guide
**Context:** The user asked for a formal, professional README, in Simplified and Traditional Chinese as well, and for
the project to present itself as working on any Android phone, not only Xiaomi HyperOS. CLAUDE.md says everything
in the repository is written in English.
**Decision:**
- `README.md` (English) is the source. `README.zh-CN.md` and `README.zh-TW.md` are full translations with the same
  sections and a language switcher at the top of each. Translations are the deliberate exception to the English
  rule: these READMEs and the UI text files (`android/.../res/values-b+zh+*/strings.xml`,
  `desktop/web/i18n/zh-*.json`, D-040, android A-017), all meant to be read in that language. Code, comments,
  component docs, commits and PRs stay English.
- The README states Android 8.0+ on any vendor. Vendor-specific install and background-playback steps are tables
  (Xiaomi, Huawei/Honor, Samsung, OPPO/OnePlus/realme, vivo/iQOO, stock Android), matching the app's Settings screen
  (android A-018).
- The code is MIT-licensed (`LICENSE`, the user's choice). The README notes that some dependencies are AGPL-3.0
  (PyMuPDF, EbookLib) and that Kokoro-82M is Apache-2.0.
**Why:** Chinese-speaking users can read the setup in their language. The license makes reuse terms clear.
**Consequences:** CLAUDE.md's Language rule names this exception. A README change must be made in all three files in the same PR. CI
checks that their structure, commands, code, links and numbers match, but not their wording (DOC-03). The vendor steps
are written from the vendors' documented settings; only Xiaomi HyperOS was tried on a real phone.

## D-042 Chinese books: language detection, cleaning rules, sentences
Status: Accepted · Milestone: M7 (Chinese voices)
**Context:** The roadmap's next item is converting Chinese books, Simplified and Traditional. D-018 refused everything
that is not English. The user asked whether Chinese books should get a cleaner of their own. Two real samples
(a Simplified `zh` and a Traditional `zh-TW` EPUB) showed what the English cleaner got wrong: 版权信息 and 参考文献
were kept as chapters, and so were the title page and colophon (titled with the book's name). The part titles
上篇 and 下篇 swallowed 第一章 and 第四章, because each part title shares its file with its first chapter.
**Decision:**
- **One cleaner, not two.** Almost all of `normalize.py` doesn't depend on the language: it confirms TOC entries against
  headings and uses TOC nesting and h-tag levels. Only word lists and patterns are English-specific. The Chinese titles
  don't overlap with the English ones, so they are simply added to the same sets. No per-language switch is needed.
  - Front matter (D-016): 封面 扉页 书名页 版权 版权信息 版权页 目录 题献 献词, and the Traditional forms.
  - Back matter: 参考文献 参考书目 索引 注释 尾注 附注, and the Traditional forms.
  - Chapter labels (`_LABEL`): 第一章 / 第12节 / 第三卷… match a TOC entry without the label, like 'CHAPTER ONE'.
    The TXT chapter-line rule knows 第…章, 序, 前言, 楔子, 后记, 结语.
  - `plausible_title` accepts a title with one Chinese character (序), instead of needing three letters.
  - Figure labels: 图 1.1 / 圖 2-3 lines.
- Two general rules, which English books get too:
  - **Chapters under a part title:** when one child of a TOC entry opens its own file, all its siblings are
    chapters, including the first one that shares the part's file. A part title with no text of its own is then read
    with that chapter, as before.
  - **Title page and colophon:** a "chapter" titled with the book's own title (or the start of it, before a subtitle)
    and shorter than 1500 characters is removed.
- **Detection** (`language.detect_language`): a book is Chinese when Chinese characters are ≥ 30 % of the letters
  sampled and there are ≥ 100 of them, with next to no Japanese kana. Otherwise the English check of D-018 applies.
  With too little text, a supported `dc:language` decides, else English. `check_language` returns the code
  ("en"/"zh") and refuses anything else. The report, the std EPUB's `dc:language` (a matching tag such as `zh-TW` is
  kept) and `book.json`'s `language` carry the result.
- **Text:** a line break between two Chinese characters is joined without a space (`parse.unwrap`, PDF and TXT). A TXT
  file with no blank line has one paragraph per line, and TXT files are read as GB18030 before cp1252. UTF-16 is only
  tried with a BOM. *Amended by D-071: Big5 too, and cp1252 text that is also valid GB18030.*
- **Sentences** (`segment.py`): Chinese uses its own rule rather than pysbd, which cut `。”` apart. A sentence ends after
  。！？ together with the closing quotes and brackets that follow; …… doesn't end one. A piece that starts with
  closing punctuation (a cut inside 《a title！：its subtitle》) joins the one before. The length cap is 120 characters,
  split at ，；：、——.
- Both sample books cleaned as expected: 自序, 第一章 to 第八章, 结语, 后记; and 國際好評, 推薦序 ×4, 前言, 第1章 to
  第18章, 感謝名單. The English samples' reports are unchanged.
**Why:** A separate cleaner would copy about 500 lines, and every later fix would have to be made twice. Each new rule is
general, matching the "fewer cuts, general rules" approach the cleaner already follows.
**Consequences:**
- Forewords (推薦序), praise pages (國際好評) and acknowledgements (感謝名單) are kept, as in English books.
- The dedication on a Chinese title page goes with the page.
- `book_id`'s slug only keeps ASCII letters, so Chinese books are `book-<hash>`. They are still unique, but the
  folder name doesn't say which book it is.
- Japanese and other CJK-script books are refused. Chinese **scanned** PDFs are not supported: docTR reads Latin
  script only. This is a known gap (ZH-G01). *Closed by D-054 (M13): Chinese OCR with PaddleOCR.*

## D-043 Voices by language: two pickers, fallback, Chinese pronunciation
Status: Accepted · Milestone: M7 (Chinese voices)
**Context:** Kokoro v1.0 has 8 Mandarin voices (`zf_*`, `zm_*`) on the model the server already loads. The user wanted
two dropdowns, a Language and a Voice whose list follows it. They also wanted a voice in the wrong language for the
book to give way to that language's default. The voice is chosen at upload, before cleaning has found the language.
**Decision:**
- `kokoro.py` groups voices by language (`V10_VOICES = {"en": […14], "zh": […8]}`). A voice's first letter is its
  language (a/b → en, z → zh). `DEFAULT_VOICES = {"en": "af_heart", "zh": "zf_xiaoxiao"}`.
  `voice_for(voice, lang)` keeps a voice that speaks the book's language and otherwise returns that language's default.
- **Fallback:** `build_book` (CLI) and `Drafts.approve` (server) apply `voice_for` with the detected language. The job,
  the draft and `book.json` record the voice actually used. The draft's message says so while the job is queued.
- `GET /info` adds `languages: [{code, voices, default_voice}]` and keeps the flat `voices` and `default_voice` for
  older apps. The voice sample reads a Chinese sentence for a Chinese voice.
- **Pickers:** the web page and the app show Language ▸ Voice ▶ wherever a voice is chosen. The Review page starts on
  the book's detected language. The web page keeps the last voice picked per language and the last language in
  `localStorage`. With no saved choice, the page starts on Chinese when its interface is Chinese. The app starts on the
  interface's language.
- **Pronunciation:**
  - Traditional text is converted to Simplified for G2P only (OpenCC `t2s`). jieba's word list is Simplified, and its
    word split picks the reading of characters with several (raw 銀行 read *yín xíng*, converted *yín háng*). The text
    on screen stays as printed.
  - Latin words inside Chinese ("eBay", "Gamification") are read through an English G2P-only pipeline. misaki does
    that only for v1.1-zh. For v1.0 it passed the letters to the model as phonemes, so `kokoro._v10_zh_g2p` does the
    same split for v1.0 using misaki's own `legacy_call`. If misaki's internals change, it falls back to misaki as it is.
  - jieba's dictionary cache goes to `models/jieba/` instead of the system temp folder (D-028).
- Readers join Chinese sentences with no space. The web reader uses `book.language`. The app judges from the text
  (`SentenceSync.gap`), so books downloaded earlier show right too.
**Why:** Two dropdowns keep each list short and make the language choice explicit. The fallback means an English voice
left in the upload form can't produce a Chinese book read with English phonemes.
**Consequences:**
- The fallback note is overwritten by the conversion's progress messages. Afterwards the voice shows in the draft and
  the book, not as a message.
- Server messages stay English (D-040).
- New dependencies: `misaki[zh]` (jieba, pypinyin, cn2an) and `opencc-python-reimplemented`, in `requirements.txt` only.
  CI doesn't load the TTS.

## D-044 Optional Kokoro v1.1-zh for better Chinese voices
Status: Accepted · Milestone: M7 (Chinese voices)
**Context:** `hexgrad/Kokoro-82M-v1.1-zh` is a second Kokoro model (327 MB) with 100 Mandarin voices that sound clearly
better than v1.0's. Using it means a second model on the GPU, which D-031 avoided. The user chose to offer it as an
option that each user installs or leaves out.
**Decision:**
- `desktop/tts/models.py` lists its 100 voices (`zf_001`…`zm_100`), so the voice list needs no network. It also tells
  whether the model is installed (`config.json` and `kokoro-v1_1-zh.pth` in the Hugging Face cache under
  `models/huggingface/`). `ZhModel` downloads in a background thread and removes the model folder. Voice files
  (~0.5 MB each) download on first use, as with v1.0.
- Installed, the Chinese list shows v1.1-zh's voices instead of v1.0's 8, and the Chinese default becomes `zf_001`.
  English stays on v1.0. A voice's model follows from its name (`repo_of`). The Kokoro backend keeps one `KModel` per repo
  and loads v1.1-zh on its first Chinese sentence. Pipelines are keyed by (language, repo).
- API: `GET /models/zh` (status, and `done_bytes`: what has reached the cache so far; with Hugging Face's xet
  transfer that stays 0 until the file is complete, so the page then says "Downloading about 327 MB…"), `POST` (install), `DELETE` (remove; 409 while a queued or running
  conversion uses one of its voices, and the loaded copy is dropped). The web page has a "Better Chinese voices" box
  under "Other addresses". The phone only sees the longer voice list.
**Why:** It's the user's choice, and installing it costs nothing on PCs that never convert Chinese.
**Consequences:**
- With v1.1-zh loaded, two models share the GPU: about 330 MB more.
- While it is installed, v1.0's Chinese voices are not offered. A book read with `zf_xiaoxiao` keeps its audio, but its
  Review page offers v1.1-zh voices, with the mixed-voice warning for new chapters.
- Removing it while the app shows a v1.1-zh voice: the next approve is refused with "Unknown voice" until the
  user picks again.

## D-045 TTS behind a backend interface; a setting picks the backend
Status: Accepted · Milestone: M8 (TTS backends, voice names)
**Context:** Kokoro was called directly from `build.py` and `service.py` (`KokoroTTS`, module-level voice lists), so
another engine would have meant edits all over. The user asked for an interface with Kokoro as the first backend and a
setting to pick one, without adding other engines yet.
**Decision:**
- `tts/backend.py` defines `Backend`: `languages()`, `voices(lang)` (as `Voice` records: id, language, gender, accent,
  name, number, traits), `default_voice(lang)`, `synth(text, voice, speed) → float32 mono`, `sample_rate`, `unload()`
  and `cache_key(voice, speed, text)`, plus helpers (`voice_ids`, `voice_language`, `voice_for`). `BACKENDS` maps a
  name to a lazy constructor, so importing it loads no model. Only `kokoro` was registered at first (`azure` since
  D-048).
- `tts/kokoro.py` is `KokoroBackend`. Its `cache_key` stays `voice|speed|text`, so sentences cached before this
  change still resume (checked on a real pre-change cache: 32 of 32 files match). Other backends' keys are prefixed
  with their id. Voice sample files keep their names for Kokoro and are prefixed with the backend id otherwise.
- Which backend: `--tts` (`ebook-server`, `ebook-convert`) > `EBOOK_AUDIO_TTS` > `settings.json` `"tts"` in the data
  folder (written by the page) > `kokoro`. An unknown name from the command line or the variable stops the start
  with the list of names; an unknown saved name falls back to Kokoro.
- API: `GET /settings/tts` → `{backend, backends: [{id, name}], fixed_by}`; `PUT` `{backend}` switches (400 unknown,
  409 while a conversion is queued or running, 409 when `fixed_by` is `--tts` or `EBOOK_AUDIO_TTS`). Switching frees
  the old backend's model. The page has a "Speech engine" box; the phone doesn't use these routes.
- A draft's voice that the current backend doesn't offer gives way to its default for the book's language; a book in
  a language the backend can't read is refused.
**Why:** One seam for engines, no shared mutable voice state, and an unchanged cache and sample layout.
**Consequences:**
- `SUPPORTED_LANGUAGES` stays in `core`; a backend may offer a subset.
- Tests use a fake second backend (`OtherTTS`). Azure ships since D-048.
- The page's subtitle said "Kokoro TTS" until D-048.

## D-046 Voice names from measured pitch and pace
Status: Accepted · Milestone: M8 (TTS backends, voice names)
**Context:** The pickers showed raw ids (`af_nicole`, `zf_047`). Kokoro publishes no description of its voices, and
v1.1-zh's 100 voices are only numbered. The user asked for names based on each voice's style, chose measured traits
over hand-written ones, and the format "translated name + id" in the interface language.
**Decision:**
- `tts/voice_traits.py` synthesizes three fixed sentences per voice and measures the median F0 of voiced frames
  (normalized autocorrelation, checked on generated tones including a weak fundamental) and the pace (syllables per
  second of speech, pauses left out). Pitch is ranked within model + language + gender, pace within model + language;
  the lowest third gets `low`/`slow`, the highest `high`/`fast`, the middle no word. The results for all 122 voices are
  committed as `voice_traits.json` (packaged), so naming a voice never runs the model. Re-measured on other sentences,
  13 voices moved a few percent, all in the same direction, and kept their words.
- `Voice.traits` carries the words; `/info` adds `languages[].voice_details` (same order as `voices`, which stays a
  list of ids).
- The clients build the label: "Nicole · American woman, deep, calm (af_nicole)", "女声 025 · 低沉，轻快（zm_025）".
  The user picked the descriptive words deep/bright and calm/lively (低沉/明亮, 舒缓/轻快) over "lower/higher". The
  v1.0 Chinese names stay in pinyin (Xiaoxiao) in every language: Kokoro doesn't publish their characters.
- The option's value stays the id, so saved choices, the CLI and the API are unchanged.
**Why:** Measured words are honest about what they describe and cover the numbered voices too.
**Consequences:**
- The words are relative: a "deep" woman's voice is deep for a woman's voice of that model.
- A new voice or model needs `python -m desktop.tts.voice_traits` (GPU, a few minutes); until then it shows without
  traits. A backend other than Kokoro brings its own traits or none.

## D-047 Voice samples: "Preparing sample…", cancel, delete the saved ones
Status: Accepted · Milestone: M8 (TTS backends, voice names)
**Context:** A voice's first ▶ waits while the PC makes the sample, and the first one of a server run also loads the
model (23 s, and 56–61 s on a busy PC). The page only showed "…". The user asked for the wait to be explained, for a
way to cancel it, and for the saved samples to be deletable. Making all samples ahead of time was offered and turned
down; loading the model at server start was offered as an option and not taken up.
**Decision:**
- Page: while a sample is being made, a note after ▶ says "Preparing sample… the first one also starts the voice
  engine, which can take up to a minute"; clicking "…" cancels (the PC still finishes and keeps the sample).
- `GET /voices/samples` → `{count, bytes}`, `DELETE /voices/samples` deletes `cache/voice-samples/*.m4a` (under the
  sample lock, so it waits for a sample being made). The Speech engine box shows "Saved voice samples: 0.0 KB" and
  **Delete saved samples**.
- The phone keeps the samples it played (android A-023).
**Why:** A visible reason for the wait, and the user decides what stays on disk.
**Consequences:** Deleting makes the next ▶ of each voice wait again.

## D-048 Azure AI Speech as a second, opt-in backend
Status: Accepted · Milestone: M9 (Azure TTS) · Amends D-001, D-045
**Context:** The user asked for Azure support. D-001 chose local TTS for cost and privacy, so a cloud engine has to be
something the user picks, not a replacement. The user chose Azure AI Speech (not Azure OpenAI TTS and not hosting on
Azure), a key from environment variables only, and a voice list fetched from Azure.
**Decision:**
- `tts/azure.py` `AzureBackend` is registered as `azure` ("Azure AI Speech"). It uses the REST API through `urllib`,
  with no Speech SDK and no new dependency. `POST https://<region>.tts.speech.microsoft.com/cognitiveservices/v1`
  sends SSML with `<prosody rate="+N%">` from the speed and gets back `raw-24khz-16bit-mono-pcm`, so `sample_rate`
  and the m4a pipeline stay as they are. It makes one call per sentence (D-002).
- The key and region come from `AZURE_SPEECH_KEY` and `AZURE_SPEECH_REGION`. They are never written to a file or
  sent through this app's API, and the key goes only in the `Ocp-Apim-Subscription-Key` header.
- `backend.UNAVAILABLE` / `unavailable(name)` say why a backend can't be used now. Without the key, `--tts azure` /
  `EBOOK_AUDIO_TTS=azure` stops the start, a saved `azure` falls back to Kokoro, `GET /settings/tts` lists it with
  `available: false` and the reason (the page shows "(not set up)" and disables it), and `PUT` gives 400. `PUT`
  also fetches the voice list, so a wrong key or region is refused at the switch.
- Voices: `GET /cognitiveservices/voices/list`, saved as `<data>/cache/azure-voices-<region>.json` and refetched
  after 7 days. When a refetch fails, the saved copy is used. The backend keeps the Neural voices of en-US (accent
  `us`), en-GB (`gb`), zh-CN and zh-TW (no accent), because those are the accents the page and the phone already
  name. Cantonese, the dialect locales and the other English locales are dropped, and so are the HD voices, because
  their ids contain `:` (`en-US-Ava:DragonHDLatestNeural`), which can't go in a sample file name on Windows. A voice's name is Azure's
  `DisplayName`, and Azure voices have no traits. The defaults are `en-US-AvaNeural` and `zh-CN-XiaoxiaoNeural`
  (else the first woman's voice).
- Errors: 429, 5xx and network errors are retried up to 5 times (Retry-After, else 1, 2, 4 s). 401/403 fails at once.
  `/info`, an upload's voice check and a voice sample answer 503 (`service.Unavailable`) when Azure can't be reached.
- The page shows a note while Azure is picked or not yet set up: the book text goes to Microsoft and is billed per
  character, and the two variables have to be set before the server starts.
**Why:** It reuses the D-045 seam with no SDK (the Speech SDK is a large native wheel). Keeping the key in the
environment leaves no secret in the data folder or on the LAN. The sentence cache keeps D-038 resume free: a
sentence already made is never sent or billed again.
**Consequences:**
- The book text leaves the PC. Neural voices cost about $15 per million characters after the free tier
  (0.5 million a month), so a 500,000-character book costs about $7.50.
- One request per sentence, one at a time: a book takes as long as its sentences' round trips, with no parallel
  requests yet (a known gap). A finished book deletes its sentence cache (D-035), so re-converting a whole book bills
  it again.
- en-AU, en-IN and similar locales, and Cantonese, aren't offered. Supporting them would need new accent words on
  the page and the phone.
- Prosody follows sentence boundaries, as with Kokoro (D-002).
- **Known gap: never run against the real Azure service.** Only the offline fake is tested (TTS-23 to TTS-31). The
  real-key case TTS-32 was deferred by the user (2026-11-29). The request format, the voice-list fields and the PCM
  output follow Azure's documented REST API, but they haven't been confirmed live.

## D-049 Cleaned books wait on the Convert page; the voice is picked there; a ⚙ Settings button
Status: Accepted · Milestone: M10 (web flow) · Amends D-030 (tab contents)
**Context:** A cleaned book stayed on the Clean page under "Cleaning & review", and the only way to convert it was
Review → Approve & convert. Clean and Convert felt like two separate tools, and the Clean form asked for a voice that
only matters for converting. The speech engine and Chinese-voice boxes crowded the page header.
**Decision:**
- **1 · Clean**: file, OCR, "Convert right after cleaning". Language / Voice / ▶ / Speed show only while that box is
  ticked. When hidden, the remembered voice is still sent, because the API checks it. The list ("Cleaning") holds only
  `cleaning` and `error` drafts.
- **2 · Convert**, top to bottom: one card, **Voice for converting · upload a cleaned book**, holding the shared voice
  picker together with the `.std.epub` upload, as before D-049 (the user asked to join them again on 2026-11-29; at
  first the upload sat apart at the bottom); **Ready to convert** (drafts in
  `review`) with **Convert** / Review / Discard; **Converting & converted** (`queued`, `converting`, `done`, with the
  voice used); conversion progress. The tab shows a count badge
  of the books ready to convert.
- **Convert** approves with the shared picker's voice and speed and the default chapters: not yet converted, and after
  an interrupted run only the chapters it was doing. The review page ticks the same ones (the server's `default_chapters` since D-057). When
  every chapter is already in the library, the button is disabled with a hint to use Review. When some chapters are
  already in the library with another voice or speed, it asks before mixing voices.
- The review page's voice starts on the library book's voice, else on the shared picker (no longer the voice sent at
  upload).
- **⚙ Settings**, a button at the top right next to the language dropdown (not a fourth tab; the tabs are the three
  steps). It opens a Settings pop-up (a modal `<dialog>`; full screen on a phone) over the current tab, with the
  "Speech engine" box (engine, Azure note, saved samples) and the "Better Chinese voices" box, which leave the
  header. ✕, Esc, a click outside it and the browser's or phone's Back close it and show the same tab again: opening
  pushes a `#settings` history entry, so Back works as a phone user expects. A reload on `#settings` reopens it, and
  ✕ then replaces the hash with the tab. The header keeps pairing: URL, other addresses, QR code.
- No API change: `GET /drafts` already returns `chapters`, `converted` and `last_chapters`. The Android app followed
  in M12 (android A-025), with one difference: the phone picks the voice in a dialog when Convert is tapped instead
  of a shared picker.
**Why:** Cleaning finishes on its own, and its result belongs where converting happens. One click covers the usual
case (all new chapters, one voice). Review stays for checking the text, picking chapters and Sigil. Settings is set
up once, not a step of the work, so it sits apart from the numbered tabs (the user's choice). A per-row voice
picker and keeping the voice on the Clean form were both considered; the user picked one shared picker on Convert.
**Consequences:** The upload-time voice now matters only for "convert right after cleaning". A draft's
`status.review` label reads "cleaned". The server's draft message ("Ready for review") is still English and still says
review (UI-G01). Long voice names no longer widen a phone-width page: selects are capped to their row.

## D-050 Piper as a third, optional local backend; voices downloaded in Settings
Status: Accepted · Milestone: M11 (Piper TTS) · Amends D-045
**Context:** The user asked for [Piper](https://github.com/OHF-Voice/piper1-gpl) as an optional engine. IndexTTS was
considered first and dropped by the user. Its pins (Python ≤3.11, torch 2.8, transformers 4.52) can't share this
venv, so it would have needed a helper process. Piper 1.8.0 (`piper-tts`) is an abi3 wheel that installs into the
existing venv with no conflicts: onnxruntime, no torch. Piper is GPL-3.0 and this project is MIT. The user chose an
optional install with a note. For voices, the user chose a fixed catalog with download and delete in Settings, plus
the user's own voice files.
**Decision:**
- `tts/piper.py` `PiperBackend` is registered as `piper` ("Piper").
  - It runs on the CPU only (`use_cuda=False`) and imports `piper` only on the first sentence.
  - Each voice loads once and stays loaded until `unload()`. One lock covers synthesis, because espeak-ng and the
    phonemizers aren't thread-safe.
  - Speed maps to `length_scale = voice's own length_scale / speed`.
  - `normalize_audio=False`. Piper's default per-sentence peak normalization put every sentence at 0 dB, a mean of
    −16 dB, which is about 10 dB louder than Kokoro (−26 dB). The raw output measured −21 to −23 dB mean and about
    −3 dB peak.
  - `sample_rate` is 22050, the rate of every catalog voice. An own voice at another rate (16 kHz "low") is raised to
    it by linear interpolation (numpy; CI has no scipy). So `build.py` and the m4a pipeline are unchanged.
  - Chinese text goes through `to_simplified` first, as with Kokoro (D-043).
- Installing: `requirements-piper.txt` holds `piper-tts[zh]==1.8.0`, and it is not in `requirements.txt`. The `[zh]`
  extra (g2pW) is needed because `zh_CN-chaowen` and `xiao_ya` use `phoneme_type: pinyin`; `huayan` uses espeak `cmn`.
  - `unavailable("piper")` reports only "not installed" (checked with `importlib.util.find_spec`, so nothing is
    imported). Then a saved `piper` falls back to Kokoro (D-045), and the page lists Piper as "(not set up)".
  - With no voice downloaded, Piper can still be picked, so its Settings box can offer the downloads. Cleaning still
    works. Converting is refused with 400 and "No Piper voice yet: download one…", at approval, for clean & convert
    and for a cleaned upload (`service.check_options(convert=True)`). `/info` then has no languages.
- `tts/piper_voices.py` has the catalog and the downloads.
  - The `CATALOG` is a committed list of the 28 single-speaker en_US, en_GB and zh_CN voices of medium or high
    quality in `rhasspy/piper-voices`. Each entry gives its name, gender, size and dataset license from its
    MODEL_CARD.
  - Where the card doesn't say the gender, it was read from the measured median pitch with `voice_traits.pitch_hz`:
    chaowen 145 Hz (male), joe 96 Hz, amy 197 Hz.
  - `en_US-sam` is left out. It is a non-binary voice, and the clients name a voice woman or man.
  - Multi-speaker voices (vctk, libritts, arctic…) and low quality are left out.
  - The defaults are `en_US-hifi_tts_92-medium` (CC BY 4.0) and `zh_CN-chaowen-medium` (CC0) when they are
    downloaded. Otherwise the default is the language's first downloaded voice.
  - `PiperVoices` downloads one voice at a time in a background thread, with `hf_hub_download` into the project's
    HF cache (D-028), and deletes a voice's two files.
- Own voices: each `models/piper/<name>.onnx` that has its `.onnx.json` is listed.
  - The language comes from `language.code`; other languages are skipped.
  - The id is the file name, made safe as a Windows filename (D-048). An id that clashes with the catalog is skipped.
  - The gender is unknown (`Voice.gender == ""`). `/info` leaves such a voice out of `voice_details`, and both
    clients then show its id. That way the phone app needs no change, and an older app doesn't hit an unknown
    gender word.
- Piper keeps its g2pW model (and the `bert-base-chinese` tokenizer, through `HF_HOME`) inside the project:
  `models/piper/g2pW/` and `models/huggingface/`. The first Chinese sentence takes about 45 s while it downloads.
- API (api.md): `GET /models/piper` → `{engine_installed, voices[]}`.
  - `POST /models/piper/{voice}` downloads a voice: 400 without the engine, 404 for an unknown voice, 409 while
    another voice downloads.
  - `DELETE /models/piper/{voice}` deletes a voice: 409 while a queued or running job uses it, 400 for an own voice.
    The loaded copy is dropped. Deleting the last voice while Piper is the engine is allowed: that is the same
    "no voice yet" state as above.
  - A book in a language with no downloaded Piper voice is refused at approval and by `ebook-convert` (the D-045
    check), so an English voice never reads Chinese.
- Page: the Settings box **Piper voices** shows only while Piper is the engine, like the Kokoro v1.1-zh box with
  Kokoro. At first it showed whenever Piper was installed, so voices could be downloaded before switching; the user
  found a Piper list under a picked Kokoro confusing (2026-11-29). Each voice has a row with its label, quality,
  size, license, a model card link, and Download or Delete.
  - The rows are grouped by language. Progress is polled every 1.5 s.
  - With no voice downloaded, the box says "No Piper voice yet: download one below before converting."
  - A change in the downloaded set refreshes the voice lists.
  - The box notes that Piper is GPL-3.0 and that voice licenses vary.
**Why:**
- Piper is the cheapest local engine to add: same venv, no GPU, and well under real time on the CPU.
- A curated catalog keeps the pickers named (gender and accent words). Own voices cover everything else.
- Keeping Piper out of the default install, and loading it only when picked, keeps the shipped project MIT.
**Consequences:**
- Measured on this PC's CPU:
  - A 6,670-character English chapter became 398 s of audio in 18 s (81 s the first time, with the voice loading).
  - A 1,727-character Traditional Chinese chapter became 413 s in 22–26 s.
- Piper voices have no traits (D-046) yet. `python -m desktop.tts.voice_traits` covers Kokoro only.
- Several voices are non-commercial or research only (hfc, ryan, xiao_ya, lessac). The page shows each license, but
  the app doesn't enforce any.
- Download progress often stays near 0 MB until the end, because Hugging Face's xet transfer writes the file last
  (as in D-044).
- One download at a time: a second Download is refused (409), and the page disables the other buttons meanwhile.
- The phone app is unchanged. It lists Piper's voices from `/info`, and own voices appear by id.

## D-051 Settings picks which Kokoro voices the lists offer
**Context:** The user wanted Kokoro voices chosen in Settings the way Piper's are (2026-11-29). Kokoro differs:
its 313 MB model is shared, and a voice is a ~0.5 MB `voices/<id>.pt` fetched on first use, so "download / delete"
would save almost nothing. Kokoro v1.0 has 28 English and 8 Chinese voices, but the app offered only 14 English.
The user chose "pick which voices show" over Download/Delete buttons.
**Decision:**
- `kokoro.V10_VOICES` is now every v1.0 English and Chinese voice (checked against the repo's `voices/` list).
  `SHOWN_BY_DEFAULT` is the set offered before, used until the user picks.
- The picked set is saved in `settings.json` under `kokoro_voices` (`kokoro.shown_v10()` / `save_shown_v10()`).
  `KokoroBackend.voices()` lists only those, so `/info`, the pickers, `check_options` and approval follow it. A
  language with none saved (a hand-edited file) gets its defaults back.
- `default_voice(lang)` is af_heart / zf_xiaoxiao when offered, else the language's first offered voice.
- v1.1-zh's 100 voices are always all offered. While it is installed the Chinese v1.0 voices aren't listed in
  Settings, and the box says why.
- `Backend.all_voice_ids()`: the voices a ▶ sample can be made of. Kokoro returns every voice, so a voice can be
  heard before it is ticked.
- API (api.md): `GET /settings/kokoro-voices`, and `PUT /settings/kokoro-voices/{voice}` with `{shown}`. Unticking
  deletes the voice's cached `.pt`. It is refused with 400 for a language's last offered voice and 409 while a
  queued or running conversion reads with it.
- Page: a **Kokoro voices** box, shown only while Kokoro is the engine, like the v1.1-zh box. Each voice has a tick,
  its label (D-046) and ▶.
**Why:**
- Ticks match what a voice costs: nothing to download that matters, only a long list to trim.
- Keeping the old set as the default changes nothing for anyone who doesn't open the box.
**Consequences:**
- The 14 added voices were measured (`python -m desktop.tts.voice_traits`). The words are ranked in thirds within a
  group, so adding them changed the words of 6 existing English voices: af_heart is now "bright", af_bella
  "bright, lively", af_sky "deep, lively", am_michael "calm", am_puck "deep, lively", am_adam "lively". The ranking
  covers every v1.0 voice, ticked or not, so ticking never changes a word.
  - The same run gave slightly different pitches for 5 v1.1-zh voices. Their earlier entries were kept, so Chinese
    words didn't change.
- The phone app is unchanged. It gets the offered voices from `/info`.
- The ticks only limit what the server offers. The CLI (`ebook-convert --voice`) still reads with any Kokoro voice
  id, because Kokoro tells a voice's language from its id.

## D-052 Engines own their code: discovered, with generic Settings assets
**Context:** Each engine had code outside its module:
- `service.py` imported `kokoro`, `piper`, `piper_voices` and `models`, and checked engine ids (the Piper
  "no voices" message, Kokoro's sample file names).
- `api.py` had a route group per engine: `/models/zh`, `/models/piper`, `/settings/kokoro-voices`.
- `app.js` drew `#zhbox`, `#kokorobox` and `#piperbox` and named Azure for its note.
- `backend.py` listed every engine in `BACKENDS`, `NAMES` and `UNAVAILABLE`.

Adding the next engine (IndexTTS) would have meant changing service, API and web. The user asked that a new engine be
one engine file (2026-11-30), and decided the four design choices below.
**Decision:**
- **Discovery.** Each `desktop/tts/<engine>.py` sets a module-level `ENGINE = EngineInfo(id, name, factory, order,
  unavailable, note_key)`. `backend.engines()` imports the package's modules once and keeps every `ENGINE`, sorted
  by `order` (Kokoro 0, Azure 10, Piper 20). `BACKENDS`, `NAMES` and `UNAVAILABLE` are gone.
- **Optional asset interface on `Backend`.**
  - `asset_groups()` returns a list of `AssetGroup(id, kind, title_key, about_key, status_key, confirm_delete_key,
    assets)`. `kind` is `download` (button + progress) or `toggle` (a tick, with ▶).
  - Each `Asset` carries its state (`installed`, `installing`, `done_bytes`/`total_bytes`, `error`), a voice or a
    label key, facts, a link, `deletable`, `hearable`, and the `voices` it provides.
  - `install_asset(id)` and `delete_asset(id)` raise `AssetNotFound`/`AssetRefused`/`AssetBusy`, which the service
    maps to 404/400/409.
  - Defaults: no assets.
  - The state lives in the engine's module (`kokoro.zh_model`, `piper.voices`). The server can then manage an engine
    that isn't the one in use, through a fresh instance.
- `Backend.no_voices_message()` and `Backend.sample_name()` replace the engine checks in `service.py`. Kokoro keeps
  its pre-D-045 sample names.
- **Kokoro** has two groups: `models` (download: `kokoro-v1.1-zh`, D-044) and `voices` (toggle: the v1.0 ticks,
  D-051). **Piper** has one: `voices` (download: catalog + own voices, D-050), none without the package. **Azure**
  has none. Its note under the dropdown comes from `note_key`.
- **Labels are i18n keys.** Strings stay in `desktop/web/i18n/*.json`, as `engine.<id>.*`; generic buttons and
  progress are `assets.*`. I18N-02 also checks the keys named in `desktop/tts/`.
- **API.** `GET /engines/{engine}/assets`, plus `POST` / `DELETE /engines/{engine}/assets/{asset}`. The service
  checks running and queued jobs against the asset's `voices` before a delete, once for every engine.
  `/settings/tts` rows gain `note_key`.
- **Old routes removed** (`/models/zh`, `/models/piper[/{voice}]`, `/settings/kokoro-voices[/{voice}]`). The user
  asked to keep them for the Android app, but the app never called them: it uses `/info` and
  `/voices/{id}/sample` only. The user chose removal once that was shown.
- **Page.** One `#assets` container. `engineAssets()` draws the engine-in-use's groups the same way for every engine.
  It polls while a row installs, and reloads the voice lists when the installed or ticked set changes. `#ttsnote`
  shows the `note_key` of the picked or not-set-up engine.
**Why:**
- A new engine is now one file plus its strings. ENG-04 proves it with an engine that exists only in a test.
- Auto-discovery over a one-line registry: the user wanted no shared file to touch. Engine modules already import
  nothing heavy at load (LAY-03), so importing them all to find `ENGINE` is cheap.
- i18n keys over strings in Python: CLAUDE.md keeps translations in the i18n files.
- A `kind` per group covers Kokoro's ticks without a Kokoro-only route.
**Consequences:**
- Settings looks almost the same, with a few changes:
  - The v1.1-zh box's Install/Remove buttons are now Download/Delete on a row, with its size.
  - The download line no longer says "about 327 MB": the size is on the row.
- While v1.1-zh is installed, the Chinese v1.0 voices aren't listed, so the page can't untick them. The API still
  can. For an asset the engine doesn't list, the server checks running jobs against the asset id itself (TTS-46).
- A third-party script that called the removed routes breaks. None is known, and API v1's "never break" rule
  (D-032) is bent here on purpose for routes only this page used.
- ENG-06 fails if `server/*.py`, `app.js` or `index.html` quote an engine id, or if the server imports an engine
  module.

## D-053 Renamed to epub2ear; old commands and variables still work
Status: Accepted · Milestone: M8 (rename)
**Context:** The user renamed the project from "Ebook Audio" to epub2ear, with the Chinese name
"epub2ear（电子书听书）". The name says epub, but PDF and TXT work too. The user accepted that, as long as the README
says so in its first lines. The commands, variables and names were in daily use, and some names are stored in files
and browsers. The change was written as D-048 in PR #41 (2026-11-28), then merged after D-048 to D-052, so it took
the next free number.
**Decision:**
- **New names:**
  - the package `epub2ear`
  - the commands `epub2ear-server`, `epub2ear-normalize`, `epub2ear-convert`
  - the variables `EPUB2EAR_DATA`, `EPUB2EAR_ADVERTISE`, `EPUB2EAR_TTS`
  - the mDNS type `_epub2ear._tcp`
  - the page title, the server banner and the OpenAPI title. In Chinese the page reads "epub2ear（电子书听书）" /
    "epub2ear（電子書聽書）".
- **Old names keep working.** `pyproject.toml` installs `ebook-server`, `ebook-normalize` and `ebook-convert` as
  aliases of the same `main`s. `desktop.env(name)` reads `EPUB2EAR_<name>`, else `EBOOK_AUDIO_<name>`. The new
  variable wins when both are set, and `/settings/tts` `fixed_by` names the variable that was used.
- **Unchanged, because they are stored:**
  - the `.std.epub` markers `ebook-audio:normalized` / `ebook-audio:source-sha1` and the `ebook-audio-<hash>`
    identifier, which every cleaned book on disk has
  - the page's `localStorage` keys `ebookAudio*`; renaming them would forget the pairing token, the language and the
    voices
  - the Android app's identity (android A-024)
**Why:** The new name appears everywhere a user reads it, without breaking a habit, a script, a cleaned book or a
paired phone. The new command names also stop clashing with Calibre's `ebook-convert`. With the alias installed,
whichever comes first on `PATH` wins, as before.
**Consequences:**
- `pip install -e .` has to be run again once to get the new commands.
- The README links point to `github.com/Fgkl10/epub2ear`. The GitHub repository already has that name, and GitHub
  redirects the old URL.
- The app finds the PC by QR code, not mDNS, so the new mDNS type changes nothing for it. Another tool browsing for
  `_ebookaudio._tcp` would have to look for `_epub2ear._tcp`.
- The old names stay in the stored formats and in older decision entries (up to D-052), which describe what was true
  then.

## D-054 Chinese scanned PDFs: PaddleOCR in its own venv, the user picks the OCR language
Status: Accepted · Milestone: M13 · Extends D-021, D-030 · Closes D-042's gap ZH-G01 · android A-026
**Context:** docTR (D-021) reads Latin script only, so a scanned Chinese PDF was refused or garbled (ZH-G01). The
English rebuild in `ocr/scanned.py` depends on capital-letter headings, a CONTENTS page, hyphens and an English word
list. The user added two real scans to `samples/`: 蛤蟆先生去看心理醫生 (Traditional, 101 pages, running headers,
pull quotes on the chapter openers, a 版權頁) and 人生的智慧 (Simplified, 285 pages, chapter openers without a
header, page numbers inside the headers, a 目录 page, 第…节 sections, footnotes and end-notes, a scanner's info page
at the end).
**Decision:**
- **The user picks the OCR language**: English (docTR) or Chinese. It is a new upload field `ocr_lang` (`en` | `zh`,
  default `en`): web select "Scan language" next to OCR, API `POST /drafts` form field, `/info` `ocr_langs`, CLI
  `epub2ear-normalize --ocr-lang`, the Android upload screen. The web and the app default it to the page/app language.
  It only applies when the PDF is read with OCR, so it is disabled for other files and for OCR mode Never. The text
  could tell the language only after OCR, which is the slow part, so guessing would cost a second full OCR pass when
  wrong.
- **Engine: PaddleOCR 3 with the PP-OCRv5 server models**, on the GPU (paddlepaddle-gpu, CUDA 12.6). It was compared
  side by side on real pages of both samples with RapidOCR (PP-OCR on ONNX) and EasyOCR ch_sim/ch_tra; the user
  picked it. PaddleOCR dropped no lines and kept the punctuation （，。「」）; RapidOCR dropped or garbled lines and
  mixed Simplified forms into Traditional text; EasyOCR was unusable. Speed: about 1–3 s a page on an RTX 4060, about
  60 s a page on the CPU. `enable_mkldnn=False` works around a oneDNN error on Windows.
- **Its own venv, run as a child process.** PaddleOCR needs `opencv-contrib-python` and CUDA 12.6 wheels that clash
  with the main venv's packages (a dry-run install showed the conflicts), so it lives in `.venv-ocr-zh`
  (`requirements-ocr-zh.txt`, not in `requirements.txt` or CI). `ocr/engine.py` `ChineseEngine` starts
  `ocr/paddle_worker.py` with that venv's Python (`EPUB2EAR_OCR_ZH_PYTHON` overrides the path) and talks JSON lines
  over stdin/stdout; page images go through `.npy` files in a temp folder. The worker's own output goes to stderr,
  whose tail is shown when it fails. Models are cached in `models/paddlex` (D-028). Without the venv, normalize
  raises an error that names the install commands. *Since D-055 it is installed and removed from Settings, and the
  error points there.*
- **Scan detection** (D-021's rule) also counts a page whose largest image covers 50–85 % of it when the page has
  no text at all, so scans with white margins are read with OCR. OCR mode Never still turns OCR off.
- **A rebuild of its own**, `ocr/scanned_zh.py` `rebuild_zh`, because the English rules don't apply to Chinese. Rules:
  - Boxes on one row with a small gap are one line ('第一章' + '基本的划分' → '第一章 基本的划分').
  - Running headers and footers: a band at the same height on at least half the pages, set apart from the text by
    at least 1.4× that page's line spacing. Page numbers (also 'N of M', and numbers at either end of a header) go.
    The pages after the last numbered page go as the back cover.
  - Footnotes are not read (as D-027 for EPUB): a block starts at a 注释 line, or at a note number ('[11] …')
    hanging left of the body margin, and runs to the end of the page and on over the next pages while they start
    with a note number that hangs left of their other lines (a page opening with '18世纪末…' at the margin is text). Note marks ('尚福尔[1]') are stripped (as D-026).
  - Heading candidates are lines in large print (≥ 1.25× the body), at most 25 characters, not ending like running
    text (。；，、：」』）). A candidate is a chapter when a running header on its page or the next two names it,
    when the 目录 page lists it, or when it is a chapter label in large print (第N章, Chapter N; a small label needs
    the title below it or a header). A header that names front or back matter (版權頁) starts a section, which
    normalize then removes.
  - Fewer cuts (D-025): when a book has 第…章 chapters, other labels (第…节, 第…部分, 卷, 篇) stay in the text.
  - Paragraphs: an indent of at least 0.8 of a character, a gap of 1.7× the line spacing, or a change of print size
    starts one. Chinese lines are joined without a space (`parse.unwrap`).
  - A pull quote on a chapter opener (small print that repeats a sentence of the chapter) is removed when at least
    half of its 4-character pieces, and at least 4 of them, appear later in the chapter. In real text the share was
    ≤ 0.17, in pull quotes ≥ 0.57.
  - Without any heading the whole text is one chapter, 全文, with a check in the report.
- **Hints:** an English-OCR scan refused by the language check adds "If the scanned book is in Chinese, choose
  Chinese as the OCR language."
- PDF titles and authors lose control characters (`parse.meta_text`): FreePic2Pdf ends them with a NUL, which made
  the EPUB writer drop the title and its navigation.
**Why:** The user's choice keeps OCR to one pass. A child process keeps PaddlePaddle's large, pinned dependencies
out of the main venv, so the server, the TTS engines and CI don't change. The rebuild rules are general, each one
checked on both samples, and they cut too few rather than too many.
**Consequences:**
- Results on the samples: 蛤蟆先生, 19 chapters (版權頁 removed as front matter, all 16 pull quotes removed);
  人生的智慧, 10 chapters (译者序, 引言, 第一章 to 第六章, two appendices), 目录 removed, 16 notes blocks and 100 note
  marks removed.
- The Chinese OCR needs about 5 GB for the venv and models, and a GPU to be fast; on the CPU a 300-page book takes
  hours.
- **Known gaps:** vertical text (right-to-left columns) is not handled; a mixed Chinese/English scan is read with
  one engine; a footnote that continues on the next page without a number at the top of that page is read as text;
  a pull quote that doesn't repeat the chapter's text closely enough is kept; cuDNN 9.5 prints a
  harmless warning (the GPU text equals the CPU text).

## D-055 Chinese OCR installed and removed from Settings
Status: Accepted · Extends D-054 · "Own module and routes" and the 409 when already installed amended by D-056
**Context:** The Chinese OCR (D-054) was installed by hand with two shell commands into `.venv-ocr-zh`. The user
asked to download and delete it in Settings, like Kokoro v1.1-zh (D-044). It is 4.2 GB for the GPU build: a venv,
pip packages (2.3 GB of CUDA libraries, 1.1 GB Paddle) and 0.14 GB of models. The user chose: the build is picked
automatically, and the controls are on the PC's page only.
**Decision:**
- **Own module and routes, not the engine assets of D-052.** Those belong to TTS engines (found in `desktop/tts/`,
  checked against voices before a delete, ENG-06 keeps engine names out of the server). OCR isn't a TTS engine, so
  `desktop/ocr/zh_install.py` keeps the state (`zh_ocr`, like `tts/models.py` `ZhModel`) and the server has
  `GET`/`POST`/`DELETE /ocr/zh`.
- **Install:** three steps in a background thread:
  1. `venv`: the server's Python runs `python -m venv .venv-ocr-zh`.
  2. `packages`: pip installs `requirements-ocr-zh.txt` (GPU build) or the new `requirements-ocr-zh-cpu.txt`.
  3. `models`: the OCR reads one blank page, which downloads its models, so the first scan doesn't wait.
  The GPU build is picked when `nvidia-smi` runs (an NVIDIA driver); Settings says which build it is.
- **Downloads that break:** the first real try failed after 9 minutes when a 565 MB cuDNN wheel arrived broken. So
  pip runs with `--retries 10 --timeout 60` and the step is tried up to 3 times. pip's cache and temp folder are
  `models/pip-cache` in the project (D-028), not the user's pip cache, so a retry takes the finished wheels from
  there (checked: a second download of a wheel from Paddle's CDN printed "Using cached"). The cache is deleted after
  success and kept after a failure, so the next Download resumes; Delete removes it too.
- **Installed** means `paddleocr` and a `paddlepaddle` / `paddlepaddle_gpu` dist-info are both in the venv: pip may
  unpack `paddleocr` first, and an install cut off there must not look installed (or look like the CPU build). A failed install shows the step and the end of pip's output, and removes the half-made venv.
- **Progress:** the size of the venv or the pip cache (the larger: pip downloads, then unpacks), plus the models,
  against an estimate (GPU 4.2 GB measured; CPU 1.2 GB estimated). With pip's temp folder inside the cache, the line
  also moves while one large wheel downloads.
- **Delete** removes the venv, the models and a leftover pip cache. It is refused (409) while installing, while a
  Chinese OCR worker runs (`engine.zh_workers()`), or while a draft with `ocr_lang` `zh` is cleaning. Deleting about
  25 000 files takes a minute or two. Meanwhile `removing` is set (the folders are deleted outside the lock): the
  status says "Deleting…" to every page, also after a reload, and an install or a new Chinese OCR worker is refused,
  so nothing is written into the folder being deleted.
- **A venv set with `EPUB2EAR_OCR_ZH_PYTHON`** is the user's own: Settings shows "Installed elsewhere" and refuses
  install and delete (400).
- **Page:** the Chinese OCR box is first in Settings, as cleaning comes before converting and the speech engine's
  lists below are long. The Clean form shows a hint with **Open Settings** when a PDF is to be read as Chinese and the
  OCR isn't installed, or is still installing. The missing-OCR error names Settings ▸ Chinese OCR ▸ Download.
**Why:** The user gets the OCR without a terminal, and gets the space back with one click. A slow or unreliable
connection gets as far as it can, and a retry starts from there.
**Consequences:**
- Measured on this PC: Delete took 83 s. Download took about 26 minutes over a 2–3 MB/s link, then 蛤蟆先生 read as
  before (19 chapters, 98 s).
- **Gaps:**
  - An install can't be cancelled.
  - A server restart during an install leaves a half-made venv. It counts as not installed until both PaddleOCR and
    Paddle are in it; Download starts over. A restart after Paddle and PaddleOCR are in but before the models step
    counts as installed; the models then download on the first scan.
  - The CPU build's size is an estimate, and its install has not been run on a PC without a GPU.
  - pip resumes whole wheels only: a wheel cut off partway is downloaded again from its start.
  - The phone app has no controls (A-026); its upload error names the PC's Settings.

## D-056 One context made at start, `service.py` split; the Chinese OCR is an asset owner
Status: Accepted · Amends D-032, D-033, D-052, D-055
**Context:** A review (DRY, KISS, YAGNI, coupling, conventions) found:
- `server/service.py` (832 lines) did five jobs. Importing it loaded the drafts, started the worker threads and read
  the data folder from the environment. `Jobs` and `Drafts` reached into each other through module globals.
- Engines imported `build.ROOT` inside functions to find the data folder.
- `ZhModel`, `PiperVoices` and `ZhOcr` each had their own copy of the same background install.
- The Chinese OCR had its own routes and page code next to the generic assets of D-052.

The user asked for this refactor with no feature lost, and for `/ocr/zh` and `ocrZh()` to be removed.
**Decision:**
- **Nothing happens at import.** `desktop/paths.py` holds `DataPaths`. Only the entry points read it from the
  environment; everything else is given one, including `build_book(..., paths=…)`, `create(name, paths)` and every
  engine. `build.ROOT` is gone. `HF_HOME` and `DOCTR_CACHE_DIR` are still set in `desktop/__init__.py`, before the
  libraries that read them load (D-028).
- **`service.py` is split** into `errors`, `worker`, `speech`, `jobs`, `drafts`, `library`, `samples` and `assets`.
  `AppContext` (`context.py`) is the only place that makes and connects them. Where one needs an answer from a module
  that depends on it, it gets a function (`busy`, `busy_books`, `busy_voices`, `busy_scans`).
- **`Jobs` knows nothing about drafts.** It tells its listeners, outside its lock, when a job's status changes, and
  `Drafts` writes its own status and messages. A worker prints an item's exception and goes on, so a failed
  `draft.json` write can't end it.
- **`approve` marks the draft `queued` before the job is registered.** Before, a fast worker's `converting` could be
  overwritten by `queued`.
- **`create_app(ctx)`** replaces the global `app`, and routes get the context through `Depends`. The start order is
  fixed: arguments, context, checks of `--tts` and `--advertise`, leftovers, token, then the lifespan loads the drafts
  and starts the workers. Leftovers go first because the cleanup could delete a file a worker is writing. Nothing is
  stopped at shutdown (D-036): cancelling jobs on Ctrl+C would replace the "server restarted" message and slow the
  exit. `ctx.close()` is for tests.
- **`BackgroundInstall`** (`core/background.py`) is used by composition. It holds the lock, the current item, the
  errors per item and the thread, and it refuses a second install, or a delete of the item being installed. Progress,
  "installed" checks, file deletion, and `ZhOcr`'s steps, retries and slow delete stay with their owners. Deleting a
  Hugging Face file with its blob is now one function in `tts/hub.py`.
- **The Chinese OCR uses `/engines/{id}/assets`.** The asset types moved to `core/assets.py` with an `AssetOwner`
  protocol, which `Backend` and `ocr/assets.py` implement. The OCR isn't a fake `Backend`, so it never appears in
  `/settings/tts`. The server takes the OCR owners from `desktop/ocr` and names none. `/info`'s `ocr_assets` gives the
  page the id for each scan language.
- **`AssetRow` gains** `status_key`, `status_params`, `removing`, `installable`, `in_use` and `scan_languages`, so
  the box still shows everything it did. GPU and CPU have whole texts of their own instead of a word put into a
  sentence. The delete check covers scans being cleaned as well as voices.
- **Page:** every owner has its own boxes, refresh timer and error. The hint under the Clean form reads the same rows.
**Why:** Each rule and each piece of state has one owner, and what a module needs shows in its constructor. Tests make
a context in `tmp_path` instead of patching globals, and two contexts can run side by side. A dependency injection
framework would add nothing to one file of wiring. Composition fits the installers better than a base class, because
they share only the locking and the thread. A fake TTS engine for the OCR would have had to be filtered out of every
place that lists engines.
**Consequences:**
- `/ocr/zh` (GET, POST, DELETE) is gone; only this page used it. This bends API v1's "never break" rule (D-032), as
  D-052 did.
- Installing the Chinese OCR when it is already installed answers 200 and does nothing, like every asset (it was 409).
- The OCR box has one more line: its row is named "PaddleOCR". Its Delete button first reads "Deleting…", then, from
  the server's status, "Deleting… (a minute or two)".
- `uvicorn desktop.server.app:app` no longer works. Use `epub2ear-server` or `python -m desktop.server`.
- `desktop/paths.py` is at the `desktop` root, where every package may import it. The root modules import no package
  (LAY-02).
- The old-format branches for `book.json` and drafts are unchanged (D-059 later removed those for `book.json`).
- **Known gap, older than this change:** on Windows, replacing `book.json` while a request reads it fails with
  "Access is denied" (BLD-G01). Fixed in D-058.

## D-057 The server owns the convert rules, statuses and error codes
Status: Accepted · Amends D-032 (error format), D-049 (where its rules are)
**Context:** The rules for which list a draft is in, its buttons, the default chapters and which jobs to show were
written twice, in `app.js` and in the app's `ConvertRules.kt`, next to the server's own checks. A change had to be
made in each. Both clients recognized "not a cleaned book" by the English message. Statuses were plain text
everywhere.
**Decision:**
- **`server/rules.py`** holds the rules as pure functions. Drafts gain `stage`, `default_chapters` and `actions`.
  A draft's detail also gains `start_voice` and `start_speed`. Jobs gain `visible` and `actions`. The approve, cancel
  and discard routes check with the same functions (RULE-09 tries every status).
- **`start_voice`** is only about a library book: its voice, or its language's default. Otherwise it is null, and each
  client uses the voice it remembers. The user chose to keep remembered voices on each device (2026-12-01).
- **`server/status.py`** has every status, stage and error code as `str` enums. The page's frozen objects and the
  app's enums mirror the statuses and stages, and tests compare them. `StrEnum` needs Python 3.11, so the base class
  sets `__str__` and `__hash__` itself. Without them an f-string's text depends on the Python version, and `"review"`
  isn't found in a set that holds `DraftStatus.REVIEW`, because an enum hashes its name.
- **Refusals are `{"detail", "code"}`.** `detail` keeps its text, so older apps still work. There is one general code
  per kind of refusal, and `not_cleaned` is the only one of its own, because it is the only one a client acts on. The
  401 is now a `ServiceError` too.
- **Clients send the chapters they show.** `approve` saves a list of every chapter as null ("all"), so
  `last_chapters` and the job are the same as before.
- **These stay in the clients,** because they depend on what is picked on screen, the device or the language: button
  labels, the "converted 3 of 12" line, "New only", Approve off with nothing ticked, the warnings about mixed voices
  and other languages, voice names, switching the picker's language, and the file type checks before an upload.
- The page's shared picker and the app's dialog for each book stay different (D-049, android A-025).
**Why:** A rule is in one place, next to the check that enforces it. The 10-minute rule for jobs now uses one clock,
so a phone whose clock is wrong shows the right ones. A code can be checked in any language, and rewording a message
no longer breaks a client.
**Consequences:**
- API v1 only gained fields. Older apps ignore them and use their own rules. A newer app needs a server with them
  (android A-028).
- `GET /drafts/{id}` now asks the engine about the voice when the book is in the library. If a cloud engine's voice
  list can't be fetched, `start_voice` is null and the draft can still be read.
- Review on the page: when the library book's voice can't read the book, it now starts on the language's default, as
  the app did. Before, it started on the browser's last voice for that language.
- A new status needs an entry in `rules.py`'s stage table (RULE-02) and in both clients (RULE-13).

## D-058 Replacing `book.json` waits for a reader (Windows)
Status: Accepted · Extends D-008
**Context:** Windows refuses to replace a file that is open. The server reads `book.json` for the library and for the
draft list, which clients ask for every 2 s. When a read and the replacement met, the conversion failed with
"Access is denied" (BLD-G01).
**Decision:** `core/files.py` has `replace_file()`: `os.replace()`, tried again every 20 ms for up to 2 s on
`PermissionError`. `build_book` uses it for `book.json`. Any other error is raised at once.
**Why:** A read takes milliseconds, so a short wait is enough. A lock would have to be shared by every reader, and
wouldn't help with another program that has the file open.
**Consequences:**
- A real permission problem is reported 2 s later, on every system. `book.json` keeps its old content, and approving
  again resumes the conversion, as before.
- Only `book.json` uses it. A chapter's `.m4a` is replaced the same way when it is converted again, but a player can
  keep it open for longer than 2 s (BLD-G02).
- Reading `book.json` while it is replaced could fail too. D-059 fixed that.

## D-059 One `book.json` format, and a one-time upgrade
Status: Accepted · Amends D-035, D-038, D-042 (books from before them) · Extends D-058
**Context:** Every read worked out what older `book.json` files lack: chapter numbers, sizes and times. The same
old-format rules were used by the build, the library and the drafts.
**Decision:**
- **`"format": 2`** is in every `book.json` that is written. `tts/manifest.py` is the only code that reads and writes
  the file. Its strict reader raises `OldFormat` for anything older, with the upgrade command.
- **`python -m desktop.tts.migrate_library`** upgrades old files. It is a dry run unless it gets `--apply`. It prints
  the data folder, upgrades each book on its own, reports the ones it can't upgrade, and then exits with 1.
  `chapter_number()` moved there.
- **Nothing is guessed.** A chapter's size and time come from its audio file, exactly as the server worked them out, so
  phones see the same versions (a missing file gets 0 and 0, as before). `language` is `en`, as every reader took it.
  `chapters_total` is the number of chapters when the book is complete, else null. An unknown `text_sha1` is null,
  which means "not known, counts as converted". Unknown chapter voices and speeds are null too, because the book's own
  are only the latest run's. Values that are there stay, and the audio is never touched.
- **Backups:** each original is first copied, byte for byte, to `backups/book-json-v1/<book_id>/` in the data folder.
  It is outside the book's folder, which counts toward the book's size. A backup is never replaced: another original
  becomes `book-2.json`. The folder is in `.gitignore`, because the data folder is the project by default.
- **The server doesn't start with an old book.** It checks after the arguments and before it cleans, makes or loads
  anything, and prints the two commands. A damaged `book.json` doesn't stop it, as before.
- **An old book copied in while the server runs** isn't listed. Opening it, or downloading a file under its readable
  name, answers 409 with the command. Adding chapters to it fails before anything is written, and the draft shows why.
- **Reads wait too.** On Windows, reading `book.json` while it is replaced can fail with `PermissionError`: 463 of
  about 50,600 reads did in a test that kept replacing the file. The shared reader tries again for up to 2 s, like
  `replace_file()`. `library_state()` doesn't keep the answer when the file can't be read. Before, it could show a
  converted book as not converted until `book.json` changed.
**Why:** The old rules are needed once, not on every read. The user chose that Claude runs the upgrade on their library
after their OK (2026-11-30), so the server only refuses to start and never upgrades by itself.
**Consequences:**
- Updating with an older library needs one extra step.
- A server from just before D-059 can read upgraded books (MIG-M03). If it converts chapters into one, it writes the
  file without `format`, and the upgrade is needed again (from reading its code, not run).
- Draft defaults, the old command and variable names (D-053), cache keys, the repair of damaged cache entries and the
  app's handling of older books on the phone are unchanged.
- To go back, stop the server and copy the backups over the `book.json` files. That loses any chapters added since.

## D-060 ruff and mypy in CI, and no private names across modules
Status: Accepted · Extends D-013, D-033
**Context:** CI had no lint or type check for the Python code. Modules imported each other's `_private` names. Test files imported helpers and the
`api` fixture from each other, which needed `noqa` comments in most of them.
**Decision:**
- **ruff** checks all the Python code (rules `E4, E7, E9, F, I, B, UP`, 120 columns for import sorting). It doesn't
  reformat code or check line length.
  - `fastapi.File(...)` as a default is allowed, because FastAPI declares uploads that way.
  - `ocr/paddle_worker.py` is left out of `B905` and `UP`. It runs in the Chinese OCR's own Python. The user can set
    that one (`EPUB2EAR_OCR_ZH_PYTHON`), and nothing requires 3.10 there, which `zip(strict=)` and newer syntax need.
    Everywhere else it is `strict=False`, which is what `zip()` did before.
  - Sorting the imports can't load `huggingface_hub` before `desktop/__init__.py` sets `HF_HOME` (D-028): any import
    from `desktop` runs that file first, and `huggingface_hub` is only imported inside functions.
- **mypy** checks `core` and `tts` with `check_untyped_defs`, for Python 3.10. `ocr` is only followed for its types.
  Packages with no type information, or that CI doesn't install, are listed by name.
- Both are pinned in `requirements-dev.txt`. The required `test` check runs them before the tests.
- **LAY-06:** no code or test uses another module's `_private` name: no import, attribute (except on `self`, `cls` and
  `super()`) or name given to `setattr()` and the like. A name that others need is public, also when only a test
  replaces it (such as `azure.urlopen` or `piper.ENGINE_MODULE`).
- **Tests:** shared helpers are in `tests/helpers.py`, the `api` fixture in `conftest.py`, and `scanned_pdf()` in
  `scan_factory.py`.
**Why:** ruff's own rule for private imports is a preview rule, and it doesn't see attributes or `setattr()`. Pinning
the tools keeps a new version from failing an unrelated PR.
**Consequences:**
- Until D-064, the other packages in `requirements-ci.txt` weren't pinned, so a new version with other types could fail
  mypy.
- LAY-06 also refuses a private attribute of another object of the same class or file. Nothing needed one.
- `ocr` isn't type-checked. `server` wasn't either until D-076.

## D-061 AZW3 and MOBI unpacked into a temporary EPUB
Status: Accepted · Extends D-005, D-019 · Uses D-020, D-024
**Context:** The user wanted AZW3 and MOBI books. KF8 (AZW3, and MOBI files that hold both formats) contains an EPUB's
files. MOBI6 (older MOBI) is one HTML file whose links are byte positions (`filepos`), and KindleUnpack's package file
labels it `text/html`, which EbookLib doesn't read as a chapter.
**Decision:**
- **Unpack, then clean as an EPUB.** `core/kindle.py` `as_epub()` unpacks the book into a temporary EPUB that exists
  only inside its `with` block. `load_book()` and `normalize()` read that. The report, the default output name, the
  hash and so the book id come from the original file. A book without a title takes the original file's name.
- **`mobi` 0.4.1** (KindleUnpack, GPL-3.0-only) is a required dependency, which the user chose. It is pinned, because we
  call `unpackBook()` and rely on the files it writes. `mobi.extract()` leaves its temp folder behind when it fails.
  It is imported only for a Kindle file (LAY-04).
- **KF8 first.** When a file holds both formats, KF8 is used, because it keeps the headings and the nested TOC.
- **MOBI6 is rebuilt as an EPUB:**
  - It is cut into one document per page break, and its links, TOC and guide point at those documents. In one file,
    contents-page links would all be `#…`, which D-020 ignores.
  - An anchor that opens its document becomes a link to the whole document, except in a book with only one document.
    An anchor just before a page break moves to the next document.
  - A guide reference never covers a whole document that also holds a chapter from the TOC.
  - Text beside block elements gets its own `<p>`. `body_blocks()` reads only the innermost blocks, and a page break
    inside a block leaves more such text.
- **Sections in a flat MOBI6 TOC.** Calibre's MOBI6 loses the TOC's nesting and turns heading tags into font sizes.
  Without them, the samples were cut into 644 chapters instead of 38, 30 instead of 11 and 180 instead of 25.
  `section_flags()` finds the sections, and they are nested again so that D-024 applies.
  - The first TOC entry in a document opens it when at most 20 characters come before it. Later ones are sections.
  - A later entry stays a chapter when it has the same kind of label as an entry that opens a document (`第N章`,
    `Chapter N`, `N …`).
  - It does this only when at least 3 documents are opened this way and they hold at least 80% of the text. A nested
    TOC is left alone.
- **DRM is refused** with a clear message, and never removed. Print Replica gets its own message. KFX and damaged files
  share one. `.azw` and `.prc` aren't accepted.
- **Every EPUB is opened by `parse.read_epub()`**, which passes EbookLib an open file and closes it. Given a path,
  EbookLib leaves the file open when it fails. Windows then couldn't delete the temporary EPUB, so a copy of the book
  stayed in the temp folder.
**Why:** One cleaner for every format keeps its rules in one place. Calibre was not used as the converter: it is a large
separate install that users and CI would need, and it rewrites a book's structure. Font sizes can't replace the headings:
in two samples, chapters and sections have the same size. The label rule is what keeps Smart Notes' chapters. Its
pages also pass the 80% check (97%), although many of its chapters start mid-page.
**Consequences:**
- Calibre copies of the six sample EPUBs in AZW3, MOBI6 and both-format MOBI all give the original's number of chapters.
  17 of the 18 also give the same titles. In Smart Notes' MOBI6, "9 Separate and Interlocking Tasks" starts in the same
  place but is called "THE SIX STEPS TO SUCCESSFUL WRITING", its part's title. No AZW3 or both-format copy lost text.
- The cleaned MOBI6 text can differ when Calibre drops a book's styles. Wrapped footnote lines that D-027 recognises
  by class are read aloud (61 lines in Smart Notes). A superscript class becomes a real `<sup>`, whose digits the
  cleaner drops as a note mark, so "10¹²⁰" is read as "10". That also happens in any EPUB that uses `<sup>` for
  exponents.
- A flat MOBI6 TOC whose page breaks are only at parts, with unlabelled chapters inside, is cut by part (KIN-G02).
- Text beside block elements in KF8 and in ordinary EPUBs is still not read, as before.
- **No book made by a store or KindleGen was tested**, only Calibre's (KIN-G01). The DRM test marks a file as
  encrypted; no real DRM book was tried.
- Existing installs need `pip install -r requirements.txt` once. It adds `mobi` and `standard-imghdr`. `loguru`, which
  `mobi` also needs, already came with Kokoro.

## D-062 CI on Windows and Ubuntu, with Python 3.10 and 3.12
Status: Accepted · Amends D-013, D-060
**Context:** CI ran only on Ubuntu with Python 3.10. The app is used on Windows, and the README promises 3.10–3.12.
Tests for Windows only never ran in CI. Branch protection on `master` requires a check named `test`, and a matrix job
has another name for each combination, so turning `test` into a matrix would have blocked every PR.
**Decision:**
- The `python` job runs on `ubuntu-latest` and `windows-latest`, each with Python 3.10 and 3.12. One failure doesn't
  stop the others. ffmpeg comes from apt, and on Windows from Chocolatey.
- A last job keeps the name `test`. It always runs, and passes only if the result of `python` is `success`. Branch
  protection is unchanged. `android` is still not required.
- ruff runs once (Ubuntu, 3.10). mypy runs on both systems with 3.10, its target. It isn't run with 3.12, where pip
  can install newer packages (such as a numpy that needs 3.12) whose types may not suit that target. Whether it would
  fail there wasn't tried.
**Why:** 3.10 and 3.12 are the oldest and newest supported versions, so they are the likeliest to differ. Without
`if: always()`, a failed matrix would skip `test`, and GitHub counts a skipped required check as passed.
**Consequences:**
- All the tests passed on all four combinations the first time, with no changes to the code or tests.
- The last job was tested on the PR with a temporary commit that failed only Windows + 3.12 (CI-01). Reading the
  workflow wouldn't have proved it.
- Python 3.11 isn't tested. CI still has no Kokoro, PyTorch or GPU (D-013).
- The check takes about as long as its slowest combination, which was Windows: about 2.5 minutes, up from about 1.5.

## D-063 One version number, from the git tags
Status: Accepted · Extends D-033, D-056 · Android A-033
**Context:** `pyproject.toml` said 0.1.0 while the releases were at v0.8.0, and the server didn't say what it runs. The
app's version already comes from `git describe` (A-031).
**Decision:**
- **Package:** `setuptools-scm` (10.x) makes the version from the `v…` tags when the package is built.
  - `no-guess-dev`: after 0.8.0 comes 0.8.0.post1.dev9, never a 0.8.1 that doesn't exist.
  - Without git, such as from a ZIP download, the version is `0+unknown`, which can't look like a release.
  - `include-package-data = false`, because `setuptools-scm` otherwise adds every file in git to the package. It added
    `desktop/docs/`.
- **Running server:** `desktop/version.py` `app_version()` runs the same `git describe` as the app (VER-02). An
  editable install keeps the version from when it was installed, which is wrong after a `git pull`.
  - It asks git only when the project has a `.git`, and `GIT_CEILING_DIRECTORIES` stops git from using a parent
    folder's repository when that `.git` is broken.
  - If git is missing, fails or takes over 5 s, it uses the package's version, else `unknown`. It never stops the
    server.
  - `main()` reads it once and gives it to `AppContext`. A `git pull` doesn't change what a running server reports.
- **Where it shows:** the start-up text, `/info` (`version`), a footer on the page's three tabs and the app's Settings.
  `/info` needs pairing, so other devices don't see it. It is only for people: clients check `api_version`, which is
  still 1, and the OpenAPI version is still the API's.
**Why:** A version that is updated by hand gets forgotten. The PC and the app show the same form, so they can be
compared on the phone.
**Consequences:**
- **Two forms:** Python needs its own form, so the package says `0.8.0.post1.dev9+gc1eb469…` where the server and the app
  say `0.8.0-9-gc1eb469`. The server shows Python's form only when git can't be used. On a clean checkout of a release
  tag both are `0.8.0`.
- Uncommitted changes aren't in the server's version, but they are in the package's (a date at the end).
- A clone without the newest tag counts from an older one, as for the app. CI fetches all the tags and checks both
  versions. The `android` job doesn't, as before.
- An install from before this still says 0.1.0 until `pip install -e .` is run again. The server shows git's version
  anyway, so this matters only without git.
- Building the package downloads `setuptools-scm`. It isn't installed into the venv.

## D-064 `install.ps1`, `start.bat`, `--open` and pinned package versions
Status: Accepted · Extends D-013, D-021, D-050 · Amends D-060
**Context:** Installing took several commands in the right order, and a wrong one could cost the GPU. Versions weren't
pinned, so an install from today could differ from the one that was tested. `requirements.txt` and
`requirements-ci.txt` repeated each other.
**Decision:**
- **Requirements:** `requirements-base.txt` has what both need. `requirements.txt` adds Kokoro's packages, and
  `requirements-ci.txt` adds numpy and httpx. CI still has no PyTorch or Kokoro.
- **`constraints.txt`:** exact versions of everything that goes into `.venv`, also for OCR and Piper, for x86-64 Windows
  and Linux with Python 3.10–3.12. They are the versions from a `.venv` known to work; none had to change.
  - uv makes it from `constraints.in`, with its options in `pyproject.toml` (`[tool.uv]`). PyTorch 2.6.0 is included
    so that every pin fits it, then left out, because its CUDA and CPU builds differ.
  - `setuptools` isn't in `pip freeze`. It is limited to `<80.9`: 81.0.0 makes jieba show a warning, and 84.2.1 no longer
    has the `pkg_resources` that jieba uses when it is there.
  - Versions only, without file hashes. pip refuses extras in this file.
- **`install.ps1`** (Windows PowerShell 5.1) checks Python, ffmpeg, the GPU, the existing `.venv` and what runs from
  it, lists every problem at once, and stops before changing anything.
  - It installs PyTorch first: `2.6.0+cu124` with an NVIDIA GPU (the same rule as `gpu_found()`), else 2.6.0 from the
    CPU index. An installed CUDA build of 2.6.0 satisfies that, so a failed `nvidia-smi` doesn't replace it. A CUDA
    build of another version is replaced.
  - It stops at the first step that fails. At the end it checks that PyTorch is still the same build, runs `pip check`
    and the server command, and says whether PyTorch can use the GPU.
  - It reads `py -0p` instead of running `py -3.12`, because a newer `py` may install the version it is asked for.
  - It never stops a process, deletes a `.venv`, installs system software or changes the PC's execution policy.
- **`start.bat`** runs the server with `--open`, passes its options on, and keeps its window open after an error.
- **`--open`:** a small `uvicorn.Server` subclass opens the page after `startup()`, so only when the server listens.
  The lifespan runs before that. The browser starts in a daemon thread, and a failure only prints a message. Like
  `uvicorn.run()`, it ends normally on Ctrl+C and with exit code 3 when the port is taken. Without `--open`, the server
  still uses `uvicorn.run()`.
- **`.gitattributes`:** CRLF for `.bat` and `.ps1`, LF for `gradlew`, and binary for the Kindle test files. There is no
  rule for all files, so no other file changed.
**Why:** One script and one double-click. Everyone gets the versions that were tested, and CI tests them too. Looking
before changing anything means a problem leaves the install as it was.
**Consequences:**
- **Updating the pins:** empty `constraints.txt` first, because `constraints.in` reads it through `-c`. Then run
  `uv pip compile constraints.in -o constraints.txt`, which takes the newest versions. To keep the versions of a `.venv`,
  also add `-c <file>` with its `pip freeze`, without the torch packages, the `-e` line and packages from a URL.
- uv isn't part of the project: install it in a venv of its own. It can download Python versions and keep a cache in the
  user's folders. `UV_PYTHON_DOWNLOADS=never` stops the downloads, and `UV_CACHE_DIR` moves the cache.
- Other systems, such as Windows on ARM, get no pins.
- `requirements-ocr.txt` always has the CUDA build, so on a PC with the CPU build it replaces PyTorch (a 2.5 GB
  download). `install.ps1` then keeps that build.
- spaCy's English model (`en_core_web_sm`) isn't pinned. Kokoro downloads it on first use, as before.
- A failure partway through an install can leave `.venv` half updated. Running the script again finishes it.
- **Not tested:** a PC without an NVIDIA GPU (the real CPU install), a real install with Python 3.11 or 3.12 (CI
  installs only its own packages there), newer GPUs, and the double-click itself. Resolving shows that the versions fit
  together on those Pythons, not that they run.

## D-065 A smoke test with the real Kokoro, run by hand
Status: Accepted · Extends D-013, D-062
**Context:** Every automated test uses a fake voice, and CI has no PyTorch or Kokoro. A change that breaks real speech,
such as a new package version, passes them all.
**Decision:** `python -m tests.smoke` cleans and converts a made-up one-chapter book with the real Kokoro and ffmpeg,
in English, or in Chinese with `--lang zh`.
- It uses a temporary folder as its data folder and deletes it at the end. So it never touches the library, drafts or
  settings. Models come from the project's cache, and missing ones are downloaded as usual. In a new `.venv`, the first
  English run also installs spaCy's `en_core_web_sm` there (D-064).
- **What it checks:** `book.json` has the cleaned book's sentences, and their times follow each other and span the
  chapter. It decodes the audio and compares its length with `book.json`. The number of characters per second must be
  plausible, and no sentence may be silent.
- **Exit codes:** 0 passed, 1 failed, 77 skipped (no PyTorch, or it can't use a GPU). `--cpu` runs it without a GPU,
  but still needs PyTorch. A PyTorch that is installed but can't be imported is a failure, not a skip.
- pytest doesn't collect `tests/smoke.py`. `tests/test_smoke.py` tests its checks and exit codes in CI, with a tone
  instead of a voice.
**Why:** "The file exists" would also pass for silence. It is in `tests/` because a new top-level folder would be a
component with its own docs. A skip has its own exit code, so it can't be taken for a pass.
**Consequences:**
- Nobody is reminded to run it. Run it after changing package versions, the converter or the Kokoro backend.
- It can't tell whether the words are right: wrong or garbled speech of a normal length passes. Listen for that.
- It calls `normalize()` and `build_book()` directly: the commands, the server, OCR, Piper and Azure aren't covered.
- It uses the language's default voice. For Chinese, that is v1.1-zh's if it is installed, so one run never tests both
  Chinese models.
- A process that is killed leaves its folder (`epub2ear-smoke-*`) in the system's temp folder.

## D-066 `--host`, an upload limit, and pairing checked before the upload is read
Status: Accepted · Extends D-037, D-057, D-064
**Context:** The server always listened on every address, and an upload could be any size. FastAPI reads a whole
upload into a temporary file before it runs a dependency or a route. So a check in a route comes too late, and
`require_pairing` did too: a 20 MB upload from a device that wasn't paired was read to the end before its 401. Any
device on the network could fill the disk.
**Decision:**
- **`server/limits.py` `BodyLimit`**, a middleware for everything under `/api/v1/`:
  1. It checks the pairing first, so nothing is read from a device that isn't paired. The dependency from D-037 stays
     too.
  2. A `Content-Length` over the limit is refused unread.
  3. It counts the body as it arrives, because a chunked one has no `Content-Length`, and stops at the limit. FastAPI
     would answer a failed read with its own 400, so the middleware answers instead. Starlette closes its temporary
     files.
- The answer is 413 with the code `too_large` and a message that names the limit and the option. The default is
  1024 MB (the user's choice; scans can be hundreds of MB), and `--max-upload-mb` changes it.
- **`--host`** takes only `0.0.0.0` (the default) or `127.0.0.1`. With `127.0.0.1` no phone can connect. So there is no
  mDNS, `/info` has no `urls` or QR code, the page and the console say so, and `--advertise` is refused
  (`EPUB2EAR_ADVERTISE` is ignored). `--open` still opens `localhost`.
- **Plain HTTP and one token for all devices stay** (the user's choice). The READMEs say to use the server only on a
  trusted network or through a VPN that encrypts traffic, such as ZeroTier.
**Why:** Only a middleware sees a request before FastAPI reads its body. With one LAN address as the host, `localhost`
wouldn't answer, and the PC's page at that address needs pairing (D-037): nothing could show the first QR code. A home
PC can't easily get a certificate that browsers trust. A self-signed one needs a new app, a new pairing of every phone,
and a warning in every other browser.
**Consequences:**
- The limit is for the whole request: the file and the few hundred bytes of form around it.
- It is per upload. A paired device can still fill the disk with many uploads, and during each one the PC holds both
  the temporary file and the draft's copy. Making a draft also reads its whole file into memory for its hash, as before.
- A client that is still sending gets the answer: checked on the same PC with Python's HTTP client (LIM-05) and in
  Chrome (LIM-M01). In Chrome it isn't instant: 8–12 s for 512 MB. The app wasn't tried (LIM-G01). The message is in
  English, like other messages from the PC.
- An unknown path under `/api/v1/` is now a 401 for a device that isn't paired, not a 404.
- Anyone who can watch the network can still read the token and the books (AUTH-06).

## D-067 The token is never in a URL the server reads
Status: Accepted · Amends D-037 · Android A-035
**Context:** A browser can't send a header with audio, covers and downloads, so their URLs had `?token=`, also in the
app. URLs end up in histories and download lists. In the app, the system's media controls got the cover's URL with the
token in it.
**Decision:**
- **The server ignores `?token=` everywhere**, at once, also for older apps (the user's choice).
- **Browsers:** `POST /session` sets the cookie `epub2ear-token`. It needs pairing like every route, and the cookie
  itself doesn't count there. The page calls it on every load, before it shows anything, when it has a token. So a
  browser that was paired before doesn't have to scan again.
- **The cookie counts only for GET and HEAD**, and only for what a browser loads by itself: `/books/{id}/files/{name}`,
  `/drafts/{id}/std.epub` and `/voices/{voice}/sample`. An `Authorization` header comes first, even a wrong one.
- It is `HttpOnly`, `SameSite=Strict` and only for `/api/v1`, and it ends with the browser session. It can't be
  `Secure`: a browser wouldn't send it over plain HTTP (D-066).
- **The app** sends the header with these requests too (A-035).
- The QR code stays `…/#token=…`. A browser never sends that part to the server, and the page removes it.
**Why:** A browser also sends cookies without being asked. A cookie that counted for other requests would let other
pages act on the PC, if `SameSite` didn't hold. On these three kinds of GET, it can only read files. The token stays in
`localStorage` for the header, so asking for the cookie again on each load costs one request.
**Consequences:**
- **Update the app first, then the PC.** A new app works with an older server, which already takes the header. An
  older app with the new server can't stream or show the PC's covers. Its downloads and the books on the phone still
  work.
- The cookie's value is the token, so `--new-token` ends it too. Page scripts can't read the cookie, but they can still
  read the token in `localStorage`.
- Cookies don't depend on the port. Two servers at the same address overwrite each other's, until the page is loaded
  again.
- A browser that blocks cookies can't play audio, show covers or download from another device.
- Checked in Chrome on the PC, through its LAN address (AUTH-M01). Not on a phone's browser.

## D-068 Dependabot for the actions and the app's libraries
Status: Accepted · Related to D-062, D-064, android A-002, A-020
**Context:** Nobody is told when a workflow's action, or a library or Gradle version in the app, is out of date.
**Decision:** `.github/dependabot.yml` asks for weekly update PRs:
- **Actions** (`/`): all updates in one PR.
- **Gradle** (`/android`: the version catalog and the Gradle wrapper): minor and patch updates in one PR, and one PR
  for each major update. At most 3 are open at a time (2 for actions).
- **A version must be 7 days old** (`cooldown`) before it is suggested, **except for `androidx.*`**, which has no wait.
  In the first run, 7 of the 28 Gradle dependencies (core-ktx, activity, lifecycle and Media3) had every version
  rejected, although the run passed. Google's Maven gives no date for those versions, and Dependabot rejects a version
  without a date (dependabot-core issues #16043 and #16055, both open on 2026-12-01). Its 3-day default does the same,
  so removing `cooldown` wouldn't help. Remove the exception once that's fixed.
- **Not Python.** `constraints.txt` is worked out as a whole, together with the PyTorch version (D-064). Dependabot
  can't run the command that makes it.
**Why:** A merged Gradle update goes into the APK signed with the release key (A-020), so 7 days leave time for a bad
release to be noticed. For AndroidX, updates without that wait are better than none: they are still PRs that someone
has to merge. Major updates can need code changes, and in a group one of them would block the others.
**Consequences:**
- **Branch protection doesn't require `android`** (D-062), so a Gradle PR can be merged while that job fails. Check it
  by hand before merging. Nothing is merged automatically.
- Merging a Gradle PR builds a new signed APK. The tests don't play audio or scan a code, so try larger updates on a
  phone first.
- CI doesn't run `apk.yml` on PRs, so a green PR doesn't show that an action's update works there. Look at its next run.
- A new version can need a newer `compileSdk` or JDK (A-002), which Dependabot doesn't change.
- GitHub's docs list every setting used here as supported for both. They don't say outright that the `gradle` entry
  alone covers the wrapper, or that a major update outside the group gets its own PR. Both are expected (CI-02).
- Version updates only. Dependabot's security updates are off in the repository's settings, and this doesn't change
  them.

## D-069 Short READMEs, a user guide, and English developer docs
Status: Accepted · Amends D-041 · Related to android A-018
**Context:** Each README had about 400 lines or more. Quick-start steps, rare options and developer notes were all on
one page, in three languages.
**Decision** (the user's choice):
- **The READMEs stay in three languages** and keep what a new user needs: overview, features, requirements, install and
  update, quick start, connecting a phone (with the security warning), getting the APK, the most common problems and
  the license.
- **`docs/guide.md` and its two translations** hold the rest of the user help: manual install, optional parts, the
  command line, configuration, installing over USB, using the app, background playback, languages and more
  troubleshooting.
- **`docs/development.md` is only in English:** project structure, tests, building and releasing the app, and the
  roadmap. The Chinese versions of those sections are gone.
- The root `docs/` folder isn't a component. It holds user help and project-wide notes, so it doesn't have the four
  component docs. Those stay in `<component>/docs/`.
**Why:** A new user finds the install steps quickly, and Chinese readers keep all the user help. The component docs
were already only in English, so the developer notes now match them.
**Consequences:**
- A change to a README or the guide is made in all three languages in the same PR. DOC-03 compares both with their
  translations, but not their wording. DOC-04 checks their links, and that a Chinese page links to the Chinese guide
  or README.
- Links from elsewhere to a section that moved out of a README now open the README at its top. The v0.9.0 release
  notes aren't affected, because they link to the README at that tag.
- Two differences that DOC-03 can't see are fixed: both Chinese READMEs left Piper out of the first feature, and only
  the Traditional Chinese one named Funtouch OS in the USB steps.
- One statement changed in all three languages. The first feature said that books never leave your devices. That's
  wrong with the Azure engine, which sends the text to Microsoft, so it now names that exception.
- Azure is still marked as not tested against the real service.

## D-070 The PC stays awake while a book is cleaned or converted
Status: Accepted · Related to D-010, D-029
**Context:** Windows went to sleep in the middle of long conversions. Requests from a phone don't count as activity.
**Decision:**
- **`server/power.py`:** `keep_awake(on)` calls `SetThreadExecutionState` with `ES_CONTINUOUS | ES_SYSTEM_REQUIRED`, and
  with `ES_CONTINUOUS` alone to take it back. The screen can still turn off. It does nothing on other systems. If the
  call fails, it prints a message and the work goes on.
- **`Worker` calls it:** on when it takes an item, off when its queue has been empty for `linger_s` seconds or its
  thread ends, also after a failed or cancelled item. The queue only has queued work, so "queued or running" needs no
  other check. The wait is the queue's own timeout, in the same thread.
- **30 more minutes after the last conversion** (the user's choice, added with android A-036), however it ended
  (`jobs.AWAKE_AFTER_S`). A phone can then see that it finished and download the chapters. Cleaning has no such wait.
- **Cleaning counts too** (the user's choice). A long OCR scan, or "clean & convert" before its job exists, could
  otherwise be interrupted. The clean and convert workers each make their own request.
**Why:** The request belongs to the thread that made it, so the same thread must take it back. Job listeners can't do
that: cancelling a queued job calls them in a request's thread. In the worker, one change covers both queues.
**Consequences:**
- It doesn't stop the user from putting the PC to sleep (Start menu, power button, lid).
- **On battery it may not last.** For power requests made with `PowerSetRequest`, Microsoft says that a PC with Modern
  Standby on battery ends them 5 minutes after the sleep timeout. Its page for `SetThreadExecutionState` doesn't
  mention this. We assume it's the same, and haven't tested it. The guide says to plug the PC in.
- Only the server does this. `epub2ear-convert` and `epub2ear-normalize` don't.
- The 30 minutes is fixed and downloads don't extend it. After that the PC can sleep as usual, even while a phone
  downloads chapters.
- Checked on a PC with Modern Standby, by reading Windows' state from another process (PWR-M01). Not checked:
  `powercfg /requests` (it needs an admin terminal), and a conversion that runs past the sleep timeout (PWR-G01).

## D-071 TXT encodings: GB18030, Big5 or cp1252, by how many characters are common
Status: Accepted · Amends D-042
**Context:** TXT files were tried as UTF-8, GB18030, then cp1252, and the first that fit was used. Two kinds of file
became garbage with no error:
- **Big5:** nearly all of it is also valid GB18030. "第一章 從前有一個國王" became "材彻 眖玡Τ瓣…".
- **English in cp1252**, when its only curly quotes are apostrophes: "It’s" became "It抯". Most books also have
  a quote before a space, which isn't valid GB18030, so they were read correctly.
**Decision** (after UTF-16 with a BOM and UTF-8, which are unchanged):
1. A file that isn't valid GB18030 is read as cp1252, else latin-1, as before. It can't be Big5: every two-byte
   character of `cp950` and `big5hkscs` is also valid GB18030 (all were checked).
2. Otherwise it is also read as `cp950`, or as `big5hkscs` if that fails. The reading with more **common characters**
   (a set of about 180, Simplified and Traditional, in `parse.py`) is used. A tie stays GB18030.
3. If that reading has more ASCII letters than Chinese characters, and fewer than 10% of its Chinese characters are
   common, the file is read as cp1252, else latin-1.
**Why:**
- A wrong reading gives rare characters. The example has 8 common ones as Big5, and none as GB18030.
- Python's `big5` can't read 裏, 恒 or 碁, so books with them would still be garbage. `cp950` (Windows' Big5) can. Hong
  Kong's characters (嘅, 喺) need `big5hkscs`, which reads some punctuation differently, so it comes second.
- The whole text is counted, because the start of a Chinese file can be in English. `Counter` does it in one pass
  without a list of every match. A 14 MB Big5 file takes about 1 s and 41 MB (with lists: 14 s and 510 MB).
- Step 3 needs both conditions. A short Chinese text can have no common character ("早晨"), and an English text can
  quote Chinese.
- **Checked on the samples' text**, saved in these encodings and cut into pieces of 10 to 20,000 characters. From 40
  characters up, every Chinese piece in GB18030 or `cp950` was right, and at least 11% of its Chinese characters were
  common. Every English piece was right, with all its quotes or only apostrophes. The only differences in longer
  `big5hkscs` pieces that were looked at (1,000 characters) were a slash, read as `cp950` (／ became ∕).
**Consequences:**
- **Gap (ZH-G04):** every encoding must fit the whole file. A Big5 file that neither codec can read, with a damaged
  byte or custom characters, can still become garbage.
- A very short text can still be read wrongly. A few pieces of 10 to 20 characters were, which is less than a chapter's
  minimum (40).
- Accented text in other languages can still become garbage: short pieces of a Hungarian book did, because some
  accented letters happen to form common characters (`ég` → 間). Pieces of 1,000 characters or more were right. Such
  books are refused anyway (D-018).

## D-072 The page loads the library again only when a status or a chapter count changes
**Status:** Accepted · Related to D-049, D-057
**Context:** The page asks for the jobs and drafts every 2 s, and loaded the whole library (`GET /books`) when
`status + done` of a job changed. `done` counts sentences, so a conversion loaded it on many of these refreshes.
**Decision:** `librarySig(jobs, drafts)` is a pure function of each job's id and status, and each draft's id and number
of `converted` chapters. The library loads when its result differs from the one at the last successful load. That
starts as `null`, so the first load also happens without jobs. A failed load is tried again on the next refresh.
**Also fixed:** `getJSON` doesn't look at the HTTP status. When `GET /books` answered with a JSON error, the page showed
"No books yet." and counted it as loaded. The next change of `done` hid this; with fewer loads, it would have stayed
longer. `loadBooks` now throws unless the answer is OK. `getJSON` itself is unchanged, as other calls use it.
**Why:** The drafts are asked for anyway, and have `converted`, so the API needs no change. The server works it out
again only when the cleaned file's or `book.json`'s modification time changes.
**Consequences:**
- In a one-chapter conversion with 107 refreshes, the page loaded the library 2 times instead of 32 (UI-42).
- A new or deleted draft also loads it once, even if its book isn't in the library.
- Converting a chapter again doesn't change the count. Its new length shows when the job's status changes.
- A book changed by something else, such as the command-line tools, shows on the next change or page reload. With its
  cleaned draft on the page, a new number of its chapters is such a change.

## D-073 The page's behavior is tested with Node and a small fake page, without npm packages
**Status:** Accepted · Related to D-013 (CI), D-062 (the `test` check)
**Context:** `app.js` had no behavior tests. Some pytest tests read its text, which can't show what it does: the bug
with JSON errors in D-072 was only found in a browser.
**Decision:**
- `tests/web/app.test.cjs` uses Node's own `node:test`. `tests/web/page.cjs` runs the real `app.js`, unchanged, in
  `node:vm`, with a fake page, `fetch`, storage, timers and dialogs. The translations are the real files. The 2 s
  refresh runs only when a test asks, so nothing depends on time.
- The fake page makes elements only for the buttons and books in the HTML that `app.js` writes. A test calls a
  button's real `onclick`.
- `tests/test_web_behavior.py` runs them, so they count for the required `test` check. It also checks that every test
  ran. Without Node it is skipped on a PC, but fails in CI.
- All four Python jobs in CI install the same fixed Node version, 24.22.0.
**Why:**
- The page has no build step and no npm packages. jsdom or Playwright would add packages to keep up to date, and
  Playwright a browser too.
- The code under test is the file the page uses, not a copy, and it needs no exports.
- A skipped test would let CI pass with the page untested.
**Consequences:**
- When the tests were added, 25 deliberate changes to `app.js`, one at a time and only in memory, each made at least
  one test fail. Two were the code from before D-072: its comparison, and no check of the HTTP status.
- It isn't a browser: layout, CSS, invalid HTML and real clicks still need the manual cases. Most of the page isn't
  covered yet (see the gap in `test-cases.md`).
- If `app.js` uses a browser feature that the fake page doesn't have, the tests can fail until it's added.
- Dependabot can update `setup-node` (D-068), but not the Node version in `ci.yml`. That is changed by hand.

## D-074 Download a whole book as a zip, made while it is sent
**Status:** Accepted · Amends D-034 (which had no zip) · Extends D-067 (the cookie's paths)
**Context:** Saving a book from the web page took one click per chapter. The user asked for "Download all".
**Decision:**
- `GET /books/{id}/download` sends `Book Title.zip` with the chapters converted so far and the cover, under their D-034
  names. The button is on the book's page and gives the count when the book is only partly converted.
- `zip_stream()` makes the zip while it is sent, without compression.
- When a chapter's audio is missing, the answer is 409 before anything is sent, not a zip with a gap.
- A very long title pushes the chapter number out of the 200-byte name, so chapters would get equal names. Then all
  files in the zip keep their stored names (`ch000.m4a`).
- The pairing cookie counts for this path too: a browser loads it by itself, and it only reads files.
**Why:**
- One download per chapter from the page makes browsers ask for permission, and leaves many loose files.
- A zip made first would need the book's size again on the disk, and a wait. `.m4a` hardly compresses.
**Consequences:**
- The size isn't sent ahead, so the browser shows no percentage. A broken download starts over. The Android app keeps
  fetching the files one by one, which resume.
- The zip has its sizes after each file, not before. Windows Explorer and Python read it. A tool that reads a zip from
  front to back, without its index, may refuse it.
- A chapter's file is open while it is sent, as in a single download, so BLD-G02 applies here too.
- Checked in Chrome and Windows Explorer (UI-M49).

## D-075 Browsers check for new page files on every load
**Status:** Accepted · Related to D-074
**Context:** After the update with "Download all", the user's button had no text and did nothing. The server sent
`app.js` without `Cache-Control`, so the browser guessed how long its old copy was good for, and ran it with the new
`index.html`. Every update of the page could do this.
**Decision:**
- `/` and `/static/*` are sent with `Cache-Control: no-cache`: the browser keeps its copy, but asks each time.
- `index.html` loads `app.js?v=2` and `app.css?v=2`, and `app.js` fetches the translations with `cache: 'no-cache'`.
  That gets past copies kept from before the header. The number doesn't have to change with later updates.
**Why:** An unchanged file costs one small request (304). A version in every address would need a build step or
rewriting the page, and someone to keep it right.
**Consequences:** Checked in Chrome by replaying the update with one browser profile (UI-M50).

## D-076 mypy checks the server too
Status: Accepted · Amends D-060
**Context:** mypy checked only `core` and `tts`, so newer server code (`limits.py`, `power.py`, the zip stream) wasn't
type-checked.
**Decision:**
- `desktop.server` is in mypy's `packages`, with the same settings as the others.
- The `pydantic.mypy` plugin is on. Without it, mypy says that model fields declared as `Field(None, ...)` are required.
- `types-qrcode` is pinned in `requirements-dev.txt`, instead of ignoring the missing types of `qrcode`.
**Why:** The 24 errors were fixed with types, with no new ignores. None was a bug that a user could meet.
**Consequences:** `ocr` is still only followed for its types. On a PC with the speech and OCR engines installed, the
first run takes a few minutes, because mypy also reads those packages. Later runs use its cache.

## D-077 The library list reads a `book.json` again only when it changed
Status: Accepted · Related to D-058, D-072
**Context:** `GET /books` read every book's whole `book.json`, with the timestamps of every sentence, to send a few
fields of each. That got slower with every book.
**Decision:**
- `Library.books()` keeps the fields it needs from each `book.json` in memory. It reads a file again when its
  modification time or its size is different.
- Both are looked up before the file is read, so a file that is replaced meanwhile is read again on the next request.
- `converting` and `size_bytes` are worked out on every request, because they change without `book.json`.
- A file that can't be used (damaged, an old format) isn't remembered. A deleted book is dropped with the next list.
**Why:** `write_manifest()` replaces the file, so its modification time changes with every write. A summary file next
to each `book.json` would be a second copy to keep right, and would only save the first request after a start.
**Consequences:** The first list after a start still reads every book. An edit by hand that keeps both the time and the
size of the file isn't noticed until the server starts again.

## D-078 The server picks the voice for a language
Status: Accepted · Extends D-057 · Amends D-043 · android A-037
**Context:** The rule for which voice a picker shows was written three times: `preferredVoice()` in `app.js`,
`ConvertRules.kt` in the app, and `start_voice()` in `rules.py`. They had drifted apart: when another language was
picked, the page went back to the last voice picked for it, and the app went to its default.
**Decision:**
- **`rules.pick_voice(backend, lang, prefer)`** is the only rule: the first voice of `prefer` that is offered and speaks
  the language, else the language's default. `start_voice()` uses it for a library book's voice.
- **`GET /voices/start`** gives its answer. The clients ask when a picker is first shown, when another language is
  picked, and for a book in Review.
- **The remembered voices stay on each client** (D-057). It sends all of them, whatever their language, because the rule
  skips those that don't speak the asked one. The client still says which language to start in.
- **The page** counts only the newest question of each picker. A voice picked by hand meanwhile stays. Convert, Approve
  and the uploads wait for the answer. If there is none, the picker goes back to the language it had and shows why.
- The app now goes back to the last voice picked for a language, as the page does.
**Why:** One rule, tested once. A request for each change of language is cheap, and sending the remembered voices with
it means the server has nothing to store for each device.
**Consequences:**
- API v1 only gained a route. `start_voice` and `default_voice` stay, so older apps work as before.
- A newer app needs a server with the route (android A-037).
- Which voice a conversion uses is still checked when it is approved (`voice_for()`, D-043).

## D-079 `core` is given the function that reads scanned PDFs
Status: Accepted · Amends D-033
**Context:** `core` must not depend on the other packages, but `normalize()` imported `desktop.ocr` inside the function
to read PDFs. `test_layers.py` needed an exception for it, and `ocr` imports `core`, so the two depended on each other.
**Decision:**
- `normalize()` takes `read_scan`, a function that reads a PDF with OCR, or returns nothing when the mode is `auto` and
  the PDF isn't a scan. `desktop.ocr.scanned.read_scan` is the one in use, and `Drafts` passes it.
- A PDF without it is refused, unless the OCR mode is `never`. Otherwise a scan would be read without OCR and nobody
  would know why its text is missing.
- The command `epub2ear-normalize` reads scans too, so its `main()` moved from `core/normalize.py` to `ocr/clean.py`. Its
  name and options are the same.
**Why:** The dependencies now go one way with no exception. `normalize()` can be tested without OCR.
**Consequences:** The installed command holds the module's name, so an existing install must run `install.ps1` or
`pip install -e .` again after updating. Until then `epub2ear-normalize` stops with "cannot import name 'main'". The
README's update steps already include `install.ps1`, and the guide's list of problems has the error. The server isn't
affected.
