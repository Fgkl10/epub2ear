# Android component: workflows

## Start and pairing

```mermaid
flowchart TD
  A[App starts] --> B{Paired, or books on the phone?}
  B -- no --> P[Pair screen]
  B -- yes --> L[Library]
  P --> S[Scan the QR code on the PC's page<br/>or paste the link]
  S --> Q{"PairUrl.parse:<br/>http(s)://host:port/#token=…"}
  Q -- invalid --> P
  Q -- valid --> I[GET /api/v1/info with the token]
  I -- 401 --> E1[Error: token not accepted, scan again] --> P
  I -- "unreachable, or not the PC's answer (A-034)" --> E2[Error: server running? ZeroTier on?<br/>pick another address on the PC] --> P
  I -- api_version 1 --> V[Save baseUrl, token, PC name] --> L
```

## A screen's state when it is hidden or recreated (A-029)

Convert, Library and Book. Turning the phone or changing the language recreates the activity.

```mermaid
sequenceDiagram
  participant S as Screen
  participant VM as ViewModel
  participant PC as PC server
  S->>VM: resume() → the coroutine it starts
  VM->>VM: read the pairing (another PC: drop the old one's data)
  VM->>PC: Convert: GET /jobs, /drafts every 2 s<br/>Library: GET /books once<br/>Book: GET /books/{id} on opening or coming back
  PC-->>VM: answer (dropped if late, or from the PC paired before)
  VM-->>S: StateFlow: lists, dialogs, errors as values
  S->>VM: a tap, such as Convert
  VM->>PC: the request runs in viewModelScope
  Note over S: the phone is turned
  S->>VM: the old screen cancels its coroutine<br/>Book: pause(recreating = true)
  Note over VM: the state stays and the request finishes
  S->>VM: the new screen calls resume()<br/>Book: asks the PC again only after an error
  VM-->>S: the same state, with an open dialog still open
```

## Library and download

```mermaid
sequenceDiagram
  participant U as User
  participant B as BookScreen / LibraryScreen
  participant Q as DownloadQueue (downloads.json)
  participant W as DownloadWorker + QueueRunner
  participant D as Downloader
  participant PC as PC server
  U->>B: open a book, or tap ↓ on an On the PC row
  B->>PC: GET /books/{id}
  B->>B: Versions: ✓ / ↓ / update per chapter
  U->>B: download all converted, the picked chapters, or one
  B->>Q: add (each chapter once), saved
  B->>W: schedule the unique job "downloads"
  loop until nothing is waiting, one chapter at a time
    W->>Q: next waiting chapter
    W->>D: GET /books/{id} (reused for the same book, unless the version differs)
    D->>D: drop a .part of another version, note this one
    D->>PC: GET files/chNNN.m4a (Range: bytes=n- if a .part is left)
    D->>D: append to .part, check size, move into place, write book.json (atomic)
    D-->>W: progress (notification, Downloads and book screens)
    W->>Q: done: the chapter leaves the list
  end
```

### A chapter that doesn't finish (A-027)

```mermaid
flowchart TD
  A[Downloading a chapter] --> B{What happened?}
  B -- "gone from the PC, server error, bad data" --> F1[This chapter fails] --> N[Next waiting chapter]
  B -- "not paired (401)" --> F2[Everything waiting fails]
  B -- "network failure" --> G{Downloaded more<br/>in this try?}
  G -- "yes: count = 0" --> R[Keep the .part, the job retries: 10 s, 20 s, …] --> A
  G -- "no: count + 1" --> C{5 in a row?}
  C -- no --> R
  C -- yes --> F3[Everything waiting fails]
  B -- "removed, Stop download or Cancel all" --> X[Cancel the request] --> Y[Delete the .part unless queued again] --> N
  B -- "any book deleted from the phone" --> Z[Pause: cancel the request, wait for it to stop] --> V[Delete that book's files] --> W{Is this chapter<br/>still listed?}
  W -- "yes: continue from its .part" --> A
  W -- no --> N
  B -- "Android stops the job" --> K[Keep the item and the .part] --> M[The job runs again, or the app is opened] --> A
  F1 & F2 & F3 --> T[Retry on the Downloads or book screen,<br/>or queue it again] --> S[Waiting again, the job is scheduled] --> A
```

### A download queued before A-027

```mermaid
flowchart TD
  J["Old job download-{id} runs after the update"] --> O["OldDownloads.move: GET /books/{id}"]
  O -- "answered" --> Q[Queue its chapters, schedule the new job]
  O -- "network failure, or a server error other than 404" --> R[Retry, however often it was tried before] --> O
  O -- "404, not paired, bad data" --> X[Give up, with no message]
```

## Playback and resume

```mermaid
flowchart TD
  A[Play / Continue on the book screen] --> B[Playlist.items: per chapter,<br/>local file if downloaded, else the PC's URL, without the token]
  B --> C[MediaController → PlaybackService<br/>setMediaItems at saved chapter + ms, speed]
  C --> H2["Each request for a chapter or the cover: MediaAuth reads the pairing<br/>and adds the header if it goes to the paired PC's API (A-035)"]
  H2 --> D["ExoPlayer plays, notification + lock screen controls"]
  D --> E{Event}
  E -- play/pause, chapter change, every 5 s --> F[Save position chapter:ms in DataStore]
  E -- headphones unplugged --> G[Pause]
  E -- app swiped away, not playing --> H[Service stops]
  F --> D
  I[App reopened] --> J[Book screen shows Continue · ch N, m:ss] --> A
```

## Read along (M5)

```mermaid
flowchart TD
  A[Player screen opens] --> B{Text or cover? DataStore}
  B -- cover --> C[Cover]
  B -- text --> D{Sentences of the playing chapter}
  D -- "in the phone's book.json" --> F
  D -- "else GET /books/{id}" --> F[ReadAlong: paragraphs by p]
  D -- "neither (offline, not paired)" --> C
  F --> G["Every 100 ms: position → SentenceSync.at (binary search over start_ms)"]
  G --> H[Highlight, scroll it a third of the way down<br/>unless scrolled by hand in the last 4 s]
  H --> G
  F -- tap a sentence --> I[seekTo start_ms, play]
  J["‹ Sentence / Sentence ›"] --> K["SentenceSync.previousStart / nextStart → seekTo, play"]
  F -- "text shown and playing" --> L[Window FLAG_KEEP_SCREEN_ON]
```

## Sleep timer (M5)

```mermaid
sequenceDiagram
  participant UI as Player screen
  participant S as PlaybackService
  participant P as ExoPlayer
  UI->>S: custom command SLEEP (minutes N / chapter / off)
  alt minutes
    loop every 250 ms
      S->>S: count down by real time spent playing
      S->>P: volume fades over the last 10 s
      S-->>UI: session extras (mode, time left in whole seconds)
    end
    S->>P: pause at 0, volume 1, timer off
  else end of chapter
    S->>P: pauseAtEndOfMediaItems = true
    P-->>S: paused at the end of the item, or the book ended
    S->>P: pauseAtEndOfMediaItems = false, timer off
  end
```

## Convert on the PC from the phone (M4b, M12)

The Convert screen lists, top to bottom: Cleaning, Ready to convert (n), Converting & converted, Conversion progress
(A-025, like the web page's D-049). The PC says which list each draft is in, its buttons and its default chapters. If
its answer lacks them, Convert and Review ask to update epub2ear on the PC (A-028).

```mermaid
flowchart TD
  A["Convert tab: Add a book"] --> B["Upload screen"]
  O["Open with / Share from another app<br/>(EPUB, AZW3, MOBI, PDF, TXT)"] --> P{Paired?}
  P -- no --> PR[Pair screen] --> B
  P -- yes --> B
  B --> C{Already cleaned?}
  C -- "yes (.std.epub): voice shown" --> D["POST /drafts/cleaned"]
  D -- "400, code not_cleaned" --> E["Clean it now?"] --> F
  D -- ok --> J
  C -- no --> F["POST /drafts (voice, speed, auto, ocr, ocr_lang)<br/>scan language: PDF only, starts on the app's language (A-026)<br/>voice shown only with 'Convert right after cleaning',<br/>else the remembered voice is sent"]
  F --> G["PC cleans it: under Cleaning"]
  G -- "auto" --> J
  G --> R["Ready to convert (n): status 'cleaned'"]
  R -- Convert --> Q["Voice dialog: Language ▸ Voice ▸ ▶ ▸ Speed<br/>starts on the book's voice, else the last one for its language"]
  R -- Review --> H["Review: report, chapter text, picks, Language ▸ Voice + sample, speed<br/>(same start voice)"]
  R -- Discard --> X[Draft deleted]
  Q --> W{"Voice in another language,<br/>or would mix voices?"}
  H --> W
  W -- "yes: Convert anyway?" --> Y{Answer}
  Y -- Back --> Q
  W -- no --> J["POST /drafts/{id}/approve (the list of chapters)<br/>Job runs: progress polled every 2 s"]
  Y -- Convert --> J
  J -- Cancel --> K["Job cancelled, finished chapters kept"]
  J -- done --> L["Converting & converted: Listen (book screen), Review again"]
```

### When a conversion ends (A-036)

```mermaid
flowchart TD
  A["Convert, Review, or an upload that converts at once"] --> S
  B["The open Convert screen sees one queued, running,<br/>or being cleaned to convert"] --> S["Save it in conversions.json (each once),<br/>then start the job 'conversions'"]
  O["The app is opened"] --> L
  S --> L{Anything watched?}
  L -- no --> Z[The job ends]
  L -- yes --> P{"Still paired with that PC?"}
  P -- no --> C[Drop the list] --> Z
  P -- yes --> G["GET /drafts, then GET /jobs"]
  G -- "not paired (401), PC too old" --> C
  G -- "no usable answer" --> F{"None for 24 hours?"}
  F -- yes --> C
  F -- no --> F5{"5th failure in a row, not counting<br/>those in the first 2 minutes?"}
  F5 -- no --> W
  F5 -- "yes: end, and try again later" --> L
  G -- ok --> E{Each watched one}
  E -- "cleaning, queued, running" --> R[Silent progress] --> W["Wait 10 s (an item under 2 minutes old) or 30 s"] --> L
  W -- "the open Convert screen's answer<br/>(misses aren't counted)" --> E
  E -- "cancelled, or missing twice in a row" --> X[Leaves the list] --> L
  E -- "done or failed" --> N["Post its notice,<br/>then take it off the list"] --> L
  N -. "tap" .-> T["Done: the book. Failed: Convert"]
  N -. "Download (done only)" .-> D["Save a job with the book and its chapters,<br/>remove the notice"]
  D --> Q["When the PC answers: missing and changed ones<br/>join the download list"]
```

### Settings for the PC

Settings → **PC** (A-033): when Settings opens and the phone is paired, `GET /info` gives the PC's version. The line says
"checking…", then the version, "unknown" (an older PC, or one that doesn't know) or "couldn't check". Pairing with
another PC cancels the request and starts a new one. The app's own version always shows.

Settings → **Speech engine on the PC** (A-025): `GET /settings/tts` and `GET /voices/samples` when Settings opens
(paired only). Picking an engine sends `PUT /settings/tts`; an engine that isn't set up shows its reason instead, and
a 409 (a conversion runs, or the PC's start fixed the engine) shows the PC's message. The Convert screen reads `/info`
again on its next visit, so the voice lists follow the new engine. **Delete samples on the PC** sends
`DELETE /voices/samples`.

## Building and publishing the APK (A-020)

```mermaid
flowchart TD
  PR["Pull request"] --> CI["ci.yml: unit tests, lint, debug APK (not kept)"]
  CI -- merged --> M["Push to master"]
  M -- "changes android/** or apk.yml" --> A["apk.yml"]
  T["Push tag vX.Y.Z"] -- "create event" --> A
  A --> K{"ANDROID_KEYSTORE_BASE64 secret set?"}
  K -- no --> F["Fail: nothing published"]
  K -- yes --> B["assembleRelease, signed with the release key,<br/>versionCode = commit count, versionName = tag or git describe"]
  B --> V["apksigner: certificate is CN=Ebook Audio"]
  V --> AR["Artifact epub2ear-….apk (90 days)"]
  V -- "tag only" --> R["GitHub Release with epub2ear-X.Y.Z.apk"]
  R --> P["Phone: download, install over the older version (same key, higher versionCode)"]
```
