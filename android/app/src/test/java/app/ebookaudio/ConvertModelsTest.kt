package app.ebookaudio

import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftChapter
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.DraftStage
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.JSON
import app.ebookaudio.api.Job
import app.ebookaudio.api.JobStatus
import app.ebookaudio.api.Report
import app.ebookaudio.api.SampleCount
import app.ebookaudio.api.StartVoice
import app.ebookaudio.api.TtsSettings
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** AND-06: the Convert tab reads what the PC sends (fixtures from tests/test_android_contract.py, AND-01). */
class ConvertModelsTest {
    private fun fixture(name: String): String = javaClass.classLoader!!.getResource("api/$name")!!.readText()

    @Test
    fun drafts() {
        val drafts = JSON.decodeFromString<List<Draft>>(fixture("drafts.json"))
        assertEquals(1, drafts.size)
        with(drafts[0]) {
            assertEquals("story.txt", file)
            assertEquals(DraftStatus.DONE, status)
            assertEquals(DraftStage.CONVERTING, stage)
            assertTrue(actions.approve && actions.review && actions.listen && actions.discard)
            assertFalse(actions.convert || actions.cancel)
            assertTrue(defaultChapters.isEmpty())
            assertEquals(listOf(1, 2), converted)
            assertTrue(chapters == 2 && bookId != null && jobId != null)
        }
    }

    @Test
    fun draftDetailAndReport() {
        val d = JSON.decodeFromString<DraftDetail>(fixture("draft.json"))
        val report = d.report!!
        assertEquals(listOf("Chapter 1", "Chapter 2"), report.chapters.map { it.first })
        assertTrue(report.chapters.all { it.second > 0 })
        assertEquals("af_heart", d.bookVoice)
        assertEquals(1.0, d.bookSpeed!!, 0.0)
        assertEquals("af_heart", d.startVoice)
        assertEquals(1.0, d.startSpeed!!, 0.0)
        assertTrue(d.actions.approve && d.defaultChapters.isEmpty())
    }

    @Test
    fun valuesOfANewerPcReadAsUnknown() {
        val d = JSON.decodeFromString<Draft>(
            """{"id": "d", "status": "odd", "stage": "odd", "default_chapters": [2], "actions": {"convert": true,
               "approve": true, "cancel": false, "review": true, "listen": false, "discard": true, "more": true}}""")
        assertTrue(d.status == DraftStatus.UNKNOWN && d.stage == DraftStage.UNKNOWN && d.actions.convert)
        assertEquals(listOf(2), d.defaultChapters)
        val j = JSON.decodeFromString<Job>(
            """{"id": "j", "status": "odd", "visible": true, "actions": {"cancel": false}}""")
        assertEquals(JobStatus.UNKNOWN, j.status)
    }

    @Test
    fun reportPairs() { // the fixture's story removes nothing: check the pair decoding by hand
        val r = JSON.decodeFromString<Report>(
            """{"chapters": [["One", 12], ["Two", 3400]], "removed": [["page number", "17"], ["blank", ""]],
               "checks": ["Look at chapter 2"]}""")
        assertEquals(listOf("One" to 12, "Two" to 3400), r.chapters)
        assertEquals(listOf("page number: 17", "blank: "), r.removed)
        assertEquals(listOf("Look at chapter 2"), r.checks)
    }

    @Test
    fun chapterAndJobs() {
        val ch = JSON.decodeFromString<DraftChapter>(fixture("draft_chapter.json"))
        assertEquals(0, ch.index)
        assertTrue(ch.paragraphs.isNotEmpty())
        val jobs = JSON.decodeFromString<List<Job>>(fixture("jobs.json"))
        with(jobs.single()) {
            assertEquals(JobStatus.DONE, status)
            assertTrue(visible && !actions.cancel)
            assertEquals(done, total)
            assertTrue(draftId != null && bookId != null)
        }
    }

    @Test // AND-16: the PC's speech engine and saved samples, for Settings (A-025)
    fun pcSettings() {
        val t = JSON.decodeFromString<TtsSettings>(fixture("settings_tts.json"))
        assertEquals("kokoro", t.backend)
        assertNull(t.fixedBy)
        val azure = t.backends.single { it.id == "azure" }
        assertFalse(azure.available)
        assertTrue(azure.reason!!.isNotBlank())
        assertEquals("engine.azure.note", azure.noteKey)
        assertTrue(t.backends.single { it.id == "kokoro" }.available)
        assertEquals(SampleCount(0, 0), JSON.decodeFromString<SampleCount>(fixture("voice_samples.json")))
        assertEquals(StartVoice("zh", "zm_yunxi"), JSON.decodeFromString<StartVoice>(fixture("voice_start.json"))) // A-037
        // a start that fixed the engine
        assertEquals("--tts", JSON.decodeFromString<TtsSettings>("""{"backend": "piper", "fixed_by": "--tts"}""").fixedBy)
    }
}
