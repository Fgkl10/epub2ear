# HTTP API v1

The JSON API served by `desktop/server/api.py` (D-032). It is the one description of the API: other docs link here
instead of repeating it. The live schemas are in `/openapi.json` (browsable at `/docs`) while the server runs. The
`book.json` manifest that `GET /books/{id}` returns is described in [architecture.md](architecture.md#bookjson-manifest).

## Rules

The web page and the Android app use the same API. All paths are under `/api/v1`, and the schemas are in
`/openapi.json` (browsable at `/docs`). A breaking change goes into a new `/api/v2`; v1 keeps working. Uploads are
multipart, every other body is JSON. `test_api01` pins the exact route list.

Every refusal is `{"detail": "...", "code": "..."}` (D-057). `detail` is English text to show; clients check only
`code` (`ErrorCode` in `server/status.py`):

| Status | `code` | When |
|---|---|---|
| 400 | `invalid` | Invalid input |
| 400 | `not_cleaned` | `POST /drafts/cleaned` with a book that isn't cleaned: clients offer to clean it |
| 401 | `not_paired` | No token, or a wrong one (below) |
| 404 | `not_found` | Unknown id |
| 409 | `conflict` | Wrong state |
| 413 | `too_large` | The request is larger than `--max-upload-mb` (1024 MB by default, D-066). It isn't read further |
| 503 | `unavailable` | Azure's voice list can't be fetched and none is saved (D-048), or the voice sample can't be made |

A refusal gets a code of its own when a client has to tell it apart. FastAPI's own errors have no code: a 422 (a
missing field, or one of the wrong type) has a list as its `detail`, and an unknown path or method has its usual text.
 `tests/test_android_contract.py` pins the shape of `/info`, `/books` and `/books/{id}` that the Android
app decodes (android/docs A-010, AND-01): a field change there means updating the app's models and its fixtures.

## Pairing (D-037)

Every route needs pairing (D-037). From the PC's own page (loopback, with a local `Host` and `Origin`), nothing is
needed. From any other device, the
request must carry the token from the QR code, as `Authorization: Bearer <token>`. A browser can't send a header with
`<audio src>`, `<img>` and download links. For those, it calls `POST /session` with the header, which sets the cookie
`epub2ear-token`. The cookie counts only for GET and HEAD of `/books/{id}/files/{name}`, `/books/{id}/download`,
`/drafts/{id}/std.epub` and `/voices/{voice}/sample`, and only when there is no Bearer header. `?token=` is ignored (D-067). Without the token
the answer is 401
`{"detail": "Pair this device: scan the QR code shown on the PC", "code": "not_paired"}`, before any of the body is
read and also for an unknown path under `/api/v1/` (D-066).

Not under `/api/v1`, and open to every device: `GET /` (the web page), `/static/*` (its files), `/docs` and
`/openapi.json`.

## Routes

| Method & path | Purpose |
|---|---|
| `GET /info` | `{api_version: 1, version, name, url, qr_svg, urls, voices, default_voice, languages, ocr_modes, ocr_langs, ocr_assets}`. `version` is the version of epub2ear the server started with, such as `0.8.0-9-gc1eb469`, or `unknown` (D-063). It is only to show; check `api_version`. `ocr_langs` is `["en", "zh"]`, the OCR languages an upload may pick (D-054). `ocr_assets` is `{"zh": "ocr-zh"}`: for each scan language whose OCR is installed from Settings, the id to use in `/engines/{id}/assets` (D-056). `urls` lists every address of the PC, the default first, each as `{address, adapter, url, pair_url, qr_svg}` with `pair_url` = `<url>/#token=<token>`. `url` and `qr_svg` are the first entry's. With `--host 127.0.0.1` no phone can connect: `urls` is empty, `qr_svg` is null and `url` is the `localhost` one (D-066). `languages` is `[{code: "en"\|"zh", voices, default_voice, voice_details}]` (D-043), the current backend's (D-045; Azure voice ids look like `en-US-AvaNeural`, with no traits, D-048); `voices` is all of them in one list and `default_voice` the English default, for apps before that. `voice_details` holds the same voices in the same order as `{id, gender: "female"\|"male", accent: "us"\|"gb"\|null, name, number, traits}`, except a voice of unknown gender (a Piper own voice, D-050), which is left out so clients show its id. In it, `name` is the voice's own name (null for a numbered voice), `number` a numbered voice's number, and `traits` measured words from `low`/`high` and `slow`/`fast` (D-046) |
| `GET /settings/tts` | The speech engine (D-045): `{backend, backends: [{id, name, available, reason, note_key}], fixed_by}`; `note_key` is an i18n key of the web page shown while that engine is picked or not set up (Azure's privacy and cost note, D-052); `fixed_by` is `"--tts"` or `"EPUB2EAR_TTS"` (the old `"EBOOK_AUDIO_TTS"` when that variable set it, D-053) when the server's start fixed it, else null. `available` is false, with `reason`, for a backend that can't be used now: `azure` without `AZURE_SPEECH_KEY`/`AZURE_SPEECH_REGION` (D-048), `piper` without the `piper-tts` package (D-050; with no voice downloaded it can still be picked, and converting is refused with 400 until one is) |
| `PUT /settings/tts` | JSON `{backend}` → the same as GET; saved in `settings.json` for the next start. 400 for an unknown backend, one that isn't `available`, or Azure rejecting the key or region (its voice list is fetched here); 409 while a conversion is queued or running, or when `fixed_by` is set |
| `GET /engines/{engine}/assets` | What an engine lets the user download, delete or tick in Settings (D-052): `EngineAssets` = `{engine, groups}`, explained below. Any speech engine, not only the one in use, or an OCR engine from `/info`'s `ocr_assets` (D-056). 404 for an unknown engine |
| `POST /engines/{engine}/assets/{asset}` | Install the asset (a download runs in the background: poll GET) or, in a toggle group, tick it → `EngineAssets`. Nothing happens when it is there already. 404 for an unknown asset, 400 when the engine refuses (Piper without the `piper-tts` package, a Chinese OCR set with `EPUB2EAR_OCR_ZH_PYTHON`), 409 while another download runs. The Chinese OCR also answers 409 while it is being installed or deleted |
| `DELETE /engines/{engine}/assets/{asset}` | Delete it or, in a toggle group, untick it → `EngineAssets`. 409 while a queued or running conversion uses one of its `voices`, while a scan in one of its `scan_languages` is being cleaned or read, or while it is being installed or deleted; 400 when the engine refuses (a language's last offered Kokoro voice, a Piper voice file the user put in `models/piper/`, a Chinese OCR set with `EPUB2EAR_OCR_ZH_PYTHON`); 404 for an unknown asset. Deleting the Chinese OCR takes a minute or two: GET says `removing` meanwhile |
| `POST /session` | Sets the cookie a paired browser needs for files ([Pairing](#pairing-d-037)) → `{ok: true}`. `HttpOnly`, `SameSite=Strict`, `Path=/api/v1`, until the browser closes. Apps don't need it (D-067) |
| `GET /qr?address=` | An `Address` (adapter `"typed"`) for an address typed by hand: a host name, IPv4 or `[IPv6]`, with an optional `:port` (otherwise the server's port). 400 for anything else: a scheme, a path, spaces, or a port outside 1–65535 |
| `GET /voices/start?lang=&prefer=` | The voice a picker shows for a language (D-078): `{language, voice}`. `prefer` can be repeated and holds the voices the client would like, the best first, in any language: the book's, then the ones it remembers. The first one that is offered and speaks `lang` is picked, else the language's default. `language` is the engine's first one when it has no voice for `lang`. `voice` is empty when the engine has no voices (Piper before a download). 503 when a cloud engine's voice list can't be fetched |
| `GET /voices/samples` | The voice samples kept on the PC: `{count, bytes}` (D-047) |
| `DELETE /voices/samples` | Delete them → `{count: 0, bytes: 0}`; waits for a sample being made. The next ▶ of each voice makes it again |
| `GET /voices/{voice}/sample` | ~5 s m4a of the voice reading a fixed sentence, English or Chinese by the voice's language (made once, then cached); 404 for a voice not offered (Kokoro: a voice not ticked in Settings still plays, D-051) now |
| `POST /drafts` | Upload and clean. Multipart `file` (`.epub`, `.azw3`, `.mobi`, `.pdf` or `.txt`; another type is a 400 `invalid`. A book that can't be read, such as one with DRM, gets the draft status `error`, D-061), `voice`, `speed` (0.5–2.0), `auto`, `ocr` (`auto`/`always`/`never`, PDF only), `ocr_lang` (`en`/`zh`, default `en`: the scan's language, which picks the OCR engine, D-054; another value is a 400 "OCR language must be one of …") → `{draft_id}`. Waits for review, or converts at once with `auto=true` (replaces the old `/api/clean` and `/api/convert`) |
| `POST /drafts/cleaned` | Multipart `file` (a cleaned `.std.epub`), `voice`, `speed` → `{draft_id, job_id}`. No cleaning; converted at once. 400 `not_cleaned` for anything without the `ebook-audio:normalized` marker |
| `GET /drafts` | All drafts (`Draft`: status, message, OCR mode, `ocr_lang` (`en` for drafts saved before it), OCR progress, chapters, checks, job and book ids, `converted`), with what can be done with each (`stage`, `default_chapters`, `actions`: [below](#what-can-be-done-d-057)) |
| `GET /drafts/{id}` | One draft plus its `report` (null until cleaned; `report.language` is `en` or `zh`, D-042), `converted` (1-based chapters already in the library book with this text) and the library book's `book_voice`/`book_speed` (null before the first conversion). `start_voice`/`start_speed`: where a voice picker starts ([below](#what-can-be-done-d-057)) |
| `GET /drafts/{id}/chapters/{n}` | `{index, title, paragraphs}` of one cleaned chapter; 409 before cleaning |
| `GET /drafts/{id}/std.epub` | Download the cleaned book (for Sigil); 409 before cleaning |
| `PUT /drafts/{id}/std.epub` | Replace it with an edited `.std.epub` (multipart `file`) → `{chapters}`; 400 if unreadable |
| `POST /drafts/{id}/approve` | JSON `{voice?, speed?, chapters?}` (or no body: the voice and speed of the last approval or the upload, every chapter) → `{job_id}`. A voice that doesn't speak the book's language (`report.language`) is replaced by that language's default voice; the job and draft show the one used (D-043). `chapters` is a list of 1-based numbers, added to the book's one library entry (replacing those chapters, keeping the others; D-035); null or a list of every chapter means all, and is saved as null. 400 for an empty, repeated or out-of-range list; 409 unless the draft is in review or done |
| `POST /drafts/{id}/cancel` | Cancel the draft's queued or running conversion → its `Job`; the draft goes back to review (D-038). 409 if it isn't converting |
| `DELETE /drafts/{id}` | Discard a draft and its files; 409 while cleaning or converting |
| `GET /jobs` | All conversion jobs (`Job`: queued/running/done/error/cancelled, `done`/`total` sentences, message, `draft_id`, `book_id`, `chapters`: the 1-based numbers it converts, or null for all, `visible`, `actions: {cancel}`). Kept in memory only: none are left after a restart |
| `GET /jobs/{id}` | One job's progress |
| `POST /jobs/{id}/cancel` | Stop a conversion → the `Job`. A queued job never starts; a running one stops at the next sentence. Finished chapters and cached sentences are kept, so approving the draft again resumes. 409 if the job has already ended (D-038) |
| `GET /books` | Library summary (`BookSummary`: title, author, cover, chapters converted, `chapters_total`, duration, size, `complete` = all chapters converted, `converting` = a job for it is queued or running) |
| `GET /books/{id}` | The full `book.json` (`Book`), with the book's `language` (`en` or `zh`); every chapter has a `number`, `size_bytes` and `updated_ms`. 409 for a book in an old format, copied in while the server runs (a server doesn't start with one, D-059): `detail` has the upgrade command. Such a book isn't in `GET /books`, and `?download=1` below answers the same 409 |
| `GET /books/{id}/files/{name}` | A chapter's audio or the cover, with HTTP Range (206). To download a book, fetch each chapter's `audio` file from the manifest; an interrupted download resumes with `Range: bytes=<have>-`. Without a query the file is served inline (no `Content-Disposition`), for `<audio>` and `<img>`. With `?download=1` it is sent as an attachment named `Book Title - Ch 01 - Chapter Title.m4a` (cover: `Book Title - cover.jpg`), with RFC 5987 `filename*` so non-ASCII titles survive (D-034) |
| `GET /books/{id}/download` | The chapters converted so far and the cover in one zip, `Book Title.zip`, for the web page (D-074). The names inside are the `?download=1` names (the stored names, if a very long title makes those equal). It is made while it is sent: no `Content-Length` and no `Range`, so a client that has to resume fetches the files one by one. 409 when a chapter's audio is missing, when no chapter is converted, or for an old format |
| `DELETE /books/{id}` | Delete a book folder; 409 while a conversion of it is queued or running (D-038) |

Book and draft IDs are validated against `^[a-z0-9\-]{1,80}$` (a draft id must also be a known draft), and file
names reject `/`, `\`, and a leading `.` (path-traversal guard).

### What can be done (D-057)

The server works these out (`server/rules.py`), and its write routes check with the same functions. Clients show them
and don't work them out from the status.

| Draft `status` | `stage` | `actions` that are true |
|---|---|---|
| `cleaning` | `cleaning` | none |
| `error` | `cleaning` | `discard` |
| `review` | `ready` | `approve`, `review`, `discard`, and `convert` when `default_chapters` isn't empty |
| `queued`, `converting` | `converting` | `cancel` when there is a `job_id` |
| `done` | `converting` | `approve`, `review`, `discard`, and `listen` when there is a `book_id` |

- `convert` is the one-step Convert, which sends `default_chapters`. `approve` allows any chapters, also ones
  converted before.
- `default_chapters`: the chapters not converted yet. After an interrupted or failed run (back in `review`), only the
  ones that run was doing.
- `start_voice` (detail only): the library book's voice, or its language's default when that voice isn't offered or
  speaks another language. Null when there is no library book yet, no voice for the language, or the voice list can't
  be fetched. The client then asks `GET /voices/start` with the voices it remembers.
  `start_speed` is the library book's speed, or null.
- A job's `actions.cancel` is true while it is `queued` or `running`. `visible` is true unless it is `done` or
  `cancelled` and was queued more than 10 minutes ago, by the server's clock.

### Engine assets (D-052)

`EngineAssets.groups` is a list of `AssetGroup`. Each group is one box in the page's Settings:

- `{id, kind, title_key, about_key, status_key, status_params, confirm_delete_key, assets}`.
- `kind` is `"download"` (Download / Delete and progress per row) or `"toggle"` (a tick per row: POST ticks it,
  DELETE unticks it).
- The `*_key` fields are i18n keys in `desktop/web/i18n/*.json` (`engine.<id>.*`, `assets.*`), filled with their
  params. `confirm_delete_key` is filled with `{id}`; null means no question.

Each `AssetRow` is
`{id, language, voice, label_key, label_params, facts, size_bytes, link, link_key, installed, installing, removing,
done_bytes, total_bytes, status_key, status_params, error, installable, deletable, in_use, hearable, voices,
scan_languages}`:

- `voice` is a `voice_details` entry (named like the voice lists) or null; then `label_key` names the row.
- `facts` are `{key, params, text}`: an i18n key, or plain `text` when `key` is null.
- `language` (`en`/`zh`/null) groups rows under a heading.
- `hearable`: ▶ plays `GET /voices/{id}/sample`.
- `voices` and `scan_languages`: what the server checks against running conversions, and against scans being cleaned,
  before a DELETE.
- Since D-056: `status_key` (with `status_params`) is what the row is doing now ("Step 2 of 3: …"), shown before the
  progress. `removing` means a slow delete is running, so there is no button. `installable` false means no Download
  (it is set up outside the app). `in_use` means Delete is shown but disabled. Poll while a row is `installing` or
  `removing`.

What the engines offer today:

| Engine | Group | Kind | Assets |
|---|---|---|---|
| `kokoro` | `models` | download | `kokoro-v1.1-zh`, the optional Chinese model (~327 MB, D-044); its `voices` are its 100 voices. While it is installed, the `zh` voices in `/info` are its voices |
| `kokoro` | `voices` | toggle | Every v1.0 voice; `installed` = offered in the voice lists (D-051, saved in `settings.json`). Unticking deletes the voice's cached `.pt` (fetched again on its next use). The Chinese ones only while v1.1-zh isn't installed (then `status_key` says so) |
| `piper` | `voices` | download | The catalog (60–120 MB each), then the own voices from `models/piper/` (`voice` null, `deletable` false) (D-050). No groups without the `piper-tts` package |
| `azure` | (none) | | |
| `ocr-zh` | `ocr` | download | `paddleocr`, the Chinese OCR (D-054, D-055), with `scan_languages` `["zh"]`. Not a speech engine, so it isn't in `/settings/tts`. The group's `status_key` gives the build (GPU or CPU; before installing, the one a Download picks, and its size) or says that it is installed elsewhere |

Removed in D-052, with no client left that called them: `/models/zh` (GET, POST, DELETE),
`/models/piper[/{voice}]` (GET, POST, DELETE) and `/settings/kokoro-voices[/{voice}]` (GET, PUT).
`/engines/{engine}/assets` replaces them.

Removed in D-056, also with no other client: `/ocr/zh` (GET, POST, DELETE). `/engines/ocr-zh/assets` replaces it.
Installing the Chinese OCR when it is already installed is now 200 and does nothing, like every asset (it was 409).

## What the Android app calls

The app uses every route except `GET /qr`, `GET /jobs/{id}`, the two `std.epub` routes and the three
`/engines/{engine}/assets` routes (those are the web page's typed-address QR code, the Sigil round-trip and an
engine's models and voices, which stay on the PC's page).

Its Convert and Review screens need a draft's `actions` and `default_chapters` and a job's `actions` and `visible`.
With a PC older than D-057, or without `GET /voices/start` (D-078), they ask the user to update it (android A-028, A-037). Older apps ignore the new fields.

| Call | Used for |
|---|---|
| `GET /info` | Pairing check (`api_version`, PC name); the PC's `version` in Settings (A-033); the Language and Voice lists (`languages`, else `voices`), voice labels from `voice_details` (A-022) |
| `GET /books` | The On the PC tab |
| `GET /books/{id}` | Book screen, downloads, version check, Download all from the On the PC tab (A-027) |
| `GET /books/{id}/files/{name}` | Audio and covers: download (with `Range`) and streaming |
| `DELETE /books/{id}` | Delete from PC (A-014; 409 while converting) |
| `GET /drafts`, `GET /jobs` | The Convert tab (polled every 2 s while visible). While a conversion is followed, also by the app's background job, drafts first: every 10 s in the first 2 minutes after one is added, else about every 30 s. A job's `chapters` are what its notice downloads (an older PC doesn't send them: all chapters) (A-036) |
| `POST /drafts` (multipart: file, voice, speed, auto, ocr, ocr_lang) | Upload a book to clean (A-026: the scan language) |
| `POST /drafts/cleaned` (multipart: file, voice, speed) | Upload an already-cleaned .std.epub; converts at once |
| `GET /drafts/{id}`, `GET /drafts/{id}/chapters/{i}` | Review: report, picks, chapter text; Convert's voice dialog: the book's voice and language, mixed-voice check (A-025) |
| `POST /drafts/{id}/approve` (`{voice, speed, chapters}`, always the list of chapters) | Convert (from Review or the voice dialog) |
| `GET /settings/tts`, `PUT /settings/tts` | Settings → Speech engine on the PC: show and switch the engine (A-025; 409 while converting or when fixed at start) |
| `GET /voices/start` | The voice to show in Upload, Review and Convert's dialog, and when another language is picked (A-037) |
| `GET /voices/samples`, `DELETE /voices/samples` | Settings: the PC's saved samples and Delete samples on the PC (A-025) |
| `POST /drafts/{id}/cancel`, `POST /jobs/{id}/cancel`, `DELETE /drafts/{id}` | Cancel, discard |
| `GET /voices/{voice}/sample` | ▶ voice sample, fetched with the Bearer header and kept on the phone (A-023) |

Every request sends `Authorization: Bearer <token>`. That includes audio and covers that the player, the media
notification and Coil load themselves (android A-035).
