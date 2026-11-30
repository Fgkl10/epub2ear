package app.ebookaudio

import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.Book
import app.ebookaudio.api.JSON
import app.ebookaudio.download.OldDownloads
import app.ebookaudio.download.OldDownloads.Result
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test

/** AND-19: a download queued before A-027 isn't lost while the PC can't be reached. */
class OldDownloadsTest {
    private val server = MockWebServer()
    private lateinit var api: ApiClient
    private var moved: Book? = null

    @Before
    fun start() {
        server.start()
        api = ApiClient(server.url("/").toString().trimEnd('/'), "token", OkHttpClient())
    }

    @After
    fun stop() {
        runCatching { server.shutdown() } // one test has stopped it already
    }

    private fun move() = runBlocking { OldDownloads.move { moved = api.book("book-a") } }

    private fun answer(code: Int, body: String = "{}") =
        server.enqueue(MockResponse().setResponseCode(code).setBody(body))

    @Test
    fun neverGivesUpWhileThePcCannotBeReached() {
        server.shutdown()
        repeat(12) { assertEquals(Result.RETRY, move()) } // more than the old limit of 5
        assertNull(moved)
    }

    @Test
    fun movesOnceThePcAnswersAfterServerErrors() {
        repeat(7) {
            answer(503)
            assertEquals(Result.RETRY, move())
        }
        answer(200, JSON.encodeToString(Book.serializer(), Book(id = "book-a", title = "A")))
        assertEquals(Result.MOVED, move())
        assertEquals("book-a", moved!!.id)
    }

    @Test
    fun givesUpWhenRetryingCannotHelp() {
        answer(404, """{"detail": "No such book"}""")
        assertEquals(Result.GIVE_UP, move())
        answer(401)
        assertEquals(Result.GIVE_UP, move())
        answer(200, "not json")
        assertEquals(Result.GIVE_UP, move())
        assertNull(moved)
    }
}
