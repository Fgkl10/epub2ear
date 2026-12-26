package app.ebookaudio

import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.ApiError
import app.ebookaudio.api.BadAnswer
import app.ebookaudio.api.ErrorCodes
import app.ebookaudio.api.NotPaired
import app.ebookaudio.api.ServerTooOld
import app.ebookaudio.api.StartVoice
import app.ebookaudio.api.UploadFile
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** AND-08: the Convert tab's requests: multipart uploads, the approve body, cancel/discard/delete and errors. */
class ApiClientTest {
    private val server = MockWebServer()
    private val token = "AbC-123_xyzAbC-123_xyzAbC-123_xy"
    private lateinit var api: ApiClient

    @Before
    fun start() {
        server.start()
        api = ApiClient(server.url("/").toString().trimEnd('/'), token, OkHttpClient())
    }

    @After
    fun stop() = server.shutdown()

    private fun ok(body: String) = server.enqueue(MockResponse().setBody(body))

    @Test
    fun uploadStreamsTheFileWithItsFields() = runBlocking {
        val bytes = ByteArray(200_000) { (it % 97).toByte() }
        ok("""{"draft_id": "d1"}""")
        val progress = mutableListOf<Long>()
        val created = api.upload(UploadFile("My Book.epub", bytes.size.toLong()) { bytes.inputStream() },
            "bm_george", 1.25, auto = true, ocr = "never", ocrLang = "zh") { progress += it }
        assertEquals("d1", created.draftId)
        val r = server.takeRequest()
        assertEquals("POST", r.method)
        assertEquals("/api/v1/drafts", r.path)
        assertEquals("Bearer $token", r.getHeader("Authorization"))
        val body = r.body.readByteArray()
        val text = String(body, Charsets.ISO_8859_1)
        listOf("name=\"voice\"", "bm_george", "name=\"speed\"", "1.25", "name=\"auto\"", "true",
            "name=\"ocr\"", "never", "name=\"ocr_lang\"", "zh", "filename=\"My Book.epub\"")
            .forEach { assertTrue(it, it in text) }
        // the file's bytes arrive unchanged
        val start = text.indexOf("\r\n\r\n", text.indexOf("filename=")) + 4
        assertTrue(bytes.contentEquals(body.copyOfRange(start, start + bytes.size)))
        assertEquals(bytes.size.toLong(), progress.last())
    }

    @Test
    fun uploadRetriesWhenThePooledConnectionWasClosed() = runBlocking {
        // The server closes the connection after answering (as uvicorn does with idle keep-alive connections); the
        // next upload first tries that pooled connection and must be sent again on a fresh one (seen on the phone:
        // "unexpected end of stream" after the "Clean it now?" dialog).
        server.enqueue(MockResponse().setResponseCode(400).setBody("""{"detail": "Not a cleaned book (.std.epub)"}""")
            .setSocketPolicy(okhttp3.mockwebserver.SocketPolicy.DISCONNECT_AT_END))
        ok("""{"draft_id": "d3"}""")
        val file = UploadFile("novel.epub", 5) { "hello".byteInputStream() }
        try {
            api.uploadCleaned(file, "af_heart", 1.0); throw AssertionError("expected 400")
        } catch (e: ApiError) {
            assertEquals(400, e.code)
        }
        assertEquals("d3", api.upload(file, "af_heart", 1.0, auto = false, ocr = "auto").draftId)
        server.takeRequest()
        val second = server.takeRequest()
        assertEquals("/api/v1/drafts", second.path)
        assertTrue("hello" in second.body.readUtf8())
    }

    @Test
    fun cleanedUploadGoesToItsOwnRoute() = runBlocking {
        ok("""{"draft_id": "d2", "job_id": "j2"}""")
        val created = api.uploadCleaned(UploadFile("b.std.epub", 3) { "abc".byteInputStream() }, "af_heart", 1.0)
        assertEquals("j2", created.jobId)
        assertEquals("/api/v1/drafts/cleaned", server.takeRequest().path)
    }

    @Test
    fun approveSendsTheChapters() = runBlocking {
        ok("""{"job_id": "j"}""")
        api.approve("d 1", "af_heart", 0.9, listOf(2, 5))
        val r = server.takeRequest()
        assertEquals("/api/v1/drafts/d%201/approve", r.path)
        assertEquals("application/json; charset=utf-8", r.getHeader("Content-Type"))
        assertEquals("""{"voice":"af_heart","speed":0.9,"chapters":[2,5]}""", r.body.readUtf8())
    }

    @Test
    fun aPcThatIsTooOldIsNamed() = runBlocking { // AND-08d: what a PC before desktop D-057 sends (A-028)
        val draft = """{"id": "d", "file": "story.txt", "status": "review", "chapters": 2, "converted": [],
            "last_chapters": null, "voice": "af_heart", "speed": 1.0, "report": null}"""
        val job = """{"id": "j", "file": "story.txt", "voice": "af_heart", "speed": 1.0, "status": "done", "done": 3,
            "total": 3, "message": "Done", "book_id": "b", "error": null, "created": 1.0, "draft_id": "d"}"""
        ok("[$draft]"); ok(draft); ok("[$job]")
        val calls = listOf<suspend () -> Any>({ api.drafts() }, { api.draft("d") }, { api.jobs() })
        calls.forEach { call ->
            try {
                call(); throw AssertionError("expected ServerTooOld")
            } catch (_: ServerTooOld) {
            }
        }
        // the library doesn't need the new fields
        ok("""[{"id": "b", "title": "Story"}]""")
        assertEquals("Story", api.books().single().title)
    }

    @Test
    fun anAnswerThatIsntThePcsIsAnIOException() = runBlocking { // AND-08f: such as a Wi-Fi login page (A-034)
        val file = UploadFile("novel.epub", 5) { "hello".byteInputStream() }
        val calls = mapOf<String, suspend () -> Any>(
            "info" to { api.info() }, "books" to { api.books() }, "book" to { api.book("b") },
            "deleteBook" to { api.deleteBook("b") }, "drafts" to { api.drafts() }, "draft" to { api.draft("d") },
            "draftChapter" to { api.draftChapter("d", 1) }, "jobs" to { api.jobs() },
            "approve" to { api.approve("d", "af_heart", 1.0, listOf(1)) }, "cancelDraft" to { api.cancelDraft("d") },
            "discardDraft" to { api.discardDraft("d") }, "cancelJob" to { api.cancelJob("j") },
            "ttsSettings" to { api.ttsSettings() }, "setTts" to { api.setTts("piper") },
            "voiceSamples" to { api.voiceSamples() }, "deleteVoiceSamples" to { api.deleteVoiceSamples() },
            "upload" to { api.upload(file, "af_heart", 1.0, false, "auto") },
            "uploadCleaned" to { api.uploadCleaned(file, "af_heart", 1.0) },
        )
        for (body in listOf("<!doctype html><title>Sign in</title>", "", "\"hello\"")) {
            calls.forEach { (name, call) ->
                ok(body)
                try {
                    call(); throw AssertionError("$name accepted: $body")
                } catch (_: BadAnswer) {
                }
            }
        }
        // missing fields: damaged data too, except for drafts and jobs (AND-08d)
        ok("{}")
        try {
            api.info(); throw AssertionError("expected BadAnswer")
        } catch (_: BadAnswer) {
        }
    }

    @Test
    fun cancelDiscardDelete() = runBlocking {
        val job = """{"id": "j", "status": "cancelled", "visible": true, "actions": {"cancel": false}}"""
        ok(job); ok(job); ok("""{"ok": true}"""); ok("""{"ok": true}""")
        api.cancelDraft("d")
        api.cancelJob("j")
        api.discardDraft("d")
        api.deleteBook("b")
        assertEquals(listOf("POST /api/v1/drafts/d/cancel", "POST /api/v1/jobs/j/cancel",
            "DELETE /api/v1/drafts/d", "DELETE /api/v1/books/b"),
            (1..4).map { server.takeRequest().let { r -> "${r.method} ${r.path}" } })
    }

    @Test
    fun pcEngineAndSamples() = runBlocking { // AND-08c: Settings → Speech engine on the PC (A-025)
        val tts = """{"backend": "piper", "backends": [{"id": "piper", "name": "Piper"}], "fixed_by": null}"""
        ok(tts); ok(tts)
        server.enqueue(MockResponse().setResponseCode(409).setBody("""{"detail": "A conversion is running"}"""))
        ok("""{"count": 3, "bytes": 120000}"""); ok("""{"count": 0, "bytes": 0}""")
        assertEquals("piper", api.ttsSettings().backend)
        assertEquals("piper", api.setTts("piper").backend)
        try {
            api.setTts("kokoro"); throw AssertionError("expected 409")
        } catch (e: ApiError) {
            assertEquals(409, e.code)
            assertEquals("A conversion is running", e.message)
        }
        assertEquals(3, api.voiceSamples().count)
        assertEquals(0L, api.deleteVoiceSamples().bytes)
        val requests = (1..5).map { server.takeRequest() }
        assertEquals(listOf("GET /api/v1/settings/tts", "PUT /api/v1/settings/tts", "PUT /api/v1/settings/tts",
            "GET /api/v1/voices/samples", "DELETE /api/v1/voices/samples"), requests.map { "${it.method} ${it.path}" })
        assertEquals("""{"backend":"piper"}""", requests[1].body.readUtf8())
        assertEquals("application/json; charset=utf-8", requests[1].getHeader("Content-Type"))
    }

    @Test
    fun errorsCarryTheServersMessage() = runBlocking {
        server.enqueue(MockResponse().setResponseCode(409).setBody("""{"detail": "The book is being converted"}"""))
        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"detail": "Pair this device"}"""))
        try {
            api.deleteBook("b"); throw AssertionError("expected 409")
        } catch (e: ApiError) {
            assertEquals(409, e.code)
            assertEquals("The book is being converted", e.message)
            assertNull(e.errorCode) // a PC before desktop D-057
        }
        try {
            api.drafts(); throw AssertionError("expected 401")
        } catch (_: NotPaired) {
        }
    }

    @Test
    fun errorsCarryTheServersCode() = runBlocking { // AND-08e
        // the real server's answer to a book that isn't cleaned (fixture, AND-01)
        server.enqueue(MockResponse().setResponseCode(400)
            .setBody(javaClass.classLoader!!.getResource("api/error_not_cleaned.json")!!.readText()))
        // a 422: its detail is a list, and it has no code
        server.enqueue(MockResponse().setResponseCode(422).setBody("""{"detail": [{"msg": "Field required"}]}"""))
        val file = UploadFile("novel.epub", 5) { "hello".byteInputStream() }
        val errors = (1..2).map {
            try {
                api.uploadCleaned(file, "af_heart", 1.0); throw AssertionError("expected an error")
            } catch (e: ApiError) {
                e
            }
        }
        assertEquals(listOf(400, 422), errors.map { it.code })
        assertEquals(listOf(ErrorCodes.NOT_CLEANED, null), errors.map { it.errorCode })
        assertEquals("The PC answered 422", errors[1].message)
    }

    @Test
    fun startVoiceSendsTheRememberedVoices() = runBlocking {
        ok("""{"language": "zh", "voice": "zm_yunxi"}""")
        assertEquals(StartVoice("zh", "zm_yunxi"), api.startVoice("zh", listOf("bm_george", "my voice&1")))
        assertEquals("/api/v1/voices/start?lang=zh&prefer=bm_george&prefer=my%20voice%261", server.takeRequest().path)
        server.enqueue(MockResponse().setResponseCode(404).setBody("""{"detail": "Not Found"}"""))
        try {
            api.startVoice("en", emptyList()); throw AssertionError("expected ServerTooOld")
        } catch (_: ServerTooOld) { // a PC from before the route
        }
        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"detail": "No voice list"}"""))
        try {
            api.startVoice("en", emptyList()); throw AssertionError("expected 503")
        } catch (e: ApiError) {
            assertEquals(503, e.code)
        }
    }

    @Test
    fun voiceSampleIsFetchedWithTheToken() {
        val audio = ByteArray(5_000) { (it % 251).toByte() }
        server.enqueue(MockResponse().setBody(okio.Buffer().write(audio)))
        assertTrue(audio.contentEquals(api.voiceSampleBytes("zm_025")))
        val r = server.takeRequest()
        assertEquals("/api/v1/voices/zm_025/sample", r.path)
        assertEquals("Bearer $token", r.getHeader("Authorization"))
        server.enqueue(MockResponse().setResponseCode(404).setBody("""{"detail": "No such voice"}"""))
        try {
            api.voiceSampleBytes("gone"); throw AssertionError("expected 404")
        } catch (e: ApiError) {
            assertEquals(404, e.code)
        }
    }
}
