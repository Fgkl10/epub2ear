package app.ebookaudio

import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.download.DownloadQueue
import app.ebookaudio.download.Failure
import app.ebookaudio.download.addable
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/** AND-17:the saved download list (A-027). */
class DownloadQueueTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private lateinit var file: File
    private lateinit var queue: DownloadQueue
    private val a = Book(id = "book-a", title = "A")
    private val b = Book(id = "book-b", title = "B")

    private fun chapter(number: Int, updated: Long = 1) = BookChapter(number = number, title = "Chapter $number",
        audio = "ch%03d.m4a".format(number - 1), sizeBytes = 10, updatedMs = updated)

    private fun list() = queue.items.value.map { it.bookId to it.number }

    @Before
    fun start() {
        file = File(tmp.root, "files/downloads.json")
        queue = DownloadQueue(file)
    }

    @Test
    fun keepsTheOrderAndEachChapterOnce() {
        assertEquals(2, queue.add(a, listOf(chapter(2), chapter(1))).size)
        queue.add(b, listOf(chapter(1)))
        assertEquals(listOf(3), queue.add(a, listOf(chapter(1), chapter(3))).map { it.number })
        assertEquals(listOf("book-a" to 2, "book-a" to 1, "book-b" to 1, "book-a" to 3), list())
        assertEquals("book-a" to 2, queue.next()!!.let { it.bookId to it.number })
        assertEquals(listOf(4), queue.items.value.addable("book-a", listOf(chapter(1), chapter(4))).map { it.number })
    }

    @Test
    fun aFailedChapterIsSkippedUntilItIsRetriedOrAddedAgain() {
        queue.add(a, listOf(chapter(1), chapter(2)))
        val first = queue.next()!!
        assertEquals(1, queue.countAttempt(first.id))
        assertEquals(2, queue.countAttempt(first.id))
        assertEquals(0, queue.countAttempt(first.id, downloadedMore = true))
        assertEquals(1, queue.countAttempt(first.id))
        queue.fail(Failure.SERVER, "broken") { it.id == first.id }
        assertEquals(2, queue.next()!!.number)
        assertEquals(listOf(1), queue.items.value.addable("book-a", listOf(chapter(1), chapter(2))).map { it.number })

        queue.retry { it.id == first.id }
        val retried = queue.next()!!
        assertEquals(1, retried.number)
        assertNotEquals(first.id, retried.id)
        assertEquals(0, retried.attempts)
        assertNull(retried.detail)

        queue.fail(Failure.UNREACHABLE)
        assertNull(queue.next())
        assertEquals(1, queue.add(a, listOf(chapter(2))).size)
        assertEquals(2, queue.next()!!.number)
    }

    @Test
    fun aNewVersionQueuedDuringTheDownloadIsKept() {
        queue.add(a, listOf(chapter(1, updated = 1)))
        val downloading = queue.next()!!
        assertTrue(queue.add(a, listOf(chapter(1, updated = 2))).isEmpty())
        assertEquals(downloading.id, queue.next()!!.id)
        queue.done(downloading)
        assertEquals(2L, queue.next()!!.updatedMs)
        queue.done(queue.next()!!)
        assertTrue(queue.items.value.isEmpty())
    }

    @Test
    fun removedAndAddedAgainIsANewItem() {
        queue.add(a, listOf(chapter(1)))
        val old = queue.next()!!
        assertEquals(listOf(old), queue.remove { it.bookId == "book-a" })
        assertNull(queue.countAttempt(old.id))
        queue.add(a, listOf(chapter(1)))
        assertNotEquals(old.id, queue.next()!!.id)
        queue.done(old) // late: not the new item
        assertEquals(1, queue.items.value.size)
    }

    @Test
    fun survivesARestartAndAnUnreadableFile() {
        queue.add(a, listOf(chapter(1), chapter(2)))
        queue.fail(Failure.GONE, "x") { it.number == 1 }
        assertEquals(queue.items.value, DownloadQueue(file).items.value)
        assertFalse(File(file.path + ".tmp").exists())

        file.writeText("[{\"id\":")
        val empty = DownloadQueue(file)
        assertTrue(empty.items.value.isEmpty())
        empty.add(b, listOf(chapter(1)))
        assertEquals(1, DownloadQueue(file).items.value.size)
    }
}
