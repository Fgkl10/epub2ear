package app.ebookaudio

import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftActions
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.DraftStatus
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

/** AND-07: what the Convert tab works out on the phone (A-011, A-028). The PC's rules are tested in test_rules.py. */
class ConvertRulesTest {
    private fun report(n: Int) = Report(chapterPairs = (1..n).map { JsonArray(listOf(JsonPrimitive("Ch $it"), JsonPrimitive(100))) })

    private fun actions(approve: Boolean) = DraftActions(convert = false, approve = approve, cancel = false,
        review = approve, listen = false, discard = approve)

    private fun detail(
        status: DraftStatus = DraftStatus.REVIEW, chapters: Int = 4, converted: List<Int> = emptyList(),
        bookVoice: String? = null, bookSpeed: Double? = null, approve: Boolean = true,
    ) = DraftDetail(id = "d", status = status, actions = actions(approve), defaultChapters = emptyList(),
        report = report(chapters), converted = converted, bookVoice = bookVoice, bookSpeed = bookSpeed)

    @Test
    fun statusLabels() {
        fun label(status: DraftStatus, chapters: Int = 0, converted: List<Int> = emptyList()) =
            ConvertRules.statusLabel(Draft("d", status = status, actions = actions(true), defaultChapters = emptyList(),
                chapters = chapters, converted = converted))
        assertEquals(StatusLabel(DraftStatus.REVIEW), label(DraftStatus.REVIEW))
        // "converted 2 of 5" alone
        assertEquals(StatusLabel(null, 2, 5), label(DraftStatus.DONE, 5, listOf(1, 2)))
        assertEquals(StatusLabel(DraftStatus.DONE), label(DraftStatus.DONE, 2, listOf(1, 2)))
        // "converting · converted 1 of 3"
        assertEquals(StatusLabel(DraftStatus.CONVERTING, 1, 3), label(DraftStatus.CONVERTING, 3, listOf(1)))
    }

    @Test
    fun newOnly() {
        assertEquals(setOf(3, 4), ConvertRules.newOnly(detail(converted = listOf(1, 2))))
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
        fun book(lang: String, startVoice: String? = null) = DraftDetail(id = "d", actions = actions(true),
            defaultChapters = emptyList(), report = Report(language = lang), startVoice = startVoice)
        // the voice last picked for the book's language, not the app's or the upload's
        assertEquals("zm_yunxi", ConvertRules.startVoiceFor(book("zh"), langs, saved))
        assertEquals("bm_george", ConvertRules.startVoiceFor(book("en"), langs, saved))
        assertEquals("af_heart", ConvertRules.startVoiceFor(book("en"), langs, emptyMap()))
        // chapters added to a library book: the voice the PC gives
        assertEquals("af_heart", ConvertRules.startVoiceFor(book("en", "af_heart"), langs, saved))
    }

    @Test
    fun approve() {
        val d = detail()
        assertEquals(ApproveLabel.All, ConvertRules.approveLabel(d, setOf(1, 2, 3, 4)))
        assertEquals(ApproveLabel.AllAgain,
            ConvertRules.approveLabel(detail(status = DraftStatus.DONE), setOf(1, 2, 3, 4)))
        assertEquals(ApproveLabel.Some(1), ConvertRules.approveLabel(d, setOf(2)))
        assertEquals(ApproveLabel.Some(2), ConvertRules.approveLabel(d, setOf(2, 4)))
        assertFalse(ConvertRules.canApprove(d, emptySet()))
        assertFalse(ConvertRules.canApprove(detail(approve = false), setOf(1))) // the PC says no
        assertTrue(ConvertRules.canApprove(d, setOf(1)))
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
        listOf("a.epub", "B.PDF", "notes.txt", "x.std.epub", "a.mobi", "A.MOBI", "a.azw3", "a.AZW3")
            .forEach { assertTrue(it, ConvertRules.isUploadable(it)) }
        listOf("a.azw", "a.kfx", "a.mobi.zip", "a.epub.zip", "pdf", "a.docx")
            .forEach { assertFalse(it, ConvertRules.isUploadable(it)) }
        assertTrue(ConvertRules.canBeCleaned("x.std.epub"))
        listOf("x.pdf", "x.azw3", "x.mobi").forEach { assertFalse(it, ConvertRules.canBeCleaned(it)) }
    }
}
