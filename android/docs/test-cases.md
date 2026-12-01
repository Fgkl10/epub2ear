# Android component: test-case library

The written test cases for `android/`. Each case is **Automated** (a JUnit or pytest name), **Manual** (run on the
phone), or a **Gap** (known untested or unhandled behavior).

Run the automated cases:
- JVM unit tests: `cd android; .\gradlew :app:testDebugUnitTest` (plus `:app:lintDebug`, which fails on errors)
- The contract test: `.venv\Scripts\python -m pytest tests/test_android_contract.py`

CI runs both on each PR into `master` (`android` and `test` jobs in `.github/workflows/ci.yml`).

Manual cases were run on a Redmi K60E (HyperOS 2.0, Android 14) over ZeroTier, against a test server on scratch data
with a one-chapter made-up book. "Pass (date)" records the last run. AND-M53 to AND-M55 were run on an Android 14
emulator (x86_64) instead, through adb, with a debug build under its own application id. A local proxy logged the
requests and could remove the fields of desktop D-057 to act as an older PC. No crash was logged.

Status legend: Automated · Manual · Gap

## API contract

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-01 | Fixtures match the server | Convert a made-up story with the fake TTS; compare `/info`, `/books`, `/books/{id}`, `/drafts`, `/drafts/{id}`, `/drafts/{id}/chapters/0`, `/jobs`, `/settings/tts`, `/voices/samples` and the refusal of a book that isn't cleaned (`error_not_cleaned.json`, A-028) with the fixtures | Same keys and types at every level; no real host, address, token or PC path in the fixtures | Automated `tests/test_android_contract.py::test_and01_android_fixtures_match_the_server` |
| AND-06 | The Convert tab decodes the server's JSON | Decode `drafts.json`, `draft.json`, `draft_chapter.json`, `jobs.json` (made by AND-01) and a hand-written report | Drafts, report (chapter and removed pairs), chapter text and jobs decode, with the PC's stage, actions, default chapters, start voice and `visible` (A-028) | Automated `ConvertModelsTest` |
| AND-06b | Values of a newer PC (A-028) | A draft and a job with a status and stage the app doesn't know, and an extra action | They read as `UNKNOWN`; the rest decodes | Automated `ConvertModelsTest.valuesOfANewerPcReadAsUnknown` |
| AND-03 | The app decodes the server's JSON | Decode the fixtures | `Info`, `BookSummary`, `Book` decode; every `pair_url` parses; `Info.languages` is en and zh, each default among its voices; chapter audio names, sizes, times; sentences end at the chapter's duration; unknown fields ignored | Automated `ModelsTest` (`info`, `books`, `book`, `ignoresFieldsItDoesNotKnow`) |
| AND-16 | The PC's settings decode (A-025) | Decode `settings_tts.json`, `voice_samples.json` (made by AND-01) and an engine fixed with `--tts` | Engine in use, each engine's `available` / `reason` / `note_key`, `fixed_by`; samples `{count, bytes}` | Automated `ConvertModelsTest.pcSettings` |
| AND-03b | An older PC without `languages` | Decode an `/info` with only `voices` and `default_voice` | One English language made from the flat list (A-021) | Automated `ModelsTest.infoFromAPcBeforeChineseVoices` |

## Convert tab (M4b, M12)

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-07 | What the app works out itself (A-028) | Status labels, "New only", approve label, Approve with nothing ticked or when the PC says no, mixed-voice warning, uploadable names | Same results as `desktop/web/app.js`. Labels are values (`StatusLabel`, `ApproveLabel`, `MixedVoice`) that the screens localize (A-017) | Automated `ConvertRulesTest` |
| AND-07d | Lists, buttons, jobs shown, default chapters | Moved to the PC (A-028) | desktop RULE-02 to RULE-05, RULE-09 | Automated `tests/test_rules.py` |
| AND-07e | Remembered and start voice (A-025) | `rememberedVoice` with nothing saved (en / zh app), a saved language and voice, a voice or language the PC no longer offers; `startVoiceFor` with and without the PC's `start_voice` (A-028) | App language's default; the saved voice; the language's default; the PC's voice first, else the one saved for the book's language | Automated `ConvertRulesTest.rememberedVoice`, `ConvertRulesTest.startVoiceForABook` |
| AND-07f | Voice in another language (A-025) | `otherLanguage` for a Chinese voice on an English book, the reverse, a match, an unknown voice, no report | `zh`, `en`, then null for the rest | Automated `ConvertRulesTest.voiceInAnotherLanguage` |
| AND-M43 | Ready to convert and the voice dialog | Upload a .txt without "Convert right after cleaning"; tap Convert under Ready to convert (1); pick a Chinese voice for the English book, tap the button, Back, pick an English voice, convert | No voice picker on Upload; the book waits under Ready to convert (1) as "cleaned"; the dialog starts on an English voice; the language line and "Convert anyway?" appear; the book moves to Converting & converted | Manual, pass (2026-11-30, K60E, Piper engine) |
| AND-M44 | Mix question in Review | Review again on a book converted with one voice; tick one chapter, pick another voice, tap convert | The mixed-voice line and "Convert anyway?"; Back keeps the review open | Manual, pass (2026-11-30, K60E) |
| AND-M45 | PC speech engine from the phone | Settings → Speech engine on the PC: switch to Piper, then back to Kokoro-82M; open Convert | Engines listed (Azure "(not set up)" without its key); the switch is saved on the PC; the dialog's voices follow the engine | Manual, pass (2026-11-30, K60E) |
| AND-G10 | Engine switch refused while converting | Switch the engine while a conversion runs | The PC's 409 message under the dropdown | Gap (409 mapping covered by AND-08c, not run on the phone) |
| AND-07b | Voices by language | `languageOf`, `voiceFor` (kept, English voice for a Chinese book, a voice the PC no longer offers, no list yet), `startVoice` for zh / en | As in A-021, the same as the web page (desktop D-043) | Automated `ConvertRulesTest.voicesByLanguage` |
| AND-07c | Voice names | `voiceLabel` for a named English voice with traits, one without traits, a v1.0 Chinese voice, a numbered voice with and without traits; `ModelsTest.info` reads `voice_details` from the fixture | "Nicole · American woman, deep, calm (af_nicole)", "Lewis · British man (bm_lewis)", "Man 025 · deep, lively (zm_025)", "Man 009 (zm_009)"; details match `voices` in order (A-022) | Automated `ConvertRulesTest.voiceNames`, `ModelsTest.info` |
| AND-M40 | Voice names on the phone | In 简体, English and 繁體: Add a book, open the Voice dropdown in English and 中文 | Labels as on the PC's page in the app's language; picking one still converts with that voice | Manual, pass (2026-11-28, K60E: the user checked the labels) |
| AND-M38 | Language ▸ Voice on the phone | Add a book: switch Language to 中文, play a sample, upload a Chinese EPUB; Review it | The Voice list follows the Language; Review starts on 中文 with a Chinese voice; the book converts | Manual, pass (2026-11-28, K60E, versionCode 104, the 认知觉醒 sample, one chapter with `zf_001`) |
| AND-M39 | Chinese read-along | Play a converted Chinese chapter with the text shown | No spaces between sentences; the highlight moves sentence by sentence; tapping a sentence plays from it | Manual, pass (2026-11-28, K60E, streamed) |
| AND-08 | Requests | Multipart upload (fields including `ocr_lang` (A-026), exact file bytes, progress), cleaned upload route, approve body with the list of chapters, cancel/discard/delete methods and paths, 409/401 errors, the voice sample fetched with the token (404 → `ApiError`) | As listed | Automated `ApiClientTest` |
| AND-08c | The PC's settings requests (A-025) | `ttsSettings`, `setTts` (body), a 409 on `setTts`, `voiceSamples`, `deleteVoiceSamples` | `GET`/`PUT /settings/tts` with `{"backend": …}`, the 409 as `ApiError` with the PC's message, `GET`/`DELETE /voices/samples` | Automated `ApiClientTest.pcEngineAndSamples` |
| AND-08d | An older PC (A-028) | Drafts, a draft and jobs as a PC before desktop D-057 sends them; then `/books` | `ServerTooOld` for the three; the books decode | Automated `ApiClientTest.aPcThatIsTooOldIsNamed` |
| AND-08e | Error codes (A-028) | The real `not_cleaned` answer (fixture), a 422 with a list as its `detail`, an answer with no code | `errorCode` is `not_cleaned`, null, null; `code` stays the HTTP status; the 422 says "The PC answered 422" | Automated `ApiClientTest.errorsCarryTheServersCode`, `errorsCarryTheServersMessage` |
| AND-M53 | Convert with the PC's rules (A-028) | Two made-up books uploaded to the PC through its API. One-tap Convert on the one-chapter book, cancelled midway; Review on the other, with one chapter unticked. Then an older PC (proxy): Library and Convert, and the PC updated again | One-tap Convert and Review convert what was asked, and Review only the ticked chapter; the cancelled job ends at 65 of 121 and its book is ready to convert again; with the older PC, Convert shows "Update epub2ear on the PC" and Library still lists the book; Convert recovers by itself | Manual, pass (2026-12-01, emulator; the message in Simplified Chinese) |
| AND-G12 | The rest of M2 (A-028) | With an updated PC: upload from the app, resume, Listen, Discard, an original .epub as "Already cleaned". With an older PC: Review, Convert in English and Traditional Chinese, downloads and playback. All of it on a real phone | As before; "Update epub2ear on the PC" on Convert and Review, and the rest works | Gap (not run). Covered without a device by AND-06 to AND-08e and, for the same API calls, desktop RULE-M01 |
| AND-15 | Kept voice samples (A-023) | Put two samples, replace one, clear; ids like `../x`, `a/b`, `.hidden`; `Format.smallSize` 0, 45 300, 6 100 000 bytes | Kept and replaced whole, no `.tmp` left, count and size right, cleared; bad ids refused; "0.0 KB", "45.3 KB", "6.1 MB" | Automated `SampleStoreTest` |
| AND-M41 | Sample wait on the phone | Restart the PC's server; Add a book: ▶ a voice; ▶ another and tap the spinner; ▶ the first again; Settings → Storage → Delete voice samples | Spinner and "Preparing sample…" until it plays; the tap cancels; the first replays at once; Settings shows the size ("0.0 KB" after delete) | Manual, pass (2026-11-28, K60E) |
| AND-08b | Upload over a closed pooled connection | The server closes the connection after a 400; the next upload reuses it | Resent on a fresh connection; succeeds | Automated `ApiClientTest.uploadRetriesWhenThePooledConnectionWasClosed` |
| AND-M12 | Upload, review, convert one chapter | Picker → .txt → Upload & clean → Ready to convert → Review → read a chapter → untick one → Convert 1 chapter → progress → Listen | Only the ticked chapter is converted | Manual, pass (2026-11-30, M12 flow) |
| AND-M13 | Mixed-voice warning | Review again after a partial conversion; pick another voice | Warning shown (and asked since M12: AND-M44) | Manual, pass (2026-11-28) |
| AND-M14 | Convert right after cleaning | Upload a one-chapter .txt with "Convert right after cleaning" (the voice picker shows only then) | Cleans and converts by itself | Manual, pass (2026-11-28; the switch's label changed in M12) |
| AND-M15 | Cleaned upload | Upload a .std.epub with "Already cleaned" | Converts at once | Manual, pass (2026-11-28) |
| AND-M16 | Not a cleaned book | Upload an original .epub with "Already cleaned"; wait 10 s; "Clean it" | Offer to clean; uploaded to clean (failed with "unexpected end of stream" before the A-012 fix) | Manual, pass (2026-11-28) |
| AND-M17 | OCR option | Pick a PDF, then a .txt | OCR modes enabled only for the PDF | Manual, pass (2026-11-28) |
| AND-M46 | Scan language (A-026) | Pick a scanned Chinese PDF (蛤蟆先生, 101 pages); check the Scan language row; choose 中文; Upload & clean | The row is enabled for the PDF with OCR not Never and starts on the app's language; the draft reaches review with 19 chapters and `ocr_lang` `zh` on the PC; no errors in logcat | Manual, pass for the upload (2026-11-30, K60E over ZeroTier: review with 19 chapters, `ocr_lang` `zh`, logcat clean). The row's enabled state and default were not reported separately |
| AND-M18 | Cancel a conversion | Start a ~70-sentence chapter, cancel while running | Job "cancelled" partway (55/71 seen) | Manual, pass (2026-11-28) |
| AND-M19 | Discard a draft | Discard a draft in review | Gone from the list and the PC | Manual, pass (2026-11-28) |
| AND-M20 | Open with / Share | Share a .txt from the file manager; open an .epub from WeChat with "Open with other app" | The app opens Add a book with the file chosen | Manual, pass (2026-11-28) |
| AND-M21 | Delete from PC | Book → ⋮ → Delete from PC → confirm | Gone from the PC tab | Manual, pass (2026-11-28) |
| AND-G03 | Delete from PC while converting | Delete a book whose conversion runs | The 409 message on the book screen | Gap (409 mapping covered by AND-08, not run on the phone) |
| AND-G04 | Leaving the Upload screen during an upload | Press Back while uploading | The upload is cancelled (A-012) | Gap (known limitation, not tested) |

## Screen state (A-029)

AND-20 to AND-22 use fakes and virtual time (`ViewModelFakes.kt`). Like a blocking request, a fake one that was held
isn't stopped by cancelling it.

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-20 | Convert: polling | Resume, pause, resume; two screens at once, the old one leaving last; a stalled request, then a new screen | Every 2 s while resumed, only one loop; a stalled request doesn't hold up the next screen | Automated `ConvertViewModelTest` (`pollsOnlyWhileResumed`, `onlyOneLoopRuns`, `aStalledRequestDoesNotHoldUpTheNextScreen`) |
| AND-20b | Convert: answers and errors | A late answer; no connection; an older PC, then a replaced token, then neither; pairing with another PC while the dialog and a question are open and a request is on its way | The newest answer stays; the lists stay during an error, which clears after it; nothing of the old PC is left | Automated `ConvertViewModelTest` (`aLateAnswerDoesNotReplaceANewerOne`, `errorsKeepTheListsAndClear`, `anOldPcAndAReplacedTokenRecover`, `pairingAgainDropsTheOldPc`) |
| AND-20c | Convert: dialogs and actions | Pick a voice with "Convert anyway?" open, then a new screen; convert or confirm with the screen gone; tap Yes twice; the book is converted elsewhere; `/info` after a resume | The picks, voice list and question stay; each action runs once and the list is read again; the dialog closes; the voices are read again | Automated `ConvertViewModelTest` (`theDialogSurvivesANewScreen`, `convertFinishesWithNoScreen`, `confirmDoesTheActionOnce`, `theDialogClosesWhenItsBookCantBeConverted`, `theVoicesAreReadAgainAfterAResume`) |
| AND-20d | Convert: a failed action (A-030; was AND-G14) | The PC refuses a cancel: refreshes work, one fails, a new screen, another question is opened, then Yes; the PC refuses the voice dialog's request, then the approval, and each is tried again; pairing with another PC | The error stays through all of it, next to a refresh's error, and goes when the next action starts or with the old PC; a refused Convert can be tried again | Automated `ConvertViewModelTest` (`anActionsErrorStaysUntilTheNextAction`, `aRefusedConvertCanBeTriedAgain`, `pairingAgainDropsAnActionsError`). How the screen shows both errors isn't tested |
| AND-21 | Library | The tab after process death; one request per resume or Refresh; a late answer; no connection, 401, another PC, not paired; downloads while shown and hidden; "download all" with no screen | The tab is kept; the newest answer counts; no books of the old PC; the phone's books are read only while shown, and on coming back; each message is delivered once | Automated `LibraryViewModelTest` |
| AND-22 | Book | Recreate the screen, also after an error; come back from elsewhere; downloads end while shown, hidden or being recreated; the selection after process death; download, stop, retry; both deletes, with a 409 and a late answer; another PC | A recreated screen doesn't load the manifest again, except after an error or when the downloads ended; coming back loads it once; picks that can't be downloaded any more go; a deleted book doesn't come back | Automated `BookViewModelTest` |
| AND-M54 | Convert's state on a device | Turn the screen with the voice dialog open, with "Convert anyway?" open (then Back), and with the cancel question open (then Yes); during a conversion, open Library, turn the screen both ways and come back; pair again through the proxy from Settings; stop the proxy, then change the app's language to English (`adb shell cmd locale set-app-locales`) | The dialogs and the picked Chinese voice stay; Yes still sends the cancel; progress goes on; Library asks the new address once; the lists stay, the error turns from Chinese to English, and it goes when the proxy is back | Manual, pass (2026-12-01, emulator). The cancel after the turn came too late: the job was on its last sentence and finished. AND-M53 cancels one midway |
| AND-M55 | Book's state on a device | Open a one-chapter book, long-press the chapter, turn the screen both ways, go to the home screen and return; then `adb shell am kill` in the background and reopen; download the selected chapter; count `GET /books/{id}` in the proxy's log | The selection stays each time, also in the new process; 1 request on opening, none for the turns, 1 on returning, 1 after the restart; the download sends 1 before the audio and 1 after it, and the chapter is on the phone | Manual, pass (2026-12-01, emulator; a 15 KB manifest). Before the download, one tap during the slow start of the new process was lost: the screen didn't change and nothing was sent. The same tap worked once the app was idle |
| AND-G13 | The rest of screen state | On a real phone: AND-M54 and AND-M55, also with a large book (a manifest of megabytes). Pair with another PC that has other books; the in-app language setting; Library's tab after process death | As in AND-20 to AND-22 | Gap (not run on a device). How the screens use the ViewModels, and `isChangingConfigurations` at pause, have no automated test, only AND-M54 and AND-M55 |
## Pairing

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-02 | QR link parsing | Valid links (IPv4, host name, IPv6, no port, https) and invalid ones (no/short/bad token, path, query, user info, other scheme) | Valid → `Pairing(baseUrl, token)`; invalid → null | Automated `PairUrlTest` |
| AND-M01 | Pair by QR code over ZeroTier | PC page → ZeroTier address → scan in the app | Library screen | Manual, pass (2026-11-28) |
| AND-M02 | PC unreachable | Scan a QR code for a port the firewall blocks | "Can't reach http://…" with ZeroTier / other-address advice; stays on the pair screen | Manual, pass (2026-11-28) |
| AND-G01 | Wrong or revoked token while paired | `epub2ear-server --new-token`, then use the app | Library shows "pair again" | Gap (covered by `NotPaired` in `DownloaderTest`, not run on the phone) |

## Library, versions and downloads

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-04 | Chapter states, merge, positions, media ids | Unit cases for missing / same / changed / dropped chapters; `Position` and `MediaIds` round trips and invalid input | As in A-009; invalid strings → null | Automated `VersionsTest` |
| AND-05a | Full download | MockWebServer book with two chapters | Files byte-identical, `book.json` saved, progress reaches the total, token on every request, no `.part`/`.tmp` left | Automated `DownloaderTest.downloadsTheWholeBook` |
| AND-05b | Cut-off download resumes | Server drops the connection mid-chapter, then a retry | No file under the real name and no listed book after the cut; the retry sends `Range` and completes | Automated `DownloaderTest.aCutOffChapterIsNeverUsedAndResumesWithRange` |
| AND-05c | Only changed chapters fetched | Download chapter 1; re-convert it on the server; download all; download again | Second run fetches ch1 (changed) and ch2 (missing); third fetches nothing | Automated `DownloaderTest.fetchesOnlyChangedOrMissingChapters` |
| AND-05d | Wrong token | Download with a bad token | `NotPaired` | Automated `DownloaderTest.aWrongTokenMeansNotPaired` |
| AND-05e | No path traversal | Bad book ids and file names | Refused | Automated `DownloaderTest.libraryRefusesPathsOutsideItsFolder` |
| AND-17 | The saved download list | Order and duplicates; fail, retry, add again; a new version during a download; remove and re-add; reload; an unreadable file | As in A-027; a re-added chapter has a new id; an unreadable file is an empty list that saves again | Automated `DownloadQueueTest` |
| AND-18a | Working through the list | Two books; chapters and new versions added during the run; a 404 and a chapter gone from the PC; a cut-off; the PC off five times; not paired | In order, every chapter in `book.json`; the manifest reused only for the same version; a bad chapter fails alone; the cut-off resumes with `Range`; the 5th network failure in a row with nothing new, or not paired, fails everything waiting | Automated `QueueRunnerTest` |
| AND-18b | Stopping a stalled chapter | Remove it; remove and re-add it; stop the worker | Stops at once. Removed: `.part` deleted, the next one downloads. Re-added: downloads, in the same run or the next. Worker stopped: item and `.part` kept, no failure counted, then resumed with `Range` | Automated `QueueRunnerTest` |
| AND-18c | Partial files of another version | Cut off a chapter, then re-convert it; a `.part` with no version (older app) | No `Range` request; the files are byte-identical to the PC's | Automated `QueueRunnerTest.aPartOfAnotherOrUnknownVersionIsNeverContinued` |
| AND-18d | Delete a book during its download | Delete it while a chapter is stalled; another book is waiting | The book stays deleted; the other book downloads | Automated `QueueRunnerTest.aBookDeletedDuringItsDownloadStaysDeleted` |
| AND-18e | Clean up without waiting for the next chapter | Remove the active chapter; delete a book while another book's chapter is stalled | The `.part` is gone while the next chapter downloads; the delete doesn't wait for the stalled chapter, which then continues with `Range` | Automated `QueueRunnerTest.aRemovedChaptersPartIsDeletedWhileTheNextChapterIsStillDownloading`, `deletingABookDoesNotWaitForAnotherBooksChapterWhichThenContinues` |
| AND-18f | Counting network failures | Six cut-offs that each download more; four failures with nothing new, one that downloads more, then five with nothing new | Never fails, count 0, then completes; fails everything waiting only after the last five, `.part` kept | Automated `QueueRunnerTest.cutOffsThatDownloadMoreEachTimeNeverFailTheChapter`, `onlyFailuresInARowWithNothingNewStopTheList` |
| AND-19 | Moving a download queued before A-027 | The PC can't be reached, many times; server errors, then an answer; 404, not paired, bad data | Always retries; moves once the PC answers; gives up | Automated `OldDownloadsTest` |
| AND-M03 | Download on the phone | Book → Download | Progress, then ✓; file SHA-256 equals the PC's; no `.part` left | Manual, pass (2026-11-28). After A-027, finished chapters had the PC's MD5 (2026-11-30, see AND-M47 to AND-M50) |
| AND-M04 | Update available | Re-convert the chapter on the PC; reopen the book | Update icon; "Download all converted (1)"; after it, ✓ again | Manual, pass (2026-11-28, before A-027, when the button said "Download 1"; not repeated since) |
| AND-M05 | Delete from phone | Book → Delete from phone | Files gone; position kept; book still on the PC tab | Manual, pass (2026-11-28, before A-027). The book was deleted and downloaded again in AND-M49; its kept position wasn't checked again |
| AND-M47 | Download several chapters | Long-press a chapter (or ⋮ → Select chapters), pick more, Download N; add more during the download; try Select all and Back | Only missing or changed chapters that aren't queued can be picked; Back leaves selection first; they download in order; the badge and the row icons (clock, ring, ✓) follow | Manual, pass (2026-11-30, K60E over ZeroTier, build 161): chapters 4–8 finished in order, 8 added during the download; chapters 1–8 had the PC's MD5. The total and loading text after turning the phone: pass on build 162 |
| AND-M48 | Download all converted | The button on the book screen; the icon on an On the PC row, tapped twice; keep the book screen open while the PC converts another chapter, then leave and return | Everything converted is queued once; the second tap says "Nothing new to download."; the new chapter appears on return | Manual, pass for queuing and the second tap (2026-11-30, build 162: chapters 9–38 queued once, in order). **Gap:** a chapter converted meanwhile wasn't tested |
| AND-M49 | Edit the download list | Downloads: remove the active and a waiting chapter; Cancel all; Stop download on a book; delete a book, then all downloads (Settings), during a download | Each stops at once; finished chapters stay after a cancel; deleted books don't come back | Manual, pass except the gap (2026-11-30). Build 162: removing the active chapter left its `.part` for about 70 s (fixed, AND-18e); a removed waiting chapter left alone, and re-added last. Build 163: the active chapter's `.part` was gone while the next one downloaded. Build 164: Stop download, then Download all converted (which also queued the chapters removed earlier); another book deleted during a download, which continued; Cancel all; both books queued again; finished chapters kept, with the PC's MD5. **Gap:** deleting the book that is downloading (automated: AND-18d) and Settings → Delete all downloads weren't run: they mean downloading about 646 MB again |
| AND-M50 | Network lost, PC off | Turn the network off and on during a download; stop the server until the chapters fail, start it, then Retry and Retry all failed | "Waiting for the network…", then resumes; failed chapters show the reason; Retry starts at once | Manual, pass except the gap (2026-11-30). Build 163, airplane mode for about 70 s: the waiting text was seen, though the job ran for about 60 s before it stopped, which used up one try (counting changed since, AND-18f); it resumed about 36 s after airplane mode ended, with no failed chapter. Only 0.4 MB was saved, so this alone doesn't show that it didn't start over. Build 164, server off: after 5 tries with nothing new (almost 7 minutes), all 14 chapters failed as `UNREACHABLE`. Retry started one chapter at once, which continued from 8.0 MB while the other 13 stayed failed; Retry all failed queued those without stopping it. **Gap:** the exact failure text on screen wasn't noted |
| AND-M51 | The list survives the app | Force-stop the app during a download, then open it | The list is kept; the download resumes | Manual, pass (2026-11-30, build 164): all 17 chapters kept; nothing ran for about 50 s until the app was opened; chapter 23 continued from 18,382,587 bytes. After installing build 163 during a download, chapter 14 also continued from its part (12,422,993 bytes) once the app was opened; the job hadn't restarted by itself in the 2 minutes before that |
| AND-M52 | Download texts in Chinese | Downloads, selection, the snackbar and the notification in 简体 and 繁體 | Translated; nothing cut off | Manual, pass (2026-11-30, build 164, checked by the user). In English, build 163's notification didn't visibly show the number left, after a long title; build 164 shows it first ("17 left" seen) |
| AND-G02 | Download in the background for a long book | Start a large download, leave the app, lock the screen | Finishes; notification shows the chapter, progress and number left | Partly tested (2026-11-30, build 163, charging over USB): locked for about 3.5 minutes, it kept downloading and went on to the next chapter, at about 65 KB/s (about 200 KB/s with the screen on; cause unknown). **Gap:** a whole long book in the background, and on battery |
| AND-G11 | Update the app with an old download waiting | Queue a download offline in a version before A-027; install the new version; go online | Its chapters move to the list and download | Manual, pass (2026-11-30, build 154 → 160): chapter 3 moved by itself and had the PC's MD5. It moved about 2 minutes late, on the old job's fifth attempt; why the earlier ones failed is unknown. That showed the older app's attempts could make the move give up, which was fixed afterwards (AND-19). **Gap:** the fix wasn't run with a real old job |

## Playback

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-M06 | Offline playback | Airplane mode on; play a downloaded book | Plays | Manual, pass (2026-11-28) |
| AND-M07 | Lock screen and notification controls | Play, lock the phone | Controls shown; audio continues | Manual, pass (2026-11-28) |
| AND-M08 | Resume after the app is killed | Pause at a point; swipe the app away; reopen the book | "Continue · ch N, m:ss"; resumes there | Manual, pass (2026-11-28) |
| AND-M09 | Streaming | Play a book that isn't downloaded | Streams from the PC | Manual, pass (2026-11-28) |
| AND-M10 | Headphones unplugged | Unplug or disconnect headphones while playing | Pauses | Manual, pass (2026-11-28) |
| AND-M11 | Long playback with the screen off on HyperOS | Battery "No restrictions" + Autostart; play 30+ min screen off | Keeps playing | Manual, pass (2026-11-28) |

## Read-along and sleep timer (M5)

These manual cases used a made-up two-chapter book (both chapters converted, so "end of chapter" could be checked
against the next one).

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-09 | Sentence lookup and buttons | Positions before, at and between sentence starts, past the end; 1,000 sentences; previous at 0.5 s / 1 s / 2 s into a sentence; next on the last sentence; paragraph grouping; the gap between sentences (English: a space; Chinese: none, A-021) | Same rules as the web reader (A-015) | Automated `SentenceSyncTest` |
| AND-10 | Sleep timer logic | Minutes count down, never below 0, expire; fade over the last 10 s; end of chapter uses the chapter's time left at the speed; invalid minutes refused | As listed (A-016) | Automated `SleepTimerTest` |
| AND-11 | The web reader and the app share the reading rules | Read `app.js`, `index.html`, `app.css`, `SentenceSync.kt`, `Settings.kt`, `PlayerScreen.kt` | Same restart threshold and text size range; the web buttons exist and are wired; both clients start playback from a sentence button | Automated `tests/test_android_contract.py::test_and11_web_reader_and_app_share_the_reading_rules` |
| AND-M22 | Read along while streaming | Play a book that isn't downloaded; open the player | Text shown; current sentence highlighted, a third of the way down; hand scroll holds the auto-scroll until 4 s after; tapping a sentence plays from it | Manual, pass (2026-11-28) |
| AND-M23 | Buttons and remembered settings | ‹ Sentence / Sentence ›; Larger / Smaller text; cover ⇄ text; force-close and reopen | As in A-015; text size and text/cover choice remembered | Manual, pass (2026-11-28) |
| AND-M24 | Keep the screen on | Screen timeout 15–30 s; text view playing, paused, cover view | Stays on only while the text is shown and playing (failed with `View.keepScreenOn`; passes with the window flag) | Manual, pass (2026-11-28) |
| AND-M25 | Minutes timer with the screen locked | Sleep → Other… → 1 minute; lock the phone | Fades over the last 10 s and pauses; normal volume on the next play | Manual, pass (2026-11-28) |
| AND-M26 | End of this chapter | Near the end of chapter 1 → End of this chapter | Stops at the end of chapter 1; chapter 2 doesn't start | Manual, pass (2026-11-28) |
| AND-M27 | Timer state after leaving the player | Set a timer, pause, leave the player, come back | The sleep button and the mini player still show the time left | Manual, pass (2026-11-28) |
| AND-M28 | Read along offline | Download the book; airplane mode; open the player | Text from the phone's copy | Manual, pass (2026-11-28) |
| AND-M29 | End-of-chapter timer on the book's last chapter | Set "End of this chapter" in the last chapter | Playback ends; the timer clears (`STATE_ENDED`) | Manual, pass (2026-11-28) |
| AND-G06 | Sleep timer after the service is stopped | Set a timer, then stop playback from the notification | The timer is gone (in memory only, A-016) | Gap (by design, not tested) |

## Languages and other phones (M6a)

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-12 | Battery steps per phone maker | `vendorOf` with Xiaomi, Redmi, POCO, HUAWEI, HONOR, samsung, OnePlus, realme, vivo, " iQOO ", an unknown manufacturer with a known brand, Google, motorola, null, "" | The matching vendor; the brand when the manufacturer is unknown; Other for the rest (A-018) | Automated `BackgroundTipsTest` |
| AND-13 | Every string translated | Build with lint | `MissingTranslation` / `ExtraTranslation` (errors) find no key missing from or extra in `values-b+zh+Hans` / `values-b+zh+Hant`; no `LocalContext.getString` in composition | Automated `:app:lintDebug` (CI) |
| AND-14 | Language choice reads back | `AppLanguage.fromTags` with each choice's tag, zh-CN, zh, zh-Hans-SG, zh-TW, zh_HK, zh-Hant-MO, "en-US,zh-Hans", "", " ", fr-FR | The same choice; regions → their script; unknown or empty → the phone's language (A-019) | Automated `AppLanguageTest` |
| AND-M30 | App in Simplified Chinese | The system per-app language set to `zh-Hans` (`adb shell cmd locale set-app-locales app.ebookaudio --locales zh-Hans`, since HyperOS hides that screen); open Library, Convert, Settings, the player | The screens in Simplified Chinese; messages from the PC stay English | Manual, pass (2026-11-28; the download notification not checked) |
| AND-M31 | App in Traditional Chinese | Settings → Language → 繁體中文; open the other screens | As AND-M30 in Traditional Chinese (Taiwan wording) | Manual, pass (2026-11-28) |
| AND-M32 | Settings shows the phone maker's steps | Open Settings on the Redmi K60E | "Playing with the screen off" with the Xiaomi steps; Open app info works | Manual, pass (2026-11-28) |
| AND-M33 | Language choice in Settings | Settings → Language dropdown → 繁體中文; force-close and reopen; then 跟隨手機語言 | Redraws in Traditional at once, Settings stays open; still Traditional after the reopen; back to the phone's language (English) | Manual, pass (2026-11-28, Android 14; again with the dropdown, versionCode 108). **Gap:** not run on Android 8–12, where AppCompat stores the choice |
| AND-G07 | Battery steps on other makers' phones | Open Settings on a Samsung, Huawei/Honor, OPPO/OnePlus/realme, vivo and a Pixel | The steps match that phone's menus | Gap (only a Xiaomi phone is available; the steps follow the vendors' documented settings) |
| AND-G08 | Server messages in Chinese | Use the app in Chinese; cause a PC error; review a cleaned book | Error details, draft/job messages and cleaning-report entries are English (A-017, desktop D-040) | Gap (known limitation) |

## Building and publishing the APK (A-020)

| ID | Case | Steps / input | Expected | Status |
|---|---|---|---|---|
| AND-M34 | Same key on the PC and on GitHub | Build `assembleDebug` and `assembleRelease` locally with `android/keystore/`; build `assembleRelease` with the key in environment variables (as CI) and `VERSION_NAME=9.9.9`; `apksigner verify --print-certs`; `aapt2 dump badging` | All three: certificate `CN=Ebook Audio`, SHA-256 `012e71…a1e5`; versionCode = commit count; versionName 0.5.0 (since A-031: see AND-M56), and 9.9.9 from the variable | Manual, pass (2026-11-28) |
| AND-M56 | Version name between releases (A-031) | `assembleDebug`, then `aapt2 dump badging`: 27 commits after v0.7.0; after one more commit (with Gradle's configuration cache on); with `VERSION_NAME=9.9.9`; with `GIT_DIR` pointing nowhere (as outside git); normally again. The `git describe` command alone: on v0.7.0, and in a shallow clone without tags | `0.7.0-27-ge294aff`; `0.7.0-28-g…`; `9.9.9`; `dev` (code 1); `0.7.0-28-g…` again. Otherwise versionCode = commit count. The command: `v0.7.0`, and only the commit | Manual, pass (2026-12-01) |
| AND-M35 | APK artifact on a master push | Merge a change under `android/`; open Actions → APK | The run passes; the artifact `epub2ear-<count>-<sha>.apk` downloads; same certificate as AND-M34 | Manual, pass (2026-11-28: `ebook-audio-98-d9c3b05.apk`, `CN=Ebook Audio`, SHA-256 `012e71…a1e5`, versionCode 98) |
| AND-M36 | Release on a tag | Push tag `v0.5.0` | A GitHub Release `v0.5.0` with `ebook-audio-0.5.0.apk` | Manual, pass (2026-11-28; the downloaded file's SHA-256 matched the release's digest) |
| AND-M37 | Updates install over each other | On the phone: install the Release APK; then `adb install -r` a newer PC build | Both install without an uninstall; downloads and settings kept | Manual, pass (2026-11-28, K60E: v0.5.0 release, code 98, after a one-time uninstall of the old debug-key build; then a PC `assembleDebug`, code 100, installed over it with `-r`). HyperOS asks for a tap on the phone for each USB install |
| AND-M42 | Renamed app updates the installed one (A-024) | With the v0.5.0 "Ebook Audio" app installed, paired and with a downloaded book: install the first APK built after the rename | Installs over it with no uninstall; the launcher shows "epub2ear" in English, 简体 and 繁體; still paired; the book and its position are kept | Manual, pass (2026-11-30): Redmi K60E, debug 0.5.0 (build 114) → master APK `epub2ear-149-90be803` with `adb install -r`. Android updated it in place: the first install date was kept. The downloaded book's files had the same checksums before and after. Checked on the phone: the name in all three languages, still paired, the book opened without a new download, and it resumed at its position |
| AND-G09 | No key | Build in a clone without `android/keystore/` and without the variables | Builds with the standard debug key (seen in the `ci.yml` PR job) | Gap (`apk.yml`'s missing-secret failure not tested) |

## Known gaps

- No instrumented (on-device) tests and no Compose UI tests in CI: screens are checked by hand (AND-M*).
- `PlaybackService` and `DownloadWorker` have no automated tests; their logic (`DownloadQueue`, `QueueRunner`,
  `Downloader`, `OldDownloads`, `Versions`, `Position`, `SleepTimer`) is unit-tested. The download list's job
  scheduling and screens (A-027) are manual only, on one phone (AND-M47..M52, AND-G02, AND-G11, with their gaps).
  The sleep timer's service glue (session command, extras, fade applied to the player, end-of-item pause) is manual
  only (AND-M25..M27).
- The read-along view (`ReadAlong.kt`: scrolling, highlight, taps) is checked by hand only; its lookup is
  `SentenceSync` (AND-09).
- Cleartext HTTP on plain Wi-Fi (A-005, desktop AUTH-06).
- Engine assets (Piper voice downloads, Kokoro voice ticks, Kokoro v1.1-zh) are not on the phone; Settings points to
  the PC's page (A-025).
- Test setup: files copied to the phone with `adb push` don't show in the file picker until the media scanner indexes
  them (`adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/...`).
- The PC's firewall must allow the server's port on the network the phone uses (found when a test server on another
  port was unreachable over ZeroTier).
