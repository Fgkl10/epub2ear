package app.ebookaudio.download

import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.ApiError
import app.ebookaudio.api.Book
import app.ebookaudio.api.NotPaired
import app.ebookaudio.library.LocalLibrary
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.IOException

/** The chapter being downloaded now. Kept in memory only. */
data class ActiveDownload(val item: QueueItem, val doneBytes: Long, val totalBytes: Long)

/**
 * Downloads the queue one chapter at a time (A-027). Never two at once: [Downloader] reads and rewrites a book's
 * book.json, so parallel downloads of one book would lose chapters. [lock] also covers a stopped worker that is still
 * ending while the next one starts, and deleting files.
 */
class QueueRunner(private val queue: DownloadQueue, private val library: LocalLibrary) {
    enum class Result { DONE, RETRY }

    companion object {
        const val MAX_ATTEMPTS = 5
        private const val PROGRESS_MS = 400L
    }

    private val lock = Mutex()
    private val activeState = MutableStateFlow<ActiveDownload?>(null)
    val active: StateFlow<ActiveDownload?> = activeState.asStateFlow()

    /** Works until nothing is waiting, or a network failure asks for a retry. Failures are kept in the queue. */
    suspend fun run(api: ApiClient?, onProgress: (ActiveDownload) -> Unit = {}): Result = withContext(Dispatchers.IO) {
        // The last book's manifest. It holds every sentence, so it isn't fetched again for each chapter.
        var manifest: Book? = null
        while (true) {
            ensureActive()
            lock.withLock {
                val item = queue.next() ?: return@withContext Result.DONE
                if (api == null) {
                    queue.fail(Failure.NOT_PAIRED)
                    return@withContext Result.DONE
                }
                try {
                    manifest = download(item, Downloader(api, library), manifest, onProgress)
                } catch (_: CancellationException) {
                    ensureActive() // the worker was stopped: the item stays waiting
                    manifest = null // else the item was removed: go on with the next
                } catch (_: NotPaired) {
                    queue.fail(Failure.NOT_PAIRED)
                } catch (e: ApiError) {
                    queue.fail(Failure.SERVER, e.message) { it.id == item.id }
                    manifest = null
                } catch (e: IOException) {
                    ensureActive()
                    val attempts = queue.countAttempt(item.id)
                    if (attempts in 1 until MAX_ATTEMPTS) return@withContext Result.RETRY
                    // The PC can't be reached: don't try it 5 times for every other chapter too
                    if (attempts >= MAX_ATTEMPTS) queue.fail(Failure.UNREACHABLE, e.message)
                } catch (_: IllegalArgumentException) { // includes SerializationException
                    queue.fail(Failure.BAD_DATA) { it.id == item.id }
                    manifest = null
                } finally {
                    activeState.value = null
                }
            }
        }
        @Suppress("UNREACHABLE_CODE")
        Result.DONE
    }

    /** Downloads one item and returns the manifest it used. */
    private suspend fun download(
        item: QueueItem,
        downloader: Downloader,
        cached: Book?,
        onProgress: (ActiveDownload) -> Unit,
    ): Book = coroutineScope {
        // Cancels the request when the item is removed or the worker is stopped: a blocked read can't notice by
        // itself. UNDISPATCHED: it is already waiting when the download starts, so no removal is missed.
        val watcher = launch(start = CoroutineStart.UNDISPATCHED) {
            try {
                queue.items.first { list -> list.none { it.id == item.id } }
            } finally {
                downloader.cancel()
            }
        }
        try {
            report(ActiveDownload(item, 0, item.sizeBytes), onProgress)
            val usable = cached?.takeIf { book ->
                book.id == item.bookId &&
                    book.chapters.any { it.number == item.number && item.sameVersion(it.sizeBytes, it.updatedMs) }
            }
            val server = usable ?: downloader.book(item.bookId)
            if (server.chapters.any { it.number == item.number }) {
                var last = 0L
                downloader.download(item.bookId, setOf(item.number), server = server, progress = { done, total, _ ->
                    val now = System.currentTimeMillis()
                    if (now - last > PROGRESS_MS) {
                        last = now
                        report(ActiveDownload(item, done, total), onProgress)
                    }
                })
                queue.done(item) // after book.json was saved, so a screen that sees this finds the chapter
            } else if (library.book(item.bookId)?.chapters.orEmpty().any { it.number == item.number }) {
                queue.done(item) // gone from the PC, but the phone has it (A-009)
            } else {
                queue.fail(Failure.GONE) { it.id == item.id }
            }
            server
        } finally {
            watcher.cancel()
        }
    }

    private fun report(active: ActiveDownload, onProgress: (ActiveDownload) -> Unit) {
        activeState.value = active
        onProgress(active)
    }

    /** Deletes the partial files of [removed] items, once a running one has stopped. Not if they were queued again. */
    suspend fun discard(removed: List<QueueItem>) = whenIdle {
        for (item in removed) {
            if (queue.items.value.any { it.isFor(item.bookId, item.number) }) continue
            // a bad name from the PC was never written
            runCatching { Downloader.discardPart(library.file(item.bookId, item.audio)) }
        }
    }

    /** Runs [block] while no chapter is being downloaded. */
    suspend fun whenIdle(block: () -> Unit) = withContext(Dispatchers.IO) { lock.withLock { block() } }
}
