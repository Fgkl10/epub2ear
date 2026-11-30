package app.ebookaudio

import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.api.JSON
import app.ebookaudio.download.DownloadQueue
import app.ebookaudio.download.Failure
import app.ebookaudio.download.QueueRunner
import app.ebookaudio.download.QueueRunner.Result
import app.ebookaudio.library.LocalLibrary
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import okhttp3.mockwebserver.SocketPolicy
import okio.Buffer
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.TimeUnit

/** AND-18:working through the download list: order, failures, stopping, partial files, deleting (A-027). */
class QueueRunnerTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private val server = MockWebServer()
    private val requests = CopyOnWriteArrayList<RecordedRequest>()
    private val token = "AbC-123_xyzAbC-123_xyzAbC-123_xy"

    /** Chapter number → version on the PC, the same for every book. */
    @Volatile private var chapters = mapOf(1 to 1L, 2 to 1L, 3 to 1L)
    @Volatile private var stalled: String? = null // "book/file" or "book/": sent slowly, for over a minute
    @Volatile private var cutOff: String? = null
    @Volatile private var missing: String? = null
    @Volatile private var refuse = false // breaks off every request with no answer
    private lateinit var library: LocalLibrary
    private lateinit var queue: DownloadQueue
    private lateinit var runner: QueueRunner
    private lateinit var api: ApiClient

    private fun name(number: Int) = "ch%03d.m4a".format(number - 1)
    private fun audio(number: Int, version: Long) =
        ByteArray(300_000) { ((it % 251) xor (number * 16 + version.toInt())).toByte() }

    private fun book(id: String) = Book(id = id, title = id, chapters = chapters.map { (number, version) ->
        BookChapter(index = number - 1, number = number, title = "Chapter $number", audio = name(number),
            sizeBytes = 300_000, updatedMs = version)
    })

    private fun add(id: String, vararg numbers: Int) =
        queue.add(book(id), book(id).chapters.filter { it.number in numbers })

    private fun file(id: String, name: String) = File(library.dir(id), name)
    private fun part(id: String, number: Int) = file(id, name(number) + ".part")
    private fun paths() = requests.map { it.path!!.removePrefix("/api/v1/books/") }

    private suspend fun until(what: String, condition: () -> Boolean) {
        try {
            withTimeout(10_000) { while (!condition()) delay(10) }
        } catch (e: kotlinx.coroutines.TimeoutCancellationException) {
            throw AssertionError("Timed out: $what", e)
        }
    }

    @Before
    fun start() {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                requests += request
                if (refuse) return MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST)
                if (request.getHeader("Authorization") != "Bearer $token") return MockResponse().setResponseCode(401)
                val path = request.path!!.removePrefix("/api/v1/books/")
                val id = path.substringBefore('/')
                if ('/' !in path) return MockResponse().setBody(JSON.encodeToString(Book.serializer(), book(id)))
                val number = chapters.keys.first { path.endsWith(name(it)) }
                val key = "$id/${name(number)}"
                if (key == missing) return MockResponse().setResponseCode(404).setBody("""{"detail": "No such file"}""")
                val bytes = audio(number, chapters.getValue(number))
                val from = request.getHeader("Range")?.removePrefix("bytes=")?.removeSuffix("-")?.toInt() ?: 0
                val response = MockResponse().setBody(Buffer().write(bytes, from, bytes.size - from))
                if (from > 0) {
                    response.setResponseCode(206)
                        .setHeader("Content-Range", "bytes $from-${bytes.size - 1}/${bytes.size}")
                }
                if (stalled?.let { key.startsWith(it) } == true) response.throttleBody(100_000, 60, TimeUnit.SECONDS)
                if (key == cutOff) response.setSocketPolicy(SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY)
                return response
            }
        }
        server.start()
        library = LocalLibrary(File(tmp.root, "books"))
        queue = DownloadQueue(File(tmp.root, "downloads.json"))
        runner = QueueRunner(queue, library)
        api = client(token)
    }

    private fun client(token: String) =
        ApiClient(server.url("/").toString().trimEnd('/'), token, OkHttpClient())

    @After
    fun stop() {
        runCatching { server.shutdown() } // a stalled response may still be open
    }

    @Test
    fun downloadsInOrderWithOneManifestPerBookInARow() = runBlocking {
        add("book-a", 1, 2)
        add("book-b", 1)
        assertEquals(Result.DONE, runner.run(api))
        assertEquals(listOf("book-a", "book-a/files/ch000.m4a", "book-a/files/ch001.m4a", "book-b",
            "book-b/files/ch000.m4a"), paths())
        assertEquals(listOf(1, 2), library.book("book-a")!!.chapters.map { it.number })
        assertEquals(listOf(1), library.book("book-b")!!.chapters.map { it.number })
        assertTrue(queue.items.value.isEmpty())
        assertNull(runner.active.value)
        assertTrue(tmp.root.walk().none { it.name.contains(".part") || it.name.endsWith(".tmp") })
    }

    @Test
    fun chaptersAddedDuringTheRunAreDownloadedAndANewVersionFetchesTheManifestAgain() = runBlocking {
        add("book-a", 1)
        var once = true
        assertEquals(Result.DONE, runner.run(api) {
            if (once) {
                once = false
                chapters = mapOf(1 to 1L, 2 to 2L)
                // the manifest is read after this, so it already has the change; then change it once more
                add("book-a", 2)
            } else if (it.item.number == 2 && chapters.getValue(2) == 2L) {
                chapters = mapOf(1 to 1L, 2 to 3L)
                add("book-a", 2)
            }
        })
        assertEquals(3L, library.book("book-a")!!.chapters.single { it.number == 2 }.updatedMs)
        assertArrayEquals(audio(2, 3), file("book-a", name(2)).readBytes())
        assertEquals(2, paths().count { it == "book-a" })
        assertTrue(queue.items.value.isEmpty())
    }

    @Test
    fun oneBadChapterDoesNotStopTheOthers() = runBlocking {
        missing = "book-a/ch000.m4a"
        add("book-a", 1, 2, 3)
        chapters = mapOf(1 to 1L, 3 to 1L) // chapter 2 left the PC after it was queued
        assertEquals(Result.DONE, runner.run(api))
        assertEquals(listOf(1 to Failure.SERVER, 2 to Failure.GONE), queue.items.value.map { it.number to it.failure })
        assertEquals("No such file", queue.items.value[0].detail)
        assertEquals(listOf(3), library.book("book-a")!!.chapters.map { it.number })
    }

    @Test
    fun aCutOffResumesAndTheFifthFailureFailsAllWaiting() = runBlocking {
        cutOff = "book-a/ch000.m4a"
        add("book-a", 1, 2)
        assertEquals(Result.RETRY, runner.run(api))
        assertTrue(part("book-a", 1).length() > 0)
        cutOff = null
        requests.clear()
        assertEquals(Result.DONE, runner.run(api))
        assertTrue(requests.first { it.path!!.endsWith("ch000.m4a") }.getHeader("Range")!!.startsWith("bytes="))
        assertArrayEquals(audio(1, 1), file("book-a", name(1)).readBytes())

        add("book-b", 1, 2)
        server.shutdown()
        repeat(4) { assertEquals(Result.RETRY, runner.run(api)) }
        assertEquals(Result.DONE, runner.run(api))
        assertEquals(listOf(Failure.UNREACHABLE, Failure.UNREACHABLE), queue.items.value.map { it.failure })
    }

    @Test
    fun cutOffsThatDownloadMoreEachTimeNeverFailTheChapter() = runBlocking {
        cutOff = "book-a/ch000.m4a"
        add("book-a", 1, 2)
        var size = 0L
        repeat(QueueRunner.MAX_ATTEMPTS + 1) {
            assertEquals(Result.RETRY, runner.run(api))
            assertTrue(part("book-a", 1).length() > size)
            size = part("book-a", 1).length()
            assertEquals(0, queue.next()!!.attempts)
        }
        cutOff = null
        assertEquals(Result.DONE, runner.run(api))
        assertArrayEquals(audio(1, 1), file("book-a", name(1)).readBytes())
        assertTrue(queue.items.value.isEmpty())
    }

    @Test
    fun onlyFailuresInARowWithNothingNewStopTheList() = runBlocking {
        add("book-a", 1, 2)
        refuse = true
        repeat(4) { assertEquals(Result.RETRY, runner.run(api)) }
        assertEquals(4, queue.next()!!.attempts)

        refuse = false
        cutOff = "book-a/ch000.m4a"
        assertEquals(Result.RETRY, runner.run(api)) // would be the fifth, but it downloaded something
        assertEquals(0, queue.next()!!.attempts)

        refuse = true
        repeat(4) { assertEquals(Result.RETRY, runner.run(api)) }
        assertEquals(Result.DONE, runner.run(api))
        assertTrue(queue.items.value.all { it.failure == Failure.UNREACHABLE })
        assertTrue(part("book-a", 1).length() > 0) // kept for Retry
    }

    @Test
    fun notPairedFailsAllWaiting() = runBlocking {
        add("book-a", 1, 2)
        assertEquals(Result.DONE, runner.run(client("wrong")))
        assertTrue(queue.items.value.all { it.failure == Failure.NOT_PAIRED })
        assertEquals(1, requests.size)
        queue.retry()
        assertEquals(Result.DONE, runner.run(null))
        assertTrue(queue.items.value.all { it.failure == Failure.NOT_PAIRED })
    }

    @Test
    fun removingAStalledChapterStopsItAtOnceAndTheNextOneDownloads() = runBlocking {
        stalled = "book-a/ch000.m4a"
        add("book-a", 1, 2)
        val run = async(Dispatchers.IO) { runner.run(api) }
        until("the stalled chapter started") { part("book-a", 1).length() > 0 }
        val removed = queue.remove { it.number == 1 }
        withTimeout(10_000) {
            runner.discard(removed)
            assertEquals(Result.DONE, run.await())
        }
        assertFalse(part("book-a", 1).exists())
        assertFalse(file("book-a", name(1) + ".part-version").exists())
        assertEquals(listOf(2), library.book("book-a")!!.chapters.map { it.number })
        assertTrue(queue.items.value.isEmpty())
    }

    @Test
    fun aRemovedChaptersPartIsDeletedWhileTheNextChapterIsStillDownloading() = runBlocking {
        stalled = "book-a/" // every chapter of the book
        add("book-a", 1, 2)
        val run = async(Dispatchers.IO) { runner.run(api) }
        until("the first chapter started") { part("book-a", 1).length() > 0 }
        queue.remove { it.number == 1 } // and no discard(): it can come after the next chapter has the lock
        until("the next chapter started") { part("book-a", 2).length() > 0 }
        assertFalse(part("book-a", 1).exists())
        assertFalse(file("book-a", name(1) + ".part-version").exists())
        assertEquals(1, paths().count { it == "book-a" }) // the next chapter doesn't wait for the manifest again
        withTimeout(10_000) { run.cancelAndJoin() }
    }

    @Test
    fun deletingABookDoesNotWaitForAnotherBooksChapterWhichThenContinues() = runBlocking {
        add("book-a", 1)
        runner.run(api)
        stalled = "book-b/"
        add("book-b", 1)
        val run = async(Dispatchers.IO) { runner.run(api) }
        until("the other book's chapter started") { part("book-b", 1).length() > 0 }
        requests.clear()
        withTimeout(5_000) { // less than the client's read timeout (10 s), which would also end the wait
            runner.whenIdle {
                stalled = null
                library.delete("book-a")
            }
        }
        assertFalse(library.dir("book-a").exists())
        withTimeout(10_000) { assertEquals(Result.DONE, run.await()) }
        assertTrue(requests.last().getHeader("Range")!!.startsWith("bytes="))
        assertArrayEquals(audio(1, 1), file("book-b", name(1)).readBytes())
        assertTrue(queue.items.value.isEmpty())
    }

    @Test
    fun removedAndAddedAgainAtOnceDownloads() = runBlocking {
        stalled = "book-a/ch000.m4a"
        add("book-a", 1)
        val run = async(Dispatchers.IO) { runner.run(api) }
        until("the stalled chapter started") { part("book-a", 1).length() > 0 }
        stalled = null
        val removed = queue.remove { true }
        add("book-a", 1)
        withTimeout(10_000) {
            runner.discard(removed)
            assertEquals(Result.DONE, run.await())
            // The run may have ended between the remove and the add. Every add is followed by another job
            // (Downloads.resume), which finds the chapter, or nothing left to do.
            assertEquals(Result.DONE, runner.run(api))
        }
        assertEquals(emptyList<Any>(), queue.items.value)
        assertArrayEquals(audio(1, 1), file("book-a", name(1)).readBytes())
    }

    @Test
    fun aStoppedWorkerKeepsThePartAndTheItemAndTheNextOneContinues() = runBlocking {
        stalled = "book-a/ch000.m4a"
        add("book-a", 1)
        val run = async(Dispatchers.IO) { runner.run(api) }
        until("the stalled chapter started") { part("book-a", 1).length() > 0 }
        withTimeout(10_000) { run.cancelAndJoin() }
        assertTrue(part("book-a", 1).length() > 0)
        assertEquals(0, queue.next()!!.attempts) // not a failure
        assertNull(runner.active.value)

        stalled = null
        requests.clear()
        assertEquals(Result.DONE, runner.run(api))
        assertTrue(requests.last().getHeader("Range")!!.startsWith("bytes="))
        assertArrayEquals(audio(1, 1), file("book-a", name(1)).readBytes())
    }

    @Test
    fun aPartOfAnotherOrUnknownVersionIsNeverContinued() = runBlocking {
        cutOff = "book-a/ch000.m4a"
        add("book-a", 1)
        assertEquals(Result.RETRY, runner.run(api))
        assertTrue(part("book-a", 1).length() > 0)

        cutOff = null
        chapters = mapOf(1 to 2L, 2 to 1L) // converted again on the PC
        part("book-a", 2).writeBytes(ByteArray(1_000)) // as left by an app from before A-027
        add("book-a", 2)
        requests.clear()
        assertEquals(Result.DONE, runner.run(api))
        assertTrue(requests.all { it.getHeader("Range") == null })
        assertArrayEquals(audio(1, 2), file("book-a", name(1)).readBytes())
        assertArrayEquals(audio(2, 1), file("book-a", name(2)).readBytes())
    }

    @Test
    fun aBookDeletedDuringItsDownloadStaysDeleted() = runBlocking {
        add("book-a", 1)
        runner.run(api)
        stalled = "book-a/ch001.m4a"
        add("book-a", 2)
        add("book-b", 1)
        val run = async(Dispatchers.IO) { runner.run(api) }
        until("the stalled chapter started") { part("book-a", 2).length() > 0 }
        withTimeout(10_000) {
            queue.remove { it.bookId == "book-a" }
            runner.whenIdle { library.delete("book-a") }
            assertEquals(Result.DONE, run.await())
        }
        assertFalse(library.dir("book-a").exists())
        assertEquals(listOf("book-b"), library.books().map { it.id })
    }
}
