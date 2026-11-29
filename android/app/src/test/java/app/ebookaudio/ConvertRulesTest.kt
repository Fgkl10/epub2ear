package app.ebookaudio

import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.Job
import app.ebookaudio.api.Report
import app.ebookaudio.api.VoiceDetail
import app.ebookaudio.api.VoiceLanguage
import app.ebookaudio.convert.ApproveLabel
import app.ebookaudio.convert.ConvertRules
import app.ebookaudio.convert.MixedVoice
import app.ebookaudio.convert.StatusLabel
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** AND-07: the Convert tab follows the web page's rules (desktop/web/app.js, A-011). */
class ConvertRulesTest {
    private fun report(n: Int) = Report(chapterPairs = (1..n).map { JsonArray(listOf(JsonPrimitive("Ch $it"), JsonPrimitive(100))) })

    private fun detail(
        status: String = "review", chapters: Int = 4, converted: List<Int> = emptyList(), last: List<Int>? = null,
        bookVoice: String? = null, bookSpeed: Double? = null,
    ) = DraftDetail(id = "d", status = status, report = report(chapters), converted = converted, lastChapters = last,
        bookVoice = bookVoice, bookSpeed = bookSpeed)

    @Test
    fun statusLabels() {
        assertEquals(StatusLabel("review"), ConvertRules.statusLabel(Draft("d", status = "review")))
        // "converted 2 of 5" alone
        assertEquals(StatusLabel(null, 2, 5),
            ConvertRules.statusLabel(Draft("d", status = "done", chapters = 5, converted = listOf(1, 2))))
        assertEquals(StatusLabel("done"),
            ConvertRules.statusLabel(Draft("d", status = "done", chapters = 2, converted = listOf(1, 2))))
        // "converting · converted 1 of 3"
        assertEquals(StatusLabel("converting", 1, 3),
            ConvertRules.statusLabel(Draft("d", status = "converting", chapters = 3, converted = listOf(1))))
        assertEquals(StatusLabel("odd"), ConvertRules.statusLabel(Draft("d", status = "odd")))
    }

    @Test
    fun buttonsPerStatus() {
        fun d(s: String) = Draft("d", status = s, bookId = "b")
        // the Convert screen's lists, like app.js renderDrafts (D-049, A-025): every status in exactly one
        assertTrue(ConvertRules.isCleaning(d("cleaning")) && ConvertRules.isCleaning(d("error")))
        assertFalse(ConvertRules.isCleaning(d("queued")) || ConvertRules.isCleaning(d("review")))
        assertTrue(ConvertRules.isReady(d("review")) && !ConvertRules.isReady(d("done")))
        listOf("queued", "converting", "done").forEach { assertTrue(it, ConvertRules.isConverting(d(it))) }
        listOf("cleaning", "review", "queued", "converting", "done", "error").forEach { s ->
            assertEquals(s, 1, listOf(ConvertRules::isCleaning, ConvertRules::isReady, ConvertRules::isConverting)
                .count { it(d(s)) })
        }
        assertTrue(ConvertRules.canCancel(d("queued")) && ConvertRules.canCancel(d("converting")))
        assertFalse(ConvertRules.canCancel(d("review")))
        assertTrue(ConvertRules.canReview(d("done")) && !ConvertRules.canReview(d("converting")))
        assertTrue(ConvertRules.canListen(d("done")) && !ConvertRules.canListen(Draft("d", status = "done")))
        assertFalse(ConvertRules.canDiscard(d("converting")))
    }

    @Test
    fun visibleJobs() {
        val now = 10_000.0
        val jobs = listOf(
            Job("a", status = "running", created = 0.0),
            Job("b", status = "done", created = now - 60),
            Job("c", status = "done", created = now - 700),
            Job("d", status = "cancelled", created = now - 700),
            Job("e", status = "error", created = 0.0),
        )
        assertEquals(listOf("a", "b", "e"), ConvertRules.visibleJobs(jobs, now).map { it.id })
    }

    @Test
    fun defaultPicks() {
        assertEquals(setOf(1, 2, 3, 4), ConvertRules.defaultPicks(detail()))
        assertEquals(setOf(3, 4), ConvertRules.defaultPicks(detail(converted = listOf(1, 2))))
        // an interrupted run is back in review: only the chapters it was doing, minus the finished ones
        assertEquals(setOf(3), ConvertRules.defaultPicks(detail(converted = listOf(2), last = listOf(2, 3))))
        // after a finished run the last approval doesn't narrow the picks
        assertEquals(setOf(4), ConvertRules.defaultPicks(detail(status = "done", converted = listOf(1, 2, 3), last = listOf(3))))
        assertEquals(setOf(3, 4), ConvertRules.newOnly(detail(converted = listOf(1, 2))))
    }

    @Test
    fun oneTapConvert() {
        fun d(converted: List<Int> = emptyList(), last: List<Int>? = null, status: String = "review") =
            Draft("d", status = status, chapters = 4, converted = converted, lastChapters = last)
        // a fresh book: every chapter, sent as null ("all")
        assertEquals(listOf(1, 2, 3, 4), ConvertRules.defaultChapters(d()))
        assertNull(ConvertRules.quickChapters(d()))
        // chapters in the library stay
        assertEquals(listOf(3, 4), ConvertRules.quickChapters(d(converted = listOf(1, 2))))
        // an interrupted run is back in review: only what it was doing, minus the finished ones
        assertEquals(listOf(3), ConvertRules.quickChapters(d(converted = listOf(2), last = listOf(2, 3))))
        // all in the library: nothing new, Review converts again
        assertTrue(ConvertRules.defaultChapters(d(converted = listOf(1, 2, 3, 4))).isEmpty())
        assertFalse(ConvertRules.canQuickConvert(d(converted = listOf(1, 2, 3, 4))))
        assertTrue(ConvertRules.canQuickConvert(d()))
        assertFalse(ConvertRules.canQuickConvert(d(status = "done")))
        // the same picks as a review of that draft opens with
        assertEquals(ConvertRules.defaultPicks(detail(converted = listOf(2), last = listOf(2, 3))),
            ConvertRules.defaultChapters(d(converted = listOf(2), last = listOf(2, 3))).toSet())
    }

    @Test
    fun rememberedVoice() {
        val langs = listOf(VoiceLanguage("en", listOf("af_heart", "bm_george"), "af_heart"),
            VoiceLanguage("zh", listOf("zf_xiaoxiao", "zm_yunxi"), "zf_xiaoxiao"))
        val saved = mapOf("en" to "bm_george", "zh" to "zm_yunxi")
        // nothing remembered: the app's language and its default voice
        assertEquals("af_heart", ConvertRules.rememberedVoice(langs, emptyMap(), null, "en"))
        assertEquals("zf_xiaoxiao", ConvertRules.rememberedVoice(langs, emptyMap(), null, "zh"))
        // the last language picked wins over the app's language, with the voice picked for it
        assertEquals("zm_yunxi", ConvertRules.rememberedVoice(langs, saved, "zh", "en"))
        assertEquals("bm_george", ConvertRules.rememberedVoice(langs, saved, null, "en"))
        // a voice the PC no longer offers (another engine): the language's default
        assertEquals("af_heart", ConvertRules.rememberedVoice(langs, mapOf("en" to "en_US-lessac"), "en", "en"))
        // a language the PC no longer offers: the app's language
        assertEquals("bm_george", ConvertRules.rememberedVoice(langs, saved, "ja", "en"))
        assertEquals("zm_yunxi", ConvertRules.preferredVoice(langs, saved, "zh"))
    }

    @Test
    fun voiceInAnotherLanguage() {
        val langs = listOf(VoiceLanguage("en", listOf("af_heart"), "af_heart"),
            VoiceLanguage("zh", listOf("zf_xiaoxiao"), "zf_xiaoxiao"))
        assertEquals("zh", ConvertRules.otherLanguage(langs, "zf_xiaoxiao", "en")) // Chinese voice, English book
        assertEquals("en", ConvertRules.otherLanguage(langs, "af_heart", "zh"))
        assertNull(ConvertRules.otherLanguage(langs, "af_heart", "en"))
        assertNull(ConvertRules.otherLanguage(langs, "zf_001", "en"))  // a voice the PC doesn't list: unknown
        assertNull(ConvertRules.otherLanguage(langs, "af_heart", null)) // no report yet
    }

    @Test
    fun startVoiceForABook() {
        val langs = listOf(VoiceLanguage("en", listOf("af_heart", "bm_george"), "af_heart"),
            VoiceLanguage("zh", listOf("zf_xiaoxiao", "zm_yunxi"), "zf_xiaoxiao"))
        val saved = mapOf("en" to "bm_george", "zh" to "zm_yunxi")
        fun book(lang: String, bookVoice: String? = null) =
            DraftDetail(id = "d", status = "review", report = Report(language = lang), bookVoice = bookVoice)
        // the voice last picked for the book's language, not the app's or the upload's
        assertEquals("zm_yunxi", ConvertRules.startVoiceFor(book("zh"), langs, saved))
        assertEquals("bm_george", ConvertRules.startVoiceFor(book("en"), langs, saved))
        assertEquals("af_heart", ConvertRules.startVoiceFor(book("en"), langs, emptyMap()))
        // chapters added to a library book keep its voice
        assertEquals("af_heart", ConvertRules.startVoiceFor(book("en", "af_heart"), langs, saved))
    }

    @Test
    fun approve() {
        val d = detail()
        assertEquals(ApproveLabel.All, ConvertRules.approveLabel(d, setOf(1, 2, 3, 4)))
        assertEquals(ApproveLabel.AllAgain, ConvertRules.approveLabel(detail(status = "done"), setOf(1, 2, 3, 4)))
        assertEquals(ApproveLabel.Some(1), ConvertRules.approveLabel(d, setOf(2)))
        assertEquals(ApproveLabel.Some(2), ConvertRules.approveLabel(d, setOf(2, 4)))
        assertNull(ConvertRules.approveChapters(d, setOf(1, 2, 3, 4)))
        assertEquals(listOf(2, 4), ConvertRules.approveChapters(d, setOf(4, 2)))
        assertFalse(ConvertRules.canApprove(d, emptySet()))
        assertFalse(ConvertRules.canApprove(detail(status = "converting"), setOf(1)))
        assertTrue(ConvertRules.canApprove(detail(status = "done"), setOf(1)))
    }

    @Test
    fun mixedVoiceWarning() {
        val d = detail(converted = listOf(1, 2), bookVoice = "af_heart", bookSpeed = 1.0)
        assertNull(ConvertRules.mixedVoiceWarning(d, setOf(3), "af_heart", 1.0))          // same voice
        assertEquals(MixedVoice("af_heart", 1.0), ConvertRules.mixedVoiceWarning(d, setOf(3), "bm_george", 1.0))
        assertTrue(ConvertRules.mixedVoiceWarning(d, setOf(3), "af_heart", 1.2) != null) // other speed
        assertNull(ConvertRules.mixedVoiceWarning(d, setOf(1, 2, 3), "bm_george", 1.0))   // nothing kept
        assertNull(ConvertRules.mixedVoiceWarning(detail(), setOf(1), "bm_george", 1.0))  // no book yet
    }

    @Test
    fun voicesByLanguage() {
        val langs = listOf(VoiceLanguage("en", listOf("af_heart", "bm_george"), "af_heart"),
            VoiceLanguage("zh", listOf("zf_xiaoxiao", "zm_yunxi"), "zf_xiaoxiao"))
        assertEquals("zh", ConvertRules.languageOf(langs, "zm_yunxi"))
        assertNull(ConvertRules.languageOf(langs, "zf_001"))                          // a voice the PC no longer offers
        assertEquals("zm_yunxi", ConvertRules.voiceFor(langs, "zm_yunxi", "zh"))      // speaks it: kept
        assertEquals("zf_xiaoxiao", ConvertRules.voiceFor(langs, "bm_george", "zh"))  // English voice, Chinese book
        assertEquals("af_heart", ConvertRules.voiceFor(langs, "zf_001", "en"))
        assertEquals("zf_xiaoxiao", ConvertRules.startVoice(langs, "zh"))
        assertEquals("af_heart", ConvertRules.startVoice(langs, "en"))
        assertEquals("af_heart", ConvertRules.voiceFor(emptyList(), "af_heart", "zh"))  // no list yet: unchanged
    }

    @Test
    fun voiceNames() {
        val words = mapOf("label" to "%1\$s · %2\$s (%3\$s)", "label_plain" to "%1\$s (%2\$s)", "join" to ", ",
            "us_female" to "American woman", "gb_male" to "British man", "female" to "woman",
            "numbered_male" to "Man %1\$s", "low" to "deep", "high" to "bright", "slow" to "calm", "fast" to "lively")
        val word = { key: String -> words.getValue(key) }
        assertEquals("Nicole · American woman, deep, calm (af_nicole)", ConvertRules.voiceLabel(
            VoiceDetail("af_nicole", "female", "us", "Nicole", null, listOf("low", "slow")), word))
        assertEquals("Lewis · British man (bm_lewis)",
            ConvertRules.voiceLabel(VoiceDetail("bm_lewis", "male", "gb", "Lewis"), word))
        assertEquals("Xiaoxiao · woman, bright (zf_xiaoxiao)",
            ConvertRules.voiceLabel(VoiceDetail("zf_xiaoxiao", "female", null, "Xiaoxiao", null, listOf("high")), word))
        // a numbered voice: its name says the gender; with no traits, no description
        assertEquals("Man 025 · deep, lively (zm_025)",
            ConvertRules.voiceLabel(VoiceDetail("zm_025", "male", null, null, 25, listOf("low", "fast")), word))
        assertEquals("Man 009 (zm_009)", ConvertRules.voiceLabel(VoiceDetail("zm_009", "male", null, null, 9), word))
    }

    @Test
    fun files() {
        listOf("a.epub", "B.PDF", "notes.txt", "x.std.epub").forEach { assertTrue(it, ConvertRules.isUploadable(it)) }
        listOf("a.mobi", "a.epub.zip", "pdf", "a.docx").forEach { assertFalse(it, ConvertRules.isUploadable(it)) }
        assertTrue(ConvertRules.canBeCleaned("x.std.epub") && !ConvertRules.canBeCleaned("x.pdf"))
        assertTrue(ConvertRules.isNotCleaned("Not a cleaned book (.std.epub): clean it on the Clean page first."))
        assertFalse(ConvertRules.isNotCleaned(null))
    }
}
