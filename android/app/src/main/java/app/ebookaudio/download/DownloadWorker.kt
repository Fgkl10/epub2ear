package app.ebookaudio.download

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.ForegroundInfo
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.await
import androidx.work.workDataOf
import app.ebookaudio.R
import app.ebookaudio.UniqueJob
import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.api.LibraryApi
import app.ebookaudio.graph
import app.ebookaudio.library.Versions
import app.ebookaudio.networkRequest
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

/**
 * What the screens do with downloads (A-027). The list is [DownloadQueue]; one WorkManager job works through it, so
 * downloads go on with the app in the background and after a network cut.
 */
object Downloads {
    private const val WORK = "downloads"
    private val job = UniqueJob(WORK) { networkRequest(DownloadWorker::class.java, 10).build() }

    /** Queues [chapters] of [book], as the PC lists them. */
    fun add(context: Context, book: Book, chapters: List<BookChapter>): List<BookChapter> =
        context.graph.queue.add(book, chapters).also { resume(context) }

    /**
     * Queues every chapter converted so far that the phone doesn't have or that changed, limited to [wanted] numbers
     * when given. Returns the new ones. Finishes even when the screen that asked is gone.
     */
    suspend fun addAll(context: Context, api: LibraryApi, bookId: String, wanted: Set<Int>? = null): List<BookChapter> {
        val app = context.applicationContext
        return app.graph.scope.async {
            val server = api.book(bookId)
            add(app, server, Versions.toDownload(app.graph.library.book(bookId), server, wanted))
        }.await()
    }

    /**
     * [addAll] as a background job called [name], which keeps trying while the PC can't be reached (A-036). Returns
     * once the job is saved. Null [wanted]: every chapter. While a job with that name waits, another isn't added.
     */
    suspend fun addLater(context: Context, name: String, bookId: String, wanted: IntArray?) {
        val input = if (wanted == null) workDataOf(DownloadWorker.BOOK to bookId)
            else workDataOf(DownloadWorker.BOOK to bookId, DownloadWorker.CHAPTERS to wanted)
        val request = networkRequest(DownloadWorker::class.java, 10).setInputData(input).build()
        WorkManager.getInstance(context).enqueueUniqueWork(name, ExistingWorkPolicy.KEEP, request).await()
    }

    /** Takes the items [which] picks off the list, stops the running one if it is among them, drops partial files. */
    fun remove(context: Context, which: (QueueItem) -> Boolean) {
        val graph = context.graph
        val removed = graph.queue.remove(which)
        if (removed.isNotEmpty()) graph.scope.launch { graph.runner.discard(removed) }
    }

    /** Tries the failed items [which] picks again. */
    fun retry(context: Context, which: (QueueItem) -> Boolean = { true }) {
        context.graph.queue.retry(which)
        resume(context)
    }

    /** Deletes a book (or every book, when null) from the phone. Its downloads stop first: they would bring it back. */
    suspend fun deleteFromPhone(context: Context, bookId: String? = null) {
        val graph = context.graph
        graph.scope.async {
            graph.queue.remove { bookId == null || it.bookId == bookId }
            graph.runner.whenIdle { if (bookId == null) graph.library.deleteAll() else graph.library.delete(bookId) }
        }.await()
    }

    /** Whether the job is running, not waiting for the network or its next try. */
    fun running(context: Context): Flow<Boolean> =
        WorkManager.getInstance(context).getWorkInfosForUniqueWorkFlow(WORK)
            .map { infos -> infos.any { it.state == WorkInfo.State.RUNNING } }
            .distinctUntilChanged()

    /** Starts the job if something is waiting. Call it after changing the queue, never before. */
    fun resume(context: Context) {
        val app = context.applicationContext
        if (app.graph.queue.next() == null) return
        app.graph.scope.launch { job.start(app) }
    }
}

/** [Downloads] without a Context, for the ViewModels (A-029). */
interface DownloadActions {
    val items: StateFlow<List<QueueItem>>
    fun add(book: Book, chapters: List<BookChapter>)
    suspend fun addAll(api: LibraryApi, bookId: String): List<BookChapter>
    fun remove(which: (QueueItem) -> Boolean)
    fun retry(which: (QueueItem) -> Boolean)
    suspend fun deleteFromPhone(bookId: String)
}

/** The real one. [app] is the application context. */
class AppDownloads(private val app: Context, queue: DownloadQueue) : DownloadActions {
    override val items = queue.items
    override fun add(book: Book, chapters: List<BookChapter>) { Downloads.add(app, book, chapters) }
    override suspend fun addAll(api: LibraryApi, bookId: String) = Downloads.addAll(app, api, bookId)
    override fun remove(which: (QueueItem) -> Boolean) = Downloads.remove(app, which)
    override fun retry(which: (QueueItem) -> Boolean) = Downloads.retry(app, which)
    override suspend fun deleteFromPhone(bookId: String) = Downloads.deleteFromPhone(app, bookId)
}

class DownloadWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    companion object {
        private const val CHANNEL = "downloads"
        private const val NOTIFICATION = 1000

        // The input of a job that adds a book's chapters to the list: from Downloads.addLater, or queued before A-027
        // (one chain per book). Those can still be waiting after an update, so don't change the keys.
        const val BOOK = "book"
        const val CHAPTERS = "chapters"
    }

    override suspend fun doWork(): Result {
        inputData.getString(BOOK)?.let { return moveToQueue(it) }
        val graph = applicationContext.graph
        val first = graph.queue.next() ?: return Result.success()
        // best effort: works while the app is open
        runCatching { setForeground(foreground(ActiveDownload(first, 0, 0))) }
        val result = graph.runner.run(graph.api()) { active ->
            // not after a stop: the notification is gone by then and would come back for good
            if (!isStopped) notify(foreground(active))
        }
        return if (result == QueueRunner.Result.RETRY) Result.retry() else Result.success()
    }

    private suspend fun moveToQueue(bookId: String): Result {
        val api = applicationContext.graph.api() ?: return Result.failure()
        val wanted = inputData.getIntArray(CHAPTERS)?.toSet()?.takeIf { it.isNotEmpty() }
        return when (OldDownloads.move { Downloads.addAll(applicationContext, api, bookId, wanted) }) {
            OldDownloads.Result.MOVED -> Result.success()
            OldDownloads.Result.RETRY -> Result.retry()
            OldDownloads.Result.GIVE_UP -> Result.failure()
        }
    }

    private fun notify(info: ForegroundInfo) {
        runCatching {
            val nm = applicationContext.getSystemService(NotificationManager::class.java)
            nm.notify(info.notificationId, info.notification)
        }
    }

    private fun foreground(active: ActiveDownload): ForegroundInfo {
        val ctx = applicationContext
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, ctx.getString(R.string.dl_channel),
            NotificationManager.IMPORTANCE_LOW))
        val left = ctx.graph.queue.items.value.count { it.waiting }
        val total = active.totalBytes
        val percent = if (total > 0) (active.doneBytes * 100 / total).toInt() else 0
        val notification = NotificationCompat.Builder(ctx, CHANNEL)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle(ctx.getString(R.string.dl_title))
            // the number first: a long title is cut off at the end
            .setContentText(ctx.resources.getQuantityString(R.plurals.dl_left, left, left, active.item.title))
            .setProgress(100, percent, total == 0L)
            .setOngoing(true)
            .setSilent(true)
            .build()
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(NOTIFICATION, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(NOTIFICATION, notification)
        }
    }
}
