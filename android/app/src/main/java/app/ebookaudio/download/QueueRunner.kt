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
import kotlinx.coroutines.flow.update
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
    private val pauses = MutableStateFlow(0) // how many whenIdle() calls want the lock or have it
    private val activeState = MutableStateFlow<ActiveDownload?>(null)
    val active: StateFlow<ActiveDownload?> = activeState.asStateFlow()

    /** Works until nothing is waiting, or a network failure asks for a retry. Failures are kept in the queue. */
    suspend fun run(api: ApiClient?, onProgress: (ActiveDownload) -> Unit = {}): Result = withContext(Dispatchers.IO) {
        // The last book's manifest. It holds every sentence, so it isn't fetched again for each chapter.
        var manifest: Book? = null
        while (true) {
            ensureActive()
            pauses.first { it == 0 }
            lock.withLock {
                if (pauses.value > 0) return@withLock // asked for since: let it have the lock first
                val item = queue.next() ?: return@withContext Result.DONE
                if (api == null) {
                    queue.fail(Failure.NOT_PAIRED)
                    return@withContext Result.DONE
                }
                val before = partSize(item)
                try {
                    download(item, Downloader(api, library), manifest, { manifest = it }, onProgress)
                } catch (_: CancellationException) {
                    ensureActive() // the worker was stopped: the item stays waiting
                    // Else the item was removed, or this is a pause. Removed: its part goes now, since discard() may
                    // get the lock only after the next chapter. Still listed: continue it, with a fresh manifest.
                    if (isQueued(item)) manifest = null else discardPart(item)
                } catch (_: NotPaired) {
                    queue.fail(Failure.NOT_PAIRED)
                } catch (e: ApiError) {
                    queue.fail(Failure.SERVER, e.message) { it.id == item.id }
                    manifest = null
                } catch (e: IOException) {
                    ensureActive()
                    // A cut-off that downloaded more isn't a reason to give up: a long chapter may have many
                    val attempts = queue.countAttempt(item.id, downloadedMore = partSize(item) > before)
                    if (attempts != null) { // else it was removed meanwhile: go on with the next
                        if (attempts < MAX_ATTEMPTS) return@withContext Result.RETRY
                        // The PC can't be reached: don't try it 5 times for every other chapter too
                        queue.fail(Failure.UNREACHABLE, e.message)
                    }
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

    /** Downloads one item. [onManifest] gets a newly fetched manifest at once, so it's kept if the item is removed. */
    private suspend fun download(
        item: QueueItem,
        downloader: Downloader,
        cached: Book?,
        onManifest: (Book) -> Unit,
        onProgress: (ActiveDownload) -> Unit,
    ) = coroutineScope {
        // These cancel the request when the item is removed, a pause is asked for, or the worker is stopped: a
        // blocked read can't notice by itself. UNDISPATCHED: they already wait when the download starts, so nothing
        // is missed.
        val watchers = listOf<suspend () -> Unit>(
            { queue.items.first { list -> list.none { it.id == item.id } } },
            { pauses.first { it > 0 } },
        ).map { wait ->
            launch(start = CoroutineStart.UNDISPATCHED) {
                try {
                    wait()
                } finally {
                    downloader.cancel()
                }
            }
        }
        try {
            report(ActiveDownload(item, 0, item.sizeBytes), onProgress)
            val usable = cached?.takeIf { book ->
                book.id == item.bookId &&
                    book.chapters.any { it.number == item.number && item.sameVersion(it.sizeBytes, it.updatedMs) }
            }
            val server = usable ?: downloader.book(item.bookId).also(onManifest)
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
        } finally {
            watchers.forEach { it.cancel() }
        }
    }

    private fun report(active: ActiveDownload, onProgress: (ActiveDownload) -> Unit) {
        activeState.value = active
        onProgress(active)
    }

    private fun isQueued(item: QueueItem) = queue.items.value.any { it.isFor(item.bookId, item.number) }

    private fun partSize(item: QueueItem): Long =
        runCatching { Downloader.partSize(library.file(item.bookId, item.audio)) }.getOrDefault(0L)

    private fun discardPart(item: QueueItem) {
        // a bad name from the PC was never written
        runCatching { Downloader.discardPart(library.file(item.bookId, item.audio)) }
    }

    /**
     * Deletes the partial files of [removed] items that weren't queued again. [run] does it for the one it was
     * downloading; parts of the others (left by a failure or a stop) can wait for the current chapter.
     */
    suspend fun discard(removed: List<QueueItem>) = withContext(Dispatchers.IO) {
        lock.withLock { removed.filterNot(::isQueued).forEach(::discardPart) }
    }

    /**
     * Runs [block] while no chapter is being downloaded. Doesn't wait for the current chapter, of any book: it is
     * paused, and continues from its part afterwards.
     */
    suspend fun whenIdle(block: () -> Unit) = withContext(Dispatchers.IO) {
        pauses.update { it + 1 }
        try {
            lock.withLock { block() }
        } finally {
            pauses.update { it - 1 }
        }
    }
}
