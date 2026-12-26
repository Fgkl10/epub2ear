# Android component: decision log

Each entry records why a design choice was made in `android/`. Add new entries at the bottom and never renumber old
ones. If a decision is reversed, add a new entry that supersedes the old one and mark the old one
`Superseded by A-xxx`. Server-side decisions live in `desktop/docs/decisions.md` (D-xxx).

Template:

```
## A-NNN Title
Status: Accepted | Superseded by A-xxx · Milestone: Mx
Context: what problem or constraint forced a choice
Decision: what we chose
Why: reasons, alternatives rejected
Consequences: trade-offs we accept
```

## Index

Every entry, in both files. "Here" entries are below; settled entries that are unlikely to change are in
[`decisions-archive.md`](decisions-archive.md) and still in force. New entries go here. Search this table for a
keyword, then read only that entry.

| ID | Title | Parts | Relation | File |
|---|---|---|---|---|
| A-001 | Kotlin + Jetpack Compose, one `:app` module | all | | [archive](decisions-archive.md) |
| A-002 | Latest stable versions; compileSdk 37.2, JDK 21 | build | Update PRs from Dependabot: desktop D-068 | here |
| A-003 | No DI framework, no Retrofit | api, app | | [archive](decisions-archive.md) |
| A-004 | Books in app-private storage; no backups | library | | [archive](decisions-archive.md) |
| A-005 | Cleartext HTTP to the PC | api | relies on D-037 | [archive](decisions-archive.md) |
| A-006 | Downloads in WorkManager with Range resume | download | uses D-038; amended by A-027 | [archive](decisions-archive.md) |
| A-007 | Playback in a Media3 MediaSessionService | player | Amended by A-035 (the stream's URL has no token) | [archive](decisions-archive.md) |
| A-008 | No Google services: QR codes with CameraX + ZXing | pairing | | here |
| A-009 | Chapter versions on the phone: keep what the PC dropped | library | uses D-038 | [archive](decisions-archive.md) |
| A-010 | API fixtures made from the real server | tests | | [archive](decisions-archive.md) |
| A-011 | Convert tab: the web page's rules as tested pure functions | convert | amended by A-028: most rules come from the PC | [archive](decisions-archive.md) |
| A-012 | Uploads streamed from the ContentResolver, resendable | api | | [archive](decisions-archive.md) |
| A-013 | "Open with" / Share for book files | ui | File types amended by A-032 | [archive](decisions-archive.md) |
| A-014 | Delete from PC on the phone | library | uses `DELETE /books/{id}` | [archive](decisions-archive.md) |
| A-015 | Read-along in the player screen | player | same rules as desktop D-039 | here |
| A-016 | Sleep timer in the playback service | player | | here |
| A-017 | English, Simplified and Traditional Chinese | all screens | desktop D-040 | here |
| A-018 | Background-playback steps per phone maker | ui | generalizes A-007's HyperOS note | here |
| A-019 | Language choice in Settings, through AppCompat | ui | amends A-017 | here |
| A-020 | APK built and signed by GitHub Actions | build, CI | Version name amended by A-031 | here |
| A-021 | Chinese voices: Language and Voice pickers, Chinese read-along | convert, player | desktop D-042, D-043; amended by A-037 (a language switch) | here |
| A-022 | Voice names in the Voice dropdown | convert | desktop D-046 | here |
| A-023 | Voice samples: "Preparing sample…", kept on the phone, deletable | convert, settings | desktop D-047 | here |
| A-024 | Renamed to epub2ear; the app's identity stays | build, CI | desktop D-053 | here |
| A-025 | Convert screen follows the web flow; voice picked on Convert; PC speech engine in Settings | convert, settings, api | desktop D-049; amends A-011, A-021; amended by A-037 (who picks the voice) | here |
| A-026 | Scan language on upload | convert, api | desktop D-054 | here |
| A-027 | One saved download list, worked through by one job | download, library, settings | amends A-006 | here |
| A-028 | The PC's convert rules; an older PC must be updated to convert | convert, api | desktop D-057; amends A-011, A-025; amended by A-037 (start voice) | here |
| A-029 | ViewModels for the Convert, Library and Book screens | convert, library, api, download, app | uses A-003; amends A-027 (turning the phone); errors amended by A-030 | here |
| A-030 | An action's error on Convert stays until the next action | convert | amends A-029 | here |
| A-031 | Builds between releases are named by `git describe` | build, CI | amends A-020; used by A-033 | here |
| A-032 | AZW3 and MOBI can be uploaded | convert, ui | desktop D-061; amends A-013 | here |
| A-033 | Settings shows the PC's version and the app's | ui, api | desktop D-063; uses A-031; amended by A-034 | here |
| A-034 | An answer that isn't the PC's is an `IOException` | api, all screens | amends A-033 | here |
| A-035 | The token for audio and covers is a header | api, player, app | desktop D-067; amends A-007 | here |
| A-036 | A notice when a conversion ends, with a one-tap download | convert, download, ui | desktop D-070; uses A-027, A-029 | here |
| A-037 | The PC picks the voice for a language | convert, api | desktop D-078; amends A-021, A-025, A-028 | here |

## A-002 Latest stable versions; compileSdk 37.2, JDK 21
Status: Accepted · Milestone: M4a
Context: A new project; the versions are pinned in `android/gradle/libs.versions.toml` (AGP 9.5.3, Gradle 9.9.3,
Kotlin 2.4.21, Compose BOM 2026.11.01, Media3 1.11.1, OkHttp 5.5.1, CameraX 1.7.0, ZXing 3.5.4, …).
AGP 9 has built-in Kotlin support with an older bundled Kotlin. The newest AndroidX and OkHttp releases need
`compileSdk` 37.1 or later. Only JDK 21 (Android Studio's `jbr`) is installed.
Decision: Use the latest stable version of every library. Declare the Kotlin 2.4.21 Compose and serialization
plugins `apply false` in the root build, which raises the Kotlin version AGP uses. `compileSdk` is API 37.2
(`release(37) { minorApiLevel = 2 }`), `targetSdk` 37, `minSdk` 26. No Java toolchain is requested: the build runs
on JDK 21 and emits Java 17 bytecode. CI uses Temurin 21.
Why: A new app should start on current versions; holding back on `compileSdk` would mean holding back on AndroidX.
`compileSdk` only changes which APIs compile; `targetSdk` 37 only changes behavior on Android 16+, and the phone runs
Android 14. Requesting a JDK 17 toolchain failed, because Gradle has no download repository configured.
Consequences: AGP downloads the Android 37.2 platform on first build (CI too). Version bumps are one file.

## A-008 No Google services: QR codes with CameraX + ZXing
Status: Accepted · Milestone: M4a
Context: The phone runs the China ROM of HyperOS, without Google Play services, and the user asked to be told before
any Google service is used (an ML Kit plan was rejected).
Decision: Scan QR codes with CameraX (preview + ImageAnalysis) and ZXing core (`MultiFormatReader`, QR only) on the
luminance plane. No ML Kit, Firebase, Play services or Google APIs. A paste-the-link field is the fallback.
Why: ZXing is Apache-2.0, offline and needs no Play services. AndroidX libraries are open source and contact no
Google servers; Gradle fetches them from Google's Maven repository at build time only.
Consequences: Ask the user before adding any Google service.

## A-015 Read-along in the player screen, same rules as the web reader
Status: Accepted · Milestone: M5
Context: Each chapter carries `sentences: [{i, p, text, start_ms, end_ms}]` (D-012). The user wanted the text in the
player, shown by default, with the cover one tap away, plus text size, previous/next sentence buttons and the screen
kept on while reading.
Decision:
- The player screen shows the chapter text (`ReadAlong.kt`), paragraphs grouped by `p`. The sentence being read is
  highlighted and scrolled to a third of the way down. Tapping a sentence plays from it. Scrolling by hand stops the
  automatic scrolling while dragging or flinging, and for 4 s after.
- The sentences come from the phone's `book.json`, else `GET /books/{id}`. If neither works (offline and not
  downloaded, not paired) the cover shows; playback never depends on the text.
- The lookup is `SentenceSync`: a binary search over `start_ms`, the same rule as `desktop/web/app.js`. "‹ Sentence"
  restarts the current sentence when more than 1.5 s into it, else goes to the one before. "Sentence ›" does nothing
  on the last sentence. Both start playback. The web reader has the same buttons with the same rule.
- Text size 12–32 sp in steps of 2 (default 18) and the text/cover choice are kept in DataStore. The web reader uses
  the same range in px, kept in `localStorage`.
- The screen stays on (`FLAG_KEEP_SCREEN_ON` on the activity's window) only while the text is shown and playing.
  Setting `View.keepScreenOn` from Compose didn't keep the screen on during the phone test (HyperOS).
- The highlight follows a 100 ms poll of the controller on the player screen (250 ms elsewhere).
Why: One set of rules for both readers, checked by AND-11, so the phone and the PC feel the same. Times are positions in
the audio, so speed changes need no handling.
Consequences: Streaming a book fetches its JSON once per chapter shown. Long chapters are one `LazyColumn` item per
paragraph, so only the visible paragraphs are laid out.

## A-016 Sleep timer in the playback service
Status: Accepted · Milestone: M5
Context: The user wanted to stop after a set time (presets, custom minutes) or at the end of the chapter, with the
screen off.
Decision:
- The timer lives in `PlaybackService`, so it keeps running with the screen off and the app in the background. The UI
  sets it with a custom session command (`app.ebookaudio.SLEEP`: mode off / minutes / chapter); the service publishes
  the mode and the time left as session extras, which `NowPlaying` reads.
- Minutes count real time spent playing (a pause, e.g. a call, doesn't use it up). The volume fades out over the last
  10 s, then the player pauses, the volume goes back to 1 and the timer turns off.
- "End of this chapter" uses ExoPlayer's `pauseAtEndOfMediaItems`. The timer clears when the player pauses at the end
  of the item, or when the book ends on its last chapter. Its time left is the chapter's remaining audio at the
  current speed.
- Presets 15/30/45/60 minutes, "Other…" for 1–1440 minutes, "Turn off". The button is in the player's bottom row,
  next to Speed (the user's choice), and shows the time left. The mini player shows it too.
- The timer state is in memory only: it doesn't survive the service being stopped.
- The countdown and fade are the pure `SleepTimer` class, unit-tested. The service glue is tested by hand.
Why: A timer in the UI would stop when the screen is off. The fade avoids an abrupt cut while falling asleep.
Consequences: `pauseAtEndOfMediaItems`, `DEFAULT_SESSION_COMMANDS` and `DEFAULT_PLAYER_COMMANDS` are Media3
`@UnstableApi`, opted into in the service. No sleep timer on the web page (not asked for).

## A-017 English, Simplified and Traditional Chinese
Status: Accepted · Milestone: M6a
Context: The user asked for Simplified and Traditional Chinese support. For now that means the interface; Chinese
voices are a later milestone. The app's text was hard-coded English in Compose.
Decision:
- Every user-visible string moved to `res/values/strings.xml`, with translations in `values-b+zh+Hans` and
  `values-b+zh+Hant`. Script qualifiers, not region ones (`zh-rCN`, `zh-rTW`): Android 7+ resolves zh-CN/SG to Hans
  and zh-TW/HK/MO to Hant, so one folder covers each script. Traditional uses Taiwan wording.
- The app follows the phone's language. On Android 13+ the system's per-app language setting lists the three
  languages, from `generateLocaleConfig`. (At first there was no in-app picker; A-019 added one.)
- `ConvertRules` returns values instead of English text (`StatusLabel`, `ApproveLabel`, `MixedVoice`), so it stays a
  pure, tested function; `ConvertText.kt` maps them to resources. `Format.duration` became the composable
  `durationText`.
- Screens read strings in callbacks through `LocalResources.current` (lint flags `LocalContext.getString` as not
  configuration-aware). `Resources.errorText` shows "not paired" in the app's language and otherwise the message
  from the PC or the network.
- Shared labels use the same words as the web page (D-040), e.g. "Other addresses" → 其他地址 / 其他位址, which the
  pairing messages point to.
Why: Android resources are the standard way: the system picks the language, lint checks completeness, and
`pluralStringResource` handles English plurals (Chinese has one form).
Consequences: Messages from the PC (errors, draft/job messages, cleaning reports) and OkHttp's network errors stay
English. Adding a string means adding it to all three files, or lint fails the build.

## A-018 Background-playback steps per phone maker
Status: Accepted · Milestone: M6a
Context: The Settings screen explained only HyperOS's battery settings (the test phone). The user wants the project
to work on any Android phone. Each maker hides "let this app run in the background" somewhere else.
Decision: `BackgroundTips.vendorOf(Build.MANUFACTURER, Build.BRAND)` picks one of Xiaomi (also Redmi, POCO),
Huawei/Honor, Samsung, OPPO (also OnePlus, realme), vivo (also iQOO) or Other. The section "Playing with the screen
off" shows a general line plus that maker's steps (a string per vendor) and keeps the **Open app info** button. The
user guide (`docs/guide.md`, desktop D-069) has the same table and links dontkillmyapp.com.
Why: Showing only the relevant steps is shorter than a list for every maker; the brand fallback catches phones whose
manufacturer field is unusual. A pure function is unit-tested (`BackgroundTipsTest`).
Consequences: The steps follow each vendor's documented settings and change between OS versions; only the Xiaomi
steps were tried on a real phone. Unknown makers get the stock-Android steps.

## A-019 Language choice in Settings, through AppCompat
Status: Accepted · Milestone: M6a · Amends A-017
Context: A-017 left the language to the system. On the test phone (HyperOS 2, Android 14) the user could not find
the system's per-app language screen, and asked for a choice inside the app.
Decision: Settings has a **Language** section with one dropdown (amended after M7 at the user's request, formerly a
radio list; the same `ui/DropdownField` as the voice pickers): Phone's language / English / 简体中文 / 繁體中文. The language names are
written in their own script and not translated, so each can be found whatever the current language. A pick calls
`AppCompatDelegate.setApplicationLocales` (empty list = the phone's language), which recreates the activity in the
new language. `AppLanguage.fromTags` maps the current locale list back to a choice, and treats zh-TW/HK/MO as
Traditional because the system setting may store a region. To make this work on Android 8–12, `MainActivity`
became an `AppCompatActivity` (theme parent `Theme.AppCompat.DayNight.NoActionBar`; Compose still draws
everything), and the manifest enables AppCompat's `AppLocalesMetadataHolderService` with `autoStoreLocales`.
Why: AndroidX AppCompat (open source, not a Google service) is the standard way to get one API for every Android
version. On 13+ it writes through to the system's own setting, so the two never disagree. A hand-made
`attachBaseContext` wrapper would need its own storage and would not update the system setting.
Consequences: A new dependency, `androidx.appcompat:appcompat` 1.8.0. On Android 8–12 the choice reaches the
activity only. The download notification there (built from the application context) and Media3's notification
stay in the phone's language.

## A-020 APK built and signed by GitHub Actions
Status: Accepted · Milestone: after M6a
Context: The APK was built on the PC only. The user wants to download it from GitHub. CI already built a debug
APK, but each runner signs with a new random debug key, and Android installs an update only when the signing key
matches. That APK could never update an installed app.
Decision:
- One release key (RSA 4096, alias `ebook-audio`, `CN=Ebook Audio`, PKCS12). It lives in GitHub Secrets
  (`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`), with a
  local copy in the git-ignored `android/keystore/` that the user also backs up outside the project.
- `build.gradle.kts` takes the key from environment variables (CI) or `android/keystore/release.properties` (PC).
  Both debug and release builds use it when present, so a PC build and a downloaded APK install over each other.
  Without the key (other clones, PRs), builds fall back to the standard debug key.
- `versionCode` is the commit count (`git rev-list --count HEAD`), the same number on the PC and on GitHub, so the
  newer commit always wins. A run number would differ from the PC's and block installs as a downgrade.
  `versionName` comes from the tag (`v0.5.0` → `0.5.0`), else the file's value (since A-031, from `git describe`).
- `.github/workflows/apk.yml` (separate from `ci.yml`):
  - a push to `master` that touches `android/**` gives a signed release APK as the run's artifact (90 days);
  - a `v*` tag also gives a GitHub Release with `ebook-audio-<version>.apk`. Tags come through the `create`
    event, because a `paths` filter would also apply to a tag push.
  - The job fails if the key secret is missing and checks the certificate with `apksigner`.
Why: Releases give a permanent public download link without a PC build. Artifacts give every master change without
tagging. Secrets keep the key out of the repository, which is public.
Consequences:
- Losing the key means later APKs can't update the installed app; the user then has to uninstall, which deletes
  the phone's downloads and settings.
- Pull requests from forks get no signed APK (no secrets).
- The first install with the new key needed one uninstall of the earlier build, which used the old local debug
  key.
- Release builds are not minified (`isMinifyEnabled = false`), as before.

## A-021 Chinese voices: Language and Voice pickers, Chinese read-along
Status: Accepted · Milestone: M7 (Chinese voices)
Context: The PC converts Chinese books and groups its voices by language (desktop D-042, D-043). The user wanted two
dropdowns, a Language and a Voice that follows it, on the phone as on the PC's page. Chinese has no spaces between
sentences, and the read-along joined sentences with one.
Decision:
- `Info.languages` (`[{code, voices, default_voice}]`). With a PC before D-043 it is one English entry made from the
  flat `voices` list, so the app still works with an older PC.
- `VoiceAndSpeed` shows a Language dropdown (hidden when there is only one) above the Voice dropdown. Choosing a
  language picks that language's default voice. The language shown is the current voice's.
- `ConvertRules`, tested like the other rules (A-011):
  - `languageOf` and `voiceFor` (the voice when it speaks the language, else the language's default);
  - `startVoice` (Upload starts in the interface's language: Chinese for 简体 / 繁體).
  Review starts on `report.language`, keeping the book's voice when it speaks it.
- Read-along joins two sentences with nothing when either side is a Chinese character or Chinese punctuation
  (`SentenceSync.gap`), and with a space otherwise. It is judged from the text, not `book.json`'s `language`, so books
  downloaded before that field show right too.
- Installing Kokoro v1.1-zh (desktop D-044) stays on the PC's page; the phone just gets the longer Chinese list.
Why: Same behaviour as the web page, and the rules stay pure functions with unit tests.
Consequences:
- The app doesn't remember the last voice per language; a language switch starts on that language's default.
- A mixed English–Chinese paragraph joins an English sentence after a Chinese one without a space.

## A-022 Voice names in the Voice dropdown
Status: Accepted · Milestone: M8 (TTS backends, voice names)
Context: The PC now describes each voice (desktop D-046): `/info`'s `languages[].voice_details` gives gender, accent,
name or number, and measured traits. The user wanted the same "name + id" labels on the phone as on the page, in the
app's language.
Decision:
- `VoiceLanguage.details` (`List<VoiceDetail>`, empty from an older PC, which then shows the ids as before).
- `ConvertRules.voiceLabel(detail, word)` builds "Nicole · American woman, deep, calm (af_nicole)" from localized
  words (`voice_*`, `trait_*` strings in the three locales) passed in by key, so it stays a pure, tested function. A
  numbered voice's name ("Man 025") already says the gender. `VoiceAndSpeed` shows the label; the value is still the id.
Why: Same labels as the web page, and the wording lives in string resources.
Consequences: The labels are long; the dropdown field shows the whole label, and narrow phones wrap it.

## A-023 Voice samples: "Preparing sample…", kept on the phone, deletable
Status: Accepted · Milestone: M8 (TTS backends, voice names)
Context: The first ▶ of a session waited silently while the PC loaded its speech model (23–60 s measured), and every
voice's first sample waits for the PC to make it. The user asked for the wait to be shown, for played samples to be
kept, and for the user to be able to delete them and to cancel a wait. Making every sample ahead of time was
offered and turned down.
Decision:
- `SamplePlayer` fetches the sample with `ApiClient.voiceSampleBytes` (instead of streaming the URL into ExoPlayer),
  keeps it in `SampleStore` (`filesDir/voice-samples/<voice>.m4a`, written to a temp file and renamed), then plays the
  file. A kept sample plays at once, also without the PC.
- While fetching, ▶ becomes a spinner and a line says "Preparing sample… the first one also starts the voice engine
  on the PC, which can take up to a minute". Tapping the spinner cancels the wait; the fetch still finishes and is
  kept. A ticket counter drops a fetch's result after a cancel, another ▶, or leaving the screen.
- Settings → Storage shows "Voice samples you played: 0.0 KB" (one decimal, `Format.smallSize`) and **Delete voice
  samples**.
Why: The wait is explained, and a voice heard once never waits again.
Consequences:
- A sample is kept by voice id only: if the PC changes its sample sentence, the phone keeps the old one until deleted.
- A failed fetch shows a toast ("Could not play the voice sample").

## A-024 Renamed to epub2ear; the app's identity stays
Status: Accepted · Milestone: M8 (rename)
Context: The project was renamed from "Ebook Audio" to epub2ear (desktop D-053). An Android app is identified by its
applicationId and its signing certificate: changing either makes it a different app that cannot update the one on
the phone, so the user would lose the pairing, the downloaded books and the listening positions.
Decision:
- What the user sees changes: the launcher name is "epub2ear" in every language (the Chinese long form
  "epub2ear（电子书听书）" is too wide for a launcher label and would be cut), the pairing hint names
  `epub2ear-server`, the APK files are `epub2ear-<version>.apk` and the Gradle project is `epub2ear`.
- What identifies the app stays: `applicationId` and `namespace` `app.ebookaudio` (so the Kotlin packages stay
  `app.ebookaudio.*`), the session command `app.ebookaudio.SLEEP`, and the release key (alias `ebook-audio`,
  `CN=Ebook Audio`, A-020), which `apk.yml` still checks.
Why: Installs over the current app; the old names are only seen by developers.
Consequences: The code and certificate keep the old name. Test AND-M42 checks the update on a phone.

## A-025 Convert screen follows the web flow; voice picked on Convert; PC speech engine in Settings
Status: Accepted · Milestone: M12 (Android follows the web flow) · Amends A-011 (Convert lists), A-021 (start voice)
· A-028 replaced `isCleaning` / `isReady` / `isConverting`, `defaultChapters` and `quickChapters` with the PC's fields,
and `startVoiceFor` now takes the library book's voice from the PC
Context: The web page changed in M10 (desktop D-049): a cleaned book waits under "Ready to convert" with a one-click
Convert, Review is optional, and the speech engine sits in a Settings pop-up. The phone still listed cleaned books
under "Cleaned, to review", converted only through Review, always asked for a voice on Upload, and could not see the
PC's engine.
Decision:
- **Convert screen**, in the web page's order: **Cleaning** (`cleaning`, `error`), **Ready to convert (n)**
  (`review`, with the count in the title; no bottom-bar badge, which would need polling outside the screen),
  **Converting & converted** (`queued`, `converting`, `done`, with the voice), **Conversion progress** (jobs).
  `ConvertRules.isCleaning` / `isReady` / `isConverting` mirror `app.js renderDrafts`. The `review` status reads
  "cleaned".
- **Convert** on a ready book opens a **voice dialog** for that book (Language ▸ Voice ▸ ▶ ▸ Speed) and then approves
  `ConvertRules.quickChapters` (`defaultChapters`, the same picks Review starts with; `null` when all). When every
  chapter is already in the library the button is disabled with a hint to use Review.
  - This differs from the web page, which has one shared voice picker on its Convert tab. A shared card was tried
    first; the user found it useless because they pick the voice per book, so it was replaced by the dialog
    (2026-11-30).
- **Start voice**, in the dialog and Review (`ConvertRules.startVoiceFor`): the library book's voice when chapters are
  added to it (D-035), else the voice last picked for the book's language; no longer the voice sent at upload.
- **Remembered voice** (like the web page's localStorage, desktop D-043): DataStore keeps the last voice per language
  (`convert_voice:<lang>`), the last language picked and the last speed (`Settings.convertVoice`). Every picker
  (Upload, Review, the dialog) writes it.
- **Questions before converting**, in the dialog and Review (`convertWarnings` + `ConvertAnyway`): a voice in another
  language than the book's (`ConvertRules.otherLanguage`, e.g. a Chinese voice for an English book) and a voice or
  speed that would mix voices with chapters already in the library (`mixedVoiceWarning`). Each shows as a line while
  picking and asks "Convert anyway?" on the button. The user asked for both (2026-11-30); Review's mixed-voice line
  used to be text only.
- **Upload**: Language / Voice / Speed show only with "Convert right after cleaning" or "Already cleaned". Hidden,
  the remembered voice is still sent, because the PC checks it.
- **Settings → Speech engine on the PC**: the engine (`GET`/`PUT /settings/tts`; an engine that isn't set up is
  listed "(not set up)" and picking it shows the PC's reason; fixed at the PC's start → read-only with a note; a 409
  while converting shows the PC's message), Azure's privacy and cost note (the app's own text for `note_key`), and
  the PC's saved samples with **Delete samples on the PC** (`/voices/samples`). Voice downloads per engine (desktop
  D-050–D-052) stay on the PC's page; the section says so.
Why: The same steps as the web page, with the voice chosen where the user actually decides it on a phone. The engine
is a PC setting, so it sits in Settings, apart from the convert steps (the user's choice).
Consequences:
- A one-tap Convert fetches `/info` (once per visit) and `/drafts/{id}` before the dialog opens.
- After a conversion the book is `done` and leaves Ready to convert; converting more chapters goes through Review
  again, as on the web page.
- The PC's draft message ("Ready for review", English) is not shown for ready books (desktop UI-G01).
- The A-021 consequence "the app doesn't remember the last voice per language" no longer holds.

## A-026 Scan language on upload
Status: Accepted · Milestone: M13 (Chinese scanned PDFs) · desktop D-054
Context: The PC can now read scanned Chinese PDFs, but only when the upload says the scan is Chinese: the OCR engine
is picked before reading, not guessed after (desktop D-054). The web page has a "Scan language" select next to OCR.
Decision: Upload has a **Scan language** radio row (English / 中文) under the OCR modes. It starts on the app's
language, is enabled only for a PDF whose OCR mode isn't Never (like the OCR row), and is sent as the `ocr_lang`
form field (`ApiClient.upload(…, ocrLang)`). `Draft` reads `ocr_lang` (default `en`, so older PCs decode).
Why: The same choice as on the PC's page, with the same default. A PC from before M13 ignores the unknown form
field, so the app keeps working with it.
Consequences:
- The choice isn't remembered; it follows the app's language each time.
- The fixtures `info.json`, `draft.json` and `drafts.json` gained `ocr_langs` / `ocr_lang` by hand, because
  regenerating them from the server also changed unrelated local values.
- The Chinese OCR is downloaded and deleted only on the PC's page (desktop D-055), like the other downloads (A-025).
  Without it, a Chinese scan uploaded from the app fails with an error that names the PC's Settings.

## A-027 One saved download list, worked through by one job
Status: Accepted · Milestone: download list · amends A-006
Context: Chapters couldn't be picked together, queued chapters weren't shown, and nothing could be added to a book
from "Download N" while it was downloading. Each book had its own WorkManager append chain (A-006). A chain can't be
shown or edited as a list: cancelling or failing one request also cancels or fails those after it.
Decision:
- **List:** `DownloadQueue` keeps the chapters (any books, in the order added) in `filesDir/downloads.json`. Each
  chapter is in it once, waiting or failed; a downloaded one leaves it. Failures are kinds, shown in the app's
  language. Each queuing has a new id, so a removed and re-added chapter isn't taken for the old one.
- **Work:** one unique job, `downloads`, runs `QueueRunner`: one chapter at a time across all books, under a lock. A
  bad chapter (gone, server error, bad data) fails alone. A network failure retries the job (linear 10 s backoff).
  The fifth in a row that downloaded nothing more of the chapter fails everything waiting; a try that downloaded more
  sets the count back to 0. Not paired fails everything waiting. The manifest is kept as soon as it is loaded, and
  reused for chapters of the same book in a row, unless the queued version differs.
- **Scheduling:** the list is saved first, then the job is scheduled. While one runs, another is appended (unless one
  already follows); otherwise the job is replaced, so it starts now instead of after its backoff. Opening the app
  also schedules it if chapters are waiting.
- **Stopping:** removing a chapter cancels its request at once, even a stalled one. The runner deletes its partial
  file, unless it was queued again, before it starts the next chapter. Partial files of other removed chapters can
  wait for the current one. A worker stopped by Android keeps the partial file and the item.
- **Versions:** `<audio>.part-version` holds the `size_bytes` and `updated_ms` a `.part` belongs to. A part with
  another or no version is deleted, not resumed. If a newer version is queued during a download, the item stays and
  is downloaded again.
- **Deleting:** "Delete from phone" and "Delete all downloads" first take the books off the list, then pause the
  running chapter, of any book (`QueueRunner.whenIdle`), and delete the files. A chapter that is still listed then
  continues from its part.
- **Screens:** a Downloads screen (icon with a count on Library and the book screen); several chapters picked by long
  press or Select chapters; "Download all converted" on the book screen, and an icon on each On the PC row. These
  queue what is converted now; the user chose this over following a conversion. The book screen reloads the PC's
  chapters on opening, on resume and when the book's downloads end, not when one starts. Until they are loaded it
  shows how many chapters are on the phone, with no total, and that it is loading. (It showed "5 of 5" for a book
  with more chapters on the PC.) The notification shows the number left before the title, which can be cut off.
- **Update:** a job queued by an older app (`download-<id>`) moves its chapters to the list (`OldDownloads`). Until
  then they are only in that job, so it ignores the attempt count, which includes the older app's, and keeps trying
  on a network failure or a server error. It gives up only on a 404, not paired or bad data.
Why: `Downloader` reads and rewrites a book's `book.json`, so parallel downloads of one book would lose chapters; one
at a time also suits a slow VPN. `KEEP` would lose chapters added while the job is ending. Exponential backoff could
grow to hours, because one job can live through many chapters. Resuming a part after the PC converted the chapter
again would have mixed two recordings in one file that passes the size check. At first every network failure counted,
so a long chapter on an unsteady connection could fail the whole list while each try downloaded more. The phone test
showed a short network loss using up a try.
Consequences:
- WorkManager's backoff doesn't start over when the count does: each retry of one job waits about 10 s longer than
  the last. Adding a chapter or Retry during the wait starts a new job at once. With the PC off, the list took almost
  7 minutes to fail on the K60E, because that job had already retried.
- Each retry of the job loads the manifest again before any audio, and that doesn't count as downloading more. On a
  connection that always drops before it is loaded, the list still fails after 5 tries (not seen in testing).
- If moving an older app's job gives up, its chapters are lost without a message. They can be queued again. An old
  job keeps its exponential backoff, so a move can come late.
- Turning the phone loaded the PC's chapters again (2.6 MB for a 38-chapter book). Since A-029 it doesn't, except
  after an error.
- "Download all" doesn't follow a conversion in progress: tap again for newer chapters, or use Download on the notice
  when it ends (A-036).
- The On the PC icon also shows for books that are complete on the phone: the book summary doesn't say whether a
  chapter changed.
- An unfinished part from an older app starts over once.
- Android 15+ limits `dataSync` foreground time (about 6 h a day), and phone makers can stop background work. The list
  and partial files are kept and continue when the job runs again.

## A-028 The PC's convert rules; an older PC must be updated to convert
Status: Accepted · desktop D-057 · Amends A-011 and A-025
Context: `ConvertRules` was a copy of the web page's rules, and the app found "Not a cleaned book" by its English
text. The server now sends the results of the rules and an error code (desktop D-057). A PC that hasn't been updated
doesn't send them.
Decision:
- The screens use the PC's `stage`, `actions`, `default_chapters`, `visible`, `start_voice` and `start_speed`. Their
  copies in `ConvertRules` are gone. It keeps what depends on the picks on screen, the voices remembered on this phone
  or the app's language (list in desktop D-057).
- With a null `start_voice` or `start_speed`, the app uses what it remembers, as before (A-025). The user chose to
  keep remembered voices on each device (2026-12-01).
- `Statuses.kt` has the PC's statuses and stages as enums, compared with the server's by `tests/test_rules.py`. A value
  only a newer PC has reads as `UNKNOWN`: the status shows as "?", and a draft in an unknown stage isn't listed.
- `ApiError.errorCode` is the server's code (`ApiError.code` was already the HTTP status). Upload checks it for
  `not_cleaned`.
- **Older PC:** a draft's `actions` and `default_chapters`, and a job's `actions` and `visible`, are required. If one
  is missing, `ApiClient` throws `ServerTooOld`, and Convert and Review show "Update epub2ear on the PC" in the app's
  language. It is an `IOException`, so every screen already handles it. The library, downloads and playback don't
  read drafts or jobs, so they keep working. The user chose this over keeping the old rules (2026-12-01).
- The voice dialog shows and sends the same chapters, from the draft's detail. Before, the ones it sent came from the
  draft list, which could be older.
Why: One place for each rule. A copy of the old rules, only for older PCs, would be the duplicate this change removes.
Consequences:
- To convert from the phone, update the PC before or together with the app. An older app works with a newer PC.
- With an older PC that has no drafts and no jobs, there is nothing to miss a field in, so the message only appears
  after the first upload.
- With an older PC, an upload that isn't a cleaned book shows the PC's message without the offer to clean it, because
  that PC sends no code.

## A-029 ViewModels for the Convert, Library and Book screens
Status: Accepted · Uses A-003 · Amends A-027 (turning the phone)
Context: These screens kept their state and their requests in the composition. Turning the phone or changing the
language recreates the activity (the manifest has no `configChanges`). That closed open dialogs and loaded everything
again. Leaving a tab dropped its state too.
Decision:
- **One ViewModel per screen**, each with one `StateFlow` of an immutable state. `ui/ViewModels.kt` makes them from
  `AppGraph`, with no DI framework (A-003). They hold no Context, Resources or `MediaController`.
- **Convert and Library belong to the activity.** `toTab()` drops Convert's navigation entry. Navigation's
  `saveState` / `restoreState` would keep it, but would also bring Review back after an approval. A book's ViewModel
  belongs to its navigation entry.
- **Small interfaces** (`ConvertApi`, `LibraryApi`, `DownloadActions`, `VoiceMemory`), implemented by `ApiClient`,
  `AppDownloads` and `Settings`. The tests use fakes on virtual time.
- **Requests follow the screen.** `resume()` returns the coroutine it starts and the screen cancels it on pause, so an
  old screen can't stop a newer one's work. Convert polls every 2 s, one loop at a time. Actions run in
  `viewModelScope`, so they finish while the screen is recreated or on another tab.
- **Only newer answers count.** Requests are numbered and a late answer is dropped. There is no lock around a refresh:
  a blocking OkHttp call can't be cancelled, so a stalled one would hold up the next screen.
- **Pairing is read on every refresh.** `AppGraph.api()` returns the same client until the pairing changes. With
  another one, the old PC's data and Convert's dialogs go, and its late answers are ignored.
- **Book loads the manifest** on opening, on coming back, and when its downloads end while it is shown. A recreated
  screen (`isChangingConfigurations` at pause) loads it again only after an error.
- **Errors are values** (`UiError`, `PcDelete`, `LibraryMessage`), turned into text on screen, so they follow a
  language change. Library's snackbars go through a buffered channel, which keeps a message while no screen collects.
- **`SavedStateHandle`** keeps the Library tab and Book's selection through process death, as `rememberSaveable` did.
  Dialogs survive the activity being recreated, but not process death.
- **Convert's voice dialog keeps its own voice list**, since `/info` is read again on resume. It can now stay open for
  long, so it closes when a refresh shows that its book has no one-tap Convert any more.
- Playback and the voice sample player stay in the screens, and so do the open ⋮ menu and the scroll position. Upload,
  Review, Downloads, Settings and Pair are unchanged.
Why: The state outlives the screen that shows it, and polling, late answers and pairing again can be tested without a
phone.
Consequences:
- If the voice dialog was still loading when the user left the tab, it opens when they come back.
- Library messages that arrive on another screen show on returning to Library.
- A sample that is playing stops when the phone is turned.
- As before, after a failed action on Convert the list was read again, which cleared the error if it worked. Fixed in
  A-030.

## A-030 An action's error on Convert stays until the next action
Status: Accepted · Amends A-029
Context: Actions and refreshes shared one error. The list is read again right after an action and every 2 s, so a
refused action's error could go before it was read.
Decision: `ConvertUiState` has two errors. `error` is the last refresh's, and the next one that works clears it.
`actionError` is the last action's. It stays until the next action starts: Convert on a book, the dialog's convert
button, or Yes to a question. Opening a question doesn't clear it. The screen shows both, or one if the texts are the
same.
Why: The user chose this (2026-12-01). An action's error is about what the user did, so a refresh can't make it out of
date.
Consequences:
- The error has no close button. It also goes when the phone is paired again or the app's process ends.
- If the PC couldn't be reached during an action, that message stays after the PC is back, until the next action.

## A-031 Builds between releases are named by `git describe`
Status: Accepted · Amends A-020
Context: Every build that wasn't from a tag was called 0.5.0, even after v0.7.0. The user installed a new `master`
build and couldn't tell it was newer.
Decision: Without `VERSION_NAME`, `versionName` is `git describe --tags --match "v[0-9]*" --always` without the `v`:
`0.8.0` on the tag, `0.8.0-3-gabc1234` three commits after it. Without tags (a shallow checkout, as in `ci.yml`'s `android` job) it
is only the commit, and outside git `dev`. A release still takes its name from its tag, and `versionCode` is
unchanged.
Why: It names the exact commit, and there is no number to update by hand. A `0.8.0-dev` name would read as older than
0.8.0.
Consequences:
- The name doesn't show uncommitted changes.
- A clone that hasn't fetched the newest tag counts from an older one. The commit in the name is still right.

## A-032 AZW3 and MOBI can be uploaded
Status: Accepted · Desktop D-061 · Amends A-013
Context: The PC now cleans AZW3 and MOBI books. The app only uploads them.
Decision: `ConvertRules.isUploadable` also accepts `.azw3` and `.mobi`. The file picker, "Open with" and Share also
take `application/x-mobipocket-ebook`, `application/vnd.amazon.mobi8-ebook` and `application/vnd.amazon.ebook`. As in
A-013, the file name decides, so `.azw` is refused. An already-cleaned book must still be an `.epub`.
Why: Android's own list of types has the MOBI type but none for `.azw3`, so AZW3 files can also come as
`application/octet-stream`, which was already accepted. Apps that know Kindle files may send one of the Amazon types.
Consequences:
- An older PC refuses these files with its own message. The API has no new fields, so its version didn't change.
- A book with DRM uploads normally, then shows the PC's reason as the draft's error, in English like other PC messages.
- On the Redmi K60E, Android gave the `.mobi` the Mobipocket type, and the `.azw3` and `.azw` files
  `application/octet-stream`. Picking, "Open with" (`.mobi`) and Share (`.azw3`) work there (AND-M58), and
  an `.azw3` is refused as an already-cleaned book (AND-M59). No file came with an Amazon type.

## A-033 Settings shows the PC's version and the app's
Status: Accepted · Desktop D-063 · Uses A-031
Context: The PC's version is now in `/info`, but the app ignored that field, and its own version was only in Android's
app info. The user wants to see on the phone what the PC runs.
Decision: Settings ▸ PC shows both versions, in the same `git describe` form. `VersionTexts.kt` gets the PC's from
`/info` each time Settings opens, only when paired. While it waits it says "checking…". If that fails it says
"couldn't check", and "unknown" is only for a PC from before D-063 or one that doesn't know its version. The app's own
version comes from `PackageManager` and also shows when not paired.
- The result belongs to one pairing, and the request uses that pairing's address. Pairing with another PC cancels it,
  so a late answer from the PC before is never shown.
- It is separate from the buttons and the speech engine section, so neither waits for it.
Why: "unknown" must not also mean "offline". The two versions are only shown, never compared: a PC and an app from
different commits can work together, and `api_version` is what tells whether they can.
Consequences:
- Opening Settings sends one more request, and it isn't repeated while Settings stays open.
- The reason for "couldn't check" isn't shown next to it. The speech engine section usually shows it, from its own
  requests.
- An answer that isn't the PC's, such as a Wi-Fi login page, also shows "couldn't check" (A-034).
- The screen has no automated test; the model does (AND-03c). Checked on the phone, except after Unpair (AND-M60).

## A-034 An answer that isn't the PC's is an `IOException`
Status: Accepted · Amends A-033
Context: A Wi-Fi login page can answer at the PC's address with a 200 and HTML. `ApiClient` then threw a
`SerializationException`, but nearly every screen catches only `IOException`. So Settings (the speech engine section)
could crash, and so could pairing, Library, Book, Convert, Review and Upload. A-033 handled it only for the version
line. Found by reading the code, not seen on a phone.
Decision: `ApiClient` turns every answer it can't decode into `BadAnswer`, an `IOException`. `errorText` says in the
app's language that something other than epub2ear answered, and suggests signing in to the Wi-Fi or turning on the VPN.
- For drafts and jobs, a missing field is still `ServerTooOld` (A-028), which is checked first.
- **Downloads behave as before:** moving an old download still gives up on bad data (`OldDownloads`), and "download
  all" still says "Bad data from the PC". Both catch `BadAnswer` before `IOException`. `Downloader` decodes the book
  itself, so a queued chapter still fails alone.
Why: One place covers every call, including new ones, and a screen can't forget it. Catching it on each screen had
already missed some.
Consequences:
- Pairing, Library and Convert show their usual "can't reach the PC" text, as they do for any `IOException` while
  loading.
- A damaged answer from the real PC gets the same text, because the app can't tell the two apart.
- Voice samples, covers and audio aren't JSON, so this doesn't check them.
- Automated for every JSON call (AND-08f). The screens themselves weren't tried against a login page (AND-G14).

## A-035 The token for audio and covers is a header
Status: Accepted · Desktop D-067 · Amends A-007
Context: ExoPlayer, the media notification and Coil load the PC's files themselves, so their URLs had `?token=`. Media3
gives the cover's URL to whatever connects to the media session, such as the system's media controls. The server now
ignores `?token=`.
Decision: `fileUrl` has no token. `MediaAuth` gives the `Authorization` header for a URL, but only if its scheme, host
and port are the paired PC's and its path is under `/api/v1/`. It reads the pairing for each request.
- **Player and notification:** one `ResolvingDataSource` adds the header for both, through ExoPlayer's
  `DefaultMediaSourceFactory` and the session's `DataSourceBitmapLoader`. The session adds its own size limit and cache.
- **Covers on the screens:** Coil's image loader uses an OkHttp client with `MediaAuth` as its interceptor.
Why: A token kept from when the service started would be old after pairing again. A playlist can still hold the URLs
of the PC paired before, and that PC must not get the new one's token. Media3's own classes do this without a new
library.
Consequences:
- Each request reads the saved pairing on its loading thread and waits for it. After the first read it's in memory.
- This app works with an older server, which already takes the header. An older app can't stream or show the PC's
  covers with the new server, so **update the app first**.
- After pairing with another PC, streamed chapters in the old playlist stop loading. Playing the book again makes a new
  playlist.
- A redirect to another host must not take the header along. It is tested for covers (OkHttp). The player uses
  Android's own HTTP client, which isn't tested for this.
- Unit tests cover `MediaAuth` (AND-23), but not its use in the player, the notification or Coil. The user checked
  those on their phone, also after Pair again (AND-M61). Pairing with another PC wasn't tried.

## A-036 A notice when a conversion ends, with a one-tap download
Status: Accepted · Desktop D-070 · Uses A-027 and A-029
Context: Nothing on the phone said that a conversion had finished. There is no push service (no Google services), so
the app has to ask the PC.
Decision:
- **One job, `conversions`:** it asks for `/drafts`, then `/jobs`, until nothing is watched: every 10 s in the first 2
  minutes after one is added, else about every 30 s. It's a `dataSync` foreground job if Android allows it, with
  silent progress ("Checking the PC…" until the first answer). The user chose this over rarer checks with no progress
  (2026-12-01). `UniqueJob` has A-027's scheduling rules, for this job and the download job.
- **The open Convert screen's answers** (every 2 s) are used at once, between the job's own checks. Only the job posts
  notices, so none comes twice. These answers don't count misses, because the screen asks for the jobs first. The
  quick checks and this were added after the phone check: a short conversion was over while it said 0%.
- **What is watched:** conversions started from Convert, Review or an upload that converts at once, and what an open
  Convert screen sees queued, running or being cleaned to convert. Jobs are followed by id. "Clean & convert" is
  followed by its draft until that has a job. Opening the app starts the job again if something is still watched.
- **How it ends:** finished and failed ones get a notice. Cancelled ones don't. Those the PC doesn't list any more, or
  that stopped at review, leave without one after two checks in a row. One miss can fall between two of the PC's steps.
  `visible` isn't used: it is already false when a job of over 10 minutes ends.
- **The saved list** (`conversions.json`) belongs to one PC's address, and goes on unpairing, a 401, a PC that is too
  old, or pairing at another address. An item leaves it only after its notice is posted. The latest 50 notified ids
  are kept, so a late answer can't add one again.
- **PC out of reach:** the job keeps checking, and the fifth failure in a row (not counting those in the first 2 minutes)
  ends it until a later try (linear 30 s backoff). After 24 hours with no answer, the next failed check drops the list.
- **Notices:** "finished" opens the book and has **Download**. "Failed" opens Convert. They have their own channel at
  normal importance. `MainActivity` takes its own actions, not `ACTION_VIEW` (a file to upload), and checks the book id.
- **Download** sends a broadcast to `NoticeDownloadReceiver`, which isn't exported. It saves a job with the book and
  the job's `chapters`, then removes the notice. The job uses the input of those from before A-027, so it keeps trying
  until the PC answers, then adds missing and changed chapters to the download list. Null `chapters` (all of them, or
  an older PC) checks every chapter.
- **Notification ids:** 1000 downloads, 1001 playback (Media3's default), 1002 progress, from 10000 one per
  conversion. These aren't reused, and are also the `PendingIntent` request codes, because extras don't tell two apart.
Why: Without the job's chapters, Download would also fetch older chapters the user had skipped. The broadcast only
saves a job, so it works with the app closed and the PC out of reach.
Consequences:
- **Checks can be late or stop:** Doze or the phone maker can do that, and they may only continue when the app is
  opened. After a force stop, the app must be opened.
- Android 12+ may not let a job that starts in the background, such as a retry, be a foreground job. Android can then
  stop it after about 10 minutes and run it again later.
- Android 15+ limits `dataSync` to about 6 hours a day, shared with downloads.
- Restarting the PC's server forgets its jobs, so there's no notice. Nor is there one after 24 hours without an answer.
- Pairing again at the same address keeps the list. Another PC there doesn't list those jobs, so they leave it.
- Conversions started elsewhere, such as on the web page, are only seen while the Convert screen is open.
- After Download is tapped, the notice goes at once. The Downloads screen shows nothing until the PC has answered. The
  job tries for as long as the PC can't be reached, and can't be cancelled in the app. If the book is gone, the answer
  isn't the PC's or the phone isn't paired, it gives up with no message.
- After pairing with another PC, Download on an older notice asks the new PC.
- The PC can go back to sleep 30 minutes after the last conversion, even during a download (desktop D-070).
- Without the notification permission there are no notices. Converting still works.
- The notice shows the file name, as the Convert screen does. A posted notice keeps the language it was posted in.
- **Download's retry can wait until the app is opened.** On the K60E, it waited 12 minutes after a short loss of the
  PC. Android had marked the job as restricted. Its overheating level was 3 (severe), but it still ran at that level
  once the app was opened. The level matched an old saved reading: minutes later, the live sensor was normal, and a
  restart reset the level. This may be why, but it isn't proven. Trying again for about a minute within the job was
  offered, and the user chose to only document this (2026-12-01).
- **On the K60E, the "finished" notices made no sound,** though their channel has one and the user found sound on.
  The cause isn't known, and the user chose to only note it (2026-12-01).
- **In the background, a short conversion can still end before its progress changes.** Progress counts sentences, so it
  can stay at 99% for minutes while the PC makes a very long chapter's audio file.
- The rules, the saved list and the checking loop are unit-tested (AND-24, AND-25). The user ended the phone check
  early (2026-12-02): AND-M62 was partly run, and AND-M63 (except one tap) and AND-M64 weren't.

## A-037 The PC picks the voice for a language
Status: Accepted · desktop D-078 · Amends A-021, A-025 and A-028
Context: `ConvertRules` had its own copy of the rule for which voice to show, next to the web page's and the PC's. After
another language was picked, the app showed that language's default and remembered it, so the voice picked before for that
language was lost. The web page went back to that voice.
Decision:
- The app asks the PC (`GET /voices/start`) with the voices it remembers: when Upload opens, for a book in Review and in
  the voice dialog, and when another language is picked. A library book's `start_voice` is still used as it is (A-028).
- `voiceFor`, `preferredVoice`, `rememberedVoice`, `startVoice` and `startVoiceFor` are gone from `ConvertRules`.
  `startLanguage` stays: the last language picked, else the app's.
- **Picking another language now brings back the last voice picked for it,** as on the web page.
- While the PC hasn't answered, Convert and an upload that converts are off. Only the last question counts, and a voice
  picked by hand meanwhile stays. The dialog's part is in `ConvertViewModel`, and Upload and Review share
  `LanguageChange` (`StartVoice.kt`).
- **Older PC:** without the route, `ApiClient` throws `ServerTooOld`, so the screens say "Update epub2ear on the PC"
  (as in A-028). Uploading a book only to clean it still works.
Why: One rule for the page and the app (desktop D-078).
Consequences: Picking a language needs the PC, as everything on these screens does. `LanguageChange` and the two
screens that use it have no automated test, like the rest of those screens (AND-G13).
