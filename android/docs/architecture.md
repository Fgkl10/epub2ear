# Android component: architecture

The Android app plays the books converted on the PC: it pairs with the PC server, lists the PC's library, downloads
books into app-private storage, and plays them in the background with notification and lock-screen controls (M4a).
It also manages conversions on the PC like the web page does: upload a book (or an already-cleaned .std.epub),
review the cleaning report and chapters, pick voice, speed and chapters, approve, follow progress, cancel, discard,
and delete books on the PC (M4b). Only the Sigil round trip (download/replace the std.epub) stays on the PC.

## Overview

```mermaid
flowchart LR
  subgraph Phone["Android app (app.ebookaudio)"]
    UI["ui/ + screens<br/>Compose, Navigation"]
    PAIR["pairing/<br/>PairUrl, QrScanner (CameraX+ZXing)"]
    API["api/<br/>ApiClient (OkHttp), Models"]
    SET["settings/<br/>DataStore: pairing, speed, positions"]
    LIB["library/<br/>LocalLibrary, Versions"]
    DL["download/<br/>DownloadQueue, QueueRunner (WorkManager), Downloader"]
    PL["player/<br/>PlaybackService (Media3), PlayerConnection"]
    CONV["convert/<br/>Convert, Upload, Review screens, ConvertRules"]
  end
  OTHER["Other apps<br/>(Open with / Share)"] --> UI
  PC["PC: epub2ear-server<br/>/api/v1 (desktop/server)"]
  UI --> PAIR & API & LIB & DL & PL & SET & CONV
  CONV --> API
  PAIR --> API
  PAIR --> SET
  DL --> API
  DL --> LIB
  PL --> LIB
  PL --> SET
  API -- "HTTP + Bearer token<br/>(LAN or ZeroTier)" --> PC
  PL -- "stream + Bearer token (MediaAuth)" --> PC
```

## Modules (packages of `:app`)

| Package | Files | Responsibility |
|---|---|---|
| (root) | `EbookAudioApp.kt` | `AppGraph`: one OkHttp client, `Settings`, `LocalLibrary`, `DownloadActions`, an app scope; `api()` gives an `ApiClient` for the saved pairing, the same one until the pairing changes (A-003, A-029). `mediaAuth`, and Coil's image loader, which uses it (A-035). `UniqueJob.kt`: starts the one WorkManager job that works through a saved list, for downloads and conversions (A-027, A-036) |
| `api` | `ApiClient.kt`, `MediaAuth.kt` (the token as a header for the player, the notification and Coil, only to the paired PC's API, A-035), `Models.kt`, `ConvertModels.kt`, `SettingsModels.kt`, `Statuses.kt` (the PC's statuses, stages and the error code the app checks, A-028), `ScreenApis.kt` (`ConvertApi`, `LibraryApi`: what the ViewModels call, A-029) | Every error is an `IOException`: `NotPaired`, `ServerTooOld`, `ApiError`, `BadAnswer` (a JSON answer that can't be decoded, A-034) or a network failure. Typed calls `info`, `books`, `book(id)`, drafts and jobs, and the PC's settings (`ttsSettings`, `setTts`, `voiceSamples`, `deleteVoiceSamples`, A-025); `fileUrl`, without the token, for downloads, the player and Coil. 401 → `NotPaired`; drafts or jobs without the fields the Convert tab needs → `ServerTooOld` (A-028); other errors → `ApiError` with the server's `detail` and `code` (`errorCode`). Models ignore unknown keys; a status or stage the app doesn't know reads as `UNKNOWN` |
| `pairing` | `PairUrl.kt`, `Scanner.kt`, `PairScreen.kt` | Parse `http(s)://host:port/#token=…` (D-037); scan with CameraX + ZXing (A-008) or paste; check `GET /info` (`api_version` 1) before saving |
| `settings` | `Settings.kt` | DataStore: pairing `{baseUrl, token, pcName}`, playback speed, last book, position per book (`chapter:ms`), read-along text size and text/cover choice, the remembered voice for converting (`ConvertVoice`, A-025; `VoiceMemory` for `ConvertViewModel`, A-029) |
| `library` | `LocalLibrary.kt`, `Versions.kt`, `LibraryScreen.kt` with `LibraryViewModel.kt`, `BookScreen.kt` with `BookViewModel.kt` (A-029) | Books on the phone (A-004); chapter states and merging (A-009); the On this phone / On the PC tabs; the book screen (play/continue, download all / picked / one, delete, per-chapter state); a download icon per On the PC row (A-027) |
| `download` | `DownloadQueue.kt`, `QueueRunner.kt`, `Downloader.kt`, `DownloadWorker.kt` (with `Downloads`, what the screens call, and `DownloadActions`, the same for the ViewModels), `OldDownloads.kt`, `DownloadsScreen.kt` | The saved download list, worked through one chapter at a time by one WorkManager foreground job; progress in memory (`QueueRunner.active`); deleting files while the running chapter is paused (`QueueRunner.whenIdle`); moving the chapters of jobs queued before A-027, or by a notice's Download (`Downloads.addLater`, A-036), to the list (`OldDownloads`); the Downloads screen and its icon (A-027). `Downloader`: Range-resumable, size-checked, atomic, cancellable chapter downloads (A-006) |
| `player` | `PlaybackService.kt`, `PlayerConnection.kt`, `NowPlaying.kt`, `PlayerScreen.kt`, `ReadAlong.kt`, `SentenceSync.kt`, `SleepTimer.kt` | Media3 session + ExoPlayer (A-007); playlist = chapters (file or stream); streams and the notification's cover load with the header (A-035); position saving; the sleep timer and its `app.ebookaudio.SLEEP` session command (A-016); player screen with the read-along text or cover (Chinese sentences joined with no space, A-021), sentence buttons, text size, keep-screen-on (A-015); mini player |
| `convert` | `ConvertRules.kt`, `ConvertText.kt`, `ConvertScreen.kt` and `ConvertDialog.kt` with `ConvertViewModel.kt` (A-029), `UploadScreen.kt`, `ReviewScreen.kt`, `VoicePicker.kt`, `StartVoice.kt` (A-037), `ConversionWatch.kt`, `ConversionRunner.kt`, `ConversionWorker.kt` | **Following conversions (A-036):** `ConversionWatch` has the rules (pure), `WatchStore` the saved list and the open Convert screen's latest answer (not saved), `ConversionRunner` the checking loop, which uses both. `ConversionWorker.kt` has the job, the notifications (`ConversionNotifier`), Download's receiver, and `ConversionFollower`, which the screens tell. **Converting:** the web page's conversion features (A-011, A-025; uploads also take AZW3 and MOBI, A-032): Cleaning / Ready to convert / Converting & converted / progress, polled every 2 s; Convert on a ready book opens a voice dialog (`ConvertDialog`); upload with skip review/OCR and the scan language (A-026), the voice only when it converts at once, or as a cleaned book (streamed, A-012); review with report, chapter text and chapter picks; both start on the book's voice, else the one the PC picks from the remembered ones (A-037), and ask before a voice in another language or mixed voices (`convertWarnings`, `ConvertAnyway`); voices labelled from `voice_details` (A-022); voice samples in a separate short-lived player. The lists, buttons, default chapters and a library book's start voice come from the PC (A-028). `ConvertRules` has what depends on the picks or the app's language, and returns values (`StatusLabel`, `ApproveLabel`, `MixedVoice`); `ConvertText` turns them into localized text (A-017) |
| `ui` | `MainActivity.kt`, `SettingsScreen.kt`, `PcEngineSection.kt` (the PC's speech engine and saved samples, A-025), `VersionTexts.kt` (the PC's version and the app's, A-033), `Theme.kt` (with `Format`), `Texts.kt`, `ViewModels.kt` (makes the ViewModels from `AppGraph`, A-029), `BackgroundTips.kt`, `AppLanguage.kt` | Edge-to-edge `AppCompatActivity`, the Settings language choice (A-019), navigation with the Library / Convert bottom bar, "Open with"/Share intake (A-013), taps on conversion notices (A-036), theme, settings with background-playback steps for the phone's maker (A-018). `Texts.kt`: localized durations and error text (`durationText`, `Resources.errorText`), and `UiError`, an error kept as a value in a ViewModel's state |

### Screen state (A-029)

```mermaid
flowchart LR
  subgraph Activity["Kept by the activity"]
    CVM["ConvertViewModel"]
    LVM["LibraryViewModel<br/>tab in SavedStateHandle"]
  end
  subgraph Entry["Kept by the book's navigation entry"]
    BVM["BookViewModel<br/>selection in SavedStateHandle"]
  end
  CS["ConvertScreen<br/>ConvertDialog"] -- "taps, resume()" --> CVM
  CVM -- "StateFlow" --> CS
  LS["LibraryScreen"] -- "taps, resume()" --> LVM
  LVM -- "StateFlow, messages" --> LS
  BS["BookScreen"] -- "taps, resume(), pause()" --> BVM
  BVM -- "StateFlow" --> BS
  CVM --> CA["ConvertApi"] & VM["VoiceMemory"]
  LVM --> LA["LibraryApi"] & DA["DownloadActions"] & LL["LocalLibrary"]
  BVM --> LA & DA & LL
  CA & LA --> AC["ApiClient"]
  VM --> ST["Settings"]
  DA --> DL["AppDownloads → Downloads"]
```

## Text and languages (A-017)

Every user-visible string is a resource: `res/values/strings.xml` (English, the default), `res/values-b+zh+Hans/`
(Simplified Chinese) and `res/values-b+zh+Hant/` (Traditional Chinese, Taiwan wording). Counts use `<plurals>`.
Composables read them with `stringResource` / `pluralStringResource`; code outside composition inside a screen uses
`LocalResources.current` (lint `LocalContextGetResourceValueCall`); the download worker uses its context.
Settings → Language sets the app's language with `AppCompatDelegate.setApplicationLocales` (A-019): on Android 13+
that is the system's per-app language; on 8–12 AppCompat stores it (`AppLocalesMetadataHolderService`,
`autoStoreLocales`) and applies it to the activity. `generateLocaleConfig` lists the three languages for the
system's per-app language setting on Android 13+
(`res/resources.properties`: default `en-US`). Lint's `MissingTranslation` / `ExtraTranslation` fail the build when the
files drift apart.

Not translated: text from the PC (error `detail`s, draft and job messages, cleaning-report entries, chapter titles),
OkHttp's network error messages, and the media notification (Media3's own strings, which Media3 localizes).

## Data on the phone

```
filesDir/books/<book id>/          book id: [a-z0-9-]{1,80}
  book.json                        the phone's manifest: the PC's Book JSON, only the downloaded chapters
  ch000.m4a, ch001.m4a, …          chapter audio (AAC/M4A, as on the PC)
  ch000.m4a.part                   an unfinished download (never played, resumed with Range)
  ch000.m4a.part-version           "<size_bytes>-<updated_ms>" of that part; another version is never resumed (A-027)
  cover.jpg|png                    optional
filesDir/downloads.json            the download list (A-027): a JSON array of QueueItem, in download order
filesDir/conversions.json          the conversions being followed (A-036): one WatchList
filesDir/voice-samples/<voice>.m4a voice samples played on this phone (A-023); deleted from Settings → Storage
DataStore "settings"               pairing, speed, last book, positions
```

`book.json` uses the server's format (`desktop/docs/architecture.md`, `/api/v1/books/{id}`), so the same model
decodes both. Each chapter keeps `size_bytes` and `updated_ms` from the download, which is how "update available"
is detected (D-038, A-009). Its sentences feed the read-along view (A-015); a streamed book's come from
`GET /books/{id}`.

A `QueueItem` has `id`, `bookId`, `bookTitle`, `number`, `title`, `audio`, `sizeBytes`, `updatedMs`, `attempts`, and
for a failed one `failure` (`NOT_PAIRED`, `UNREACHABLE`, `GONE`, `SERVER`, `BAD_DATA`) and an optional `detail`.
Without `failure` it is waiting or downloading. `attempts` counts the network failures in a row that downloaded
nothing more of the chapter. An unreadable `downloads.json` counts as an empty list.

A `WatchList` has `pc` (its address), `items`, `lastAnswerMs`, `notified` (the latest 50 job or draft ids with a
notice) and `nextNoticeId`. An item has `noticeId`, `file`, `jobId`, `draftId` and `misses` (checks in a row that didn't
find it). Unpairing keeps only `nextNoticeId`. An unreadable file counts as an empty list.

Notification ids: 1000 downloads, 1001 playback (Media3's default), 1002 conversion progress, 10000 and up one per
ended conversion (A-036). Channels: `downloads`, `conversions` (silent), `conversions-ended`, and Media3's own.

DataStore also keeps the read-along text size (`text_size`, sp) and the text/cover choice (`show_text`), and the
voice for converting (A-025): `convert_voice:<lang>` (the last voice picked per language), `convert_lang` and
`convert_speed`.

Sleep timer session interface (A-016): command `app.ebookaudio.SLEEP` with `sleep_mode` = `off` | `minutes` |
`chapter` and `sleep_minutes` (1–1440); session extras `sleep_mode` and `sleep_left_ms` (real time left, whole
seconds; absent when off). Only the app's own controller is offered the command.

## API used (`/api/v1`)

The routes and the calls this app makes (with what each is used for) are in
[`desktop/docs/api.md`](../../desktop/docs/api.md#what-the-android-app-calls). The app's models mirror it, checked by
AND-01 / AND-03 (A-010).

## Build

| Item | Value |
|---|---|
| Versions | `android/gradle/libs.versions.toml` (A-002) |
| SDK | compileSdk 37.2, targetSdk 37, minSdk 26 (Android 8.0, any vendor) |
| Languages | English (default), `b+zh+Hans`, `b+zh+Hant`; `generateLocaleConfig` (A-017) |
| JDK | 21 (Android Studio's `jbr` locally; Temurin 21 in CI); Java 17 bytecode |
| Commands | `cd android; .\gradlew :app:testDebugUnitTest :app:lintDebug :app:assembleDebug` |
| Output | `android/app/build/outputs/apk/debug/app-debug.apk` (`assembleRelease` → `…/release/app-release.apk`) |
| Version | `versionCode` = `git rev-list --count HEAD` (1 outside git); `versionName` = env `VERSION_NAME` (from the tag on GitHub) else `git describe`, such as `0.8.0-3-gabc1234` (`dev` outside git) (A-020, A-031) |
| Signing | One release key (A-020), for both debug and release builds when present: env `ANDROID_KEYSTORE_PATH` / `ANDROID_KEYSTORE_PASSWORD` / `ANDROID_KEY_ALIAS` / `ANDROID_KEY_PASSWORD` (GitHub Actions, from the secrets of the same names, the keystore as `ANDROID_KEYSTORE_BASE64`), else the git-ignored `android/keystore/release.properties` + `release.jks`. Without either: the standard debug key |
| CI | the `android` job in `.github/workflows/ci.yml` (every PR and push: tests, lint, a debug APK with the runner's own debug key, not kept) |
| Updates | `.github/dependabot.yml`: weekly PRs for the version catalog and the Gradle wrapper (desktop D-068) |
| Published APK | `.github/workflows/apk.yml`: a push to `master` touching `android/**` → signed release APK `epub2ear-<count>-<sha>.apk` as the run's artifact (90 days); a `v*` tag (`create` event) → `epub2ear-<version>.apk` artifact + GitHub Release. Fails if the key secret is missing; checks the certificate (`CN=Ebook Audio`) with `apksigner` |
