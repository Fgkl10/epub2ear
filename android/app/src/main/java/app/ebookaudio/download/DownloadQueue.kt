package app.ebookaudio.download

import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.api.JSON
import app.ebookaudio.library.LocalLibrary
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import java.io.File
import java.io.IOException
import java.util.UUID

/** Why a chapter wasn't downloaded. A kind, not a text, so the screen shows it in the current language (A-017). */
@Serializable
enum class Failure { NOT_PAIRED, UNREACHABLE, GONE, SERVER, BAD_DATA }

/** One chapter in the download list: waiting (or downloading) while [failure] is null. */
@Serializable
data class QueueItem(
    /** New each time the chapter is queued, so a removed and re-added chapter isn't taken for the old one. */
    val id: String,
    val bookId: String,
    val bookTitle: String,
    val number: Int,
    val title: String,
    val audio: String,
    /** With [updatedMs], the chapter's version on the PC when it was queued (D-038). */
    val sizeBytes: Long = 0,
    val updatedMs: Long = 0,
    /** Network failures in a row that downloaded nothing more of the chapter. */
    val attempts: Int = 0,
    val failure: Failure? = null,
    /** The PC's or the network's own message, if any. */
    val detail: String? = null,
) {
    val waiting: Boolean get() = failure == null

    fun isFor(bookId: String, number: Int) = this.bookId == bookId && this.number == number
    fun sameVersion(sizeBytes: Long, updatedMs: Long) = this.sizeBytes == sizeBytes && this.updatedMs == updatedMs
}

/** Those of [chapters] that aren't already waiting or downloading. Failed ones can be added again. */
fun List<QueueItem>.addable(bookId: String, chapters: List<BookChapter>): List<BookChapter> {
    val queued = filter { it.bookId == bookId && it.waiting }.map { it.number }.toSet()
    return chapters.filter { it.number !in queued }
}

/**
 * The download list (A-027): chapters of any books, in the order they were added, kept in [file] so it survives the
 * app. Each chapter is in it once; a downloaded one leaves it. Safe to call from any thread.
 */
class DownloadQueue(private val file: File) {
    private val serializer = ListSerializer(QueueItem.serializer())
    private val state = MutableStateFlow(load())
    val items: StateFlow<List<QueueItem>> = state.asStateFlow()

    /** Queues [chapters]. A failed one waits again; a waiting one only gets its new version. Returns the new ones. */
    fun add(book: Book, chapters: List<BookChapter>): List<BookChapter> {
        val added = mutableListOf<BookChapter>()
        change { old ->
            val list = old.toMutableList()
            for (c in chapters) {
                val at = list.indexOfFirst { it.isFor(book.id, c.number) }
                val current = list.getOrNull(at)
                val fresh = QueueItem(newId(), book.id, book.title, c.number, c.title, c.audio, c.sizeBytes, c.updatedMs)
                when {
                    current == null -> list += fresh
                    current.waiting -> list[at] = fresh.copy(id = current.id, attempts = current.attempts)
                    else -> list[at] = fresh
                }
                if (current == null || !current.waiting) added += c
            }
            list
        }
        return added
    }

    fun next(): QueueItem? = state.value.firstOrNull { it.waiting }

    /** Removes the items [which] picks, and returns them. */
    fun remove(which: (QueueItem) -> Boolean): List<QueueItem> {
        var removed = emptyList<QueueItem>()
        change { old -> old.partition(which).let { (out, kept) -> removed = out; kept } }
        return removed
    }

    /** [item] was downloaded. If a newer version was queued meanwhile, it stays and is downloaded again. */
    fun done(item: QueueItem) {
        remove { it.id == item.id && it.sameVersion(item.sizeBytes, item.updatedMs) }
    }

    /** Failed items [which] picks wait again, in their place. */
    fun retry(which: (QueueItem) -> Boolean = { true }) = change { old ->
        old.map { if (!it.waiting && which(it)) it.copy(id = newId(), attempts = 0, failure = null, detail = null) else it }
    }

    /** Waiting items [which] picks fail. */
    fun fail(failure: Failure, detail: String? = null, which: (QueueItem) -> Boolean = { true }) = change { old ->
        old.map { if (it.waiting && which(it)) it.copy(failure = failure, detail = detail) else it }
    }

    /**
     * Counts a network failure, or starts again from 0 when the try [downloadedMore] of the chapter. Returns the
     * failures in a row with nothing new, or null when the item was removed meanwhile.
     */
    fun countAttempt(id: String, downloadedMore: Boolean = false): Int? {
        var attempts: Int? = null
        change { old ->
            old.map { item ->
                if (item.id != id) item
                else item.copy(attempts = if (downloadedMore) 0 else item.attempts + 1).also { attempts = it.attempts }
            }
        }
        return attempts
    }

    @Synchronized
    private fun change(block: (List<QueueItem>) -> List<QueueItem>) {
        val new = block(state.value)
        if (new == state.value) return
        state.value = new
        try {
            file.absoluteFile.parentFile?.mkdirs()
            val tmp = File(file.path + ".tmp")
            tmp.writeText(JSON.encodeToString(serializer, new))
            LocalLibrary.moveInto(tmp, file)
        } catch (_: IOException) {
            // storage full: the list still works until the app is closed, and the next change saves it again
        }
    }

    private fun load(): List<QueueItem> =
        runCatching { JSON.decodeFromString(serializer, file.readText()) }.getOrDefault(emptyList())

    private fun newId() = UUID.randomUUID().toString()
}
