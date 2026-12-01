package app.ebookaudio.convert

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.WorkerParameters
import app.ebookaudio.R
import app.ebookaudio.UniqueJob
import app.ebookaudio.api.Draft
import app.ebookaudio.api.Job
import app.ebookaudio.download.Downloads
import app.ebookaudio.graph
import app.ebookaudio.networkRequest
import app.ebookaudio.ui.MainActivity
import kotlinx.coroutines.launch

/** Tells the app about conversions to follow, so it can say when they end (A-036). [pc] is the PC's address. */
interface ConversionFollower {
    /** One was started: its job, or the draft of a "clean & convert". */
    fun started(pc: String, file: String, jobId: String?, draftId: String?)

    /** The PC's latest lists. */
    fun seen(pc: String, drafts: List<Draft>, jobs: List<Job>)

    object None : ConversionFollower {
        override fun started(pc: String, file: String, jobId: String?, draftId: String?) = Unit
        override fun seen(pc: String, drafts: List<Draft>, jobs: List<Job>) = Unit
    }
}

/** The real one: saves the watch list, then starts the job that works through it. [app] is the application context. */
class AppConversions(private val app: Context, private val store: WatchStore) : ConversionFollower {
    private val job = UniqueJob("conversions") { networkRequest(ConversionWorker::class.java, 30).build() }

    override fun started(pc: String, file: String, jobId: String?, draftId: String?) {
        val now = System.currentTimeMillis()
        if (store.add { ConversionWatch.started(it, pc, file, jobId, draftId, now) }) resume()
    }

    override fun seen(pc: String, drafts: List<Draft>, jobs: List<Job>) {
        val now = System.currentTimeMillis()
        if (store.add { ConversionWatch.seen(it, pc, drafts, jobs, now) }) resume()
        store.answers.trySend(WatchAnswer(pc, drafts, jobs))
    }

    /** Starts the job if something is watched. */
    fun resume() {
        if (store.list.value.items.isEmpty()) return
        app.graph.scope.launch { job.start(app) }
    }
}

/** Follows the conversions. It is a foreground job if Android allows it, with its progress as the notification. */
class ConversionWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    private companion object {
        // not 1001: Media3's playback notification has that id (DefaultMediaNotificationProvider)
        const val NOTIFICATION = 1002
    }

    override suspend fun doWork(): Result {
        val graph = applicationContext.graph
        val items = graph.watches.list.value.items
        val first = items.firstOrNull() ?: return Result.success()
        val notices = ConversionNotifier(applicationContext)
        // best effort: works while the app is open
        runCatching {
            setForeground(foreground(notices.progress(WatchProgress(first.file, WatchStage.CHECKING, count = items.size))))
        }
        val runner = ConversionRunner(graph.watches, { graph.api() }, object : ConversionNotices {
            override fun progress(progress: WatchProgress) {
                // not after a stop: the notification is gone by then and would come back for good
                if (!isStopped) notices.post(NOTIFICATION, notices.progress(progress))
            }

            override fun ended(conversion: EndedConversion) =
                notices.post(conversion.item.noticeId, notices.ended(conversion))
        })
        try {
            return if (runner.run() == ConversionRunner.Result.RETRY) Result.retry() else Result.success()
        } finally {
            // Also when Android stops it: if this isn't a foreground job, nothing else takes the progress away
            notices.cancel(NOTIFICATION)
        }
    }

    private fun foreground(notification: Notification): ForegroundInfo =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(NOTIFICATION, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(NOTIFICATION, notification)
        }
}

/** The notifications about conversions. Without the permission, Android shows none and nothing else changes. */
class ConversionNotifier(private val ctx: Context) {
    private companion object {
        const val PROGRESS = "conversions"
        const val ENDED = "conversions-ended"
    }

    private val manager = ctx.getSystemService(NotificationManager::class.java)

    fun post(id: Int, notification: Notification) {
        runCatching { manager.notify(id, notification) }
    }

    fun cancel(id: Int) = manager.cancel(id)

    private fun builder(channel: String, name: Int, importance: Int): NotificationCompat.Builder {
        manager.createNotificationChannel(NotificationChannel(channel, ctx.getString(name), importance))
        return NotificationCompat.Builder(ctx, channel)
    }

    fun progress(progress: WatchProgress): Notification {
        val percent = if (progress.total > 0) (progress.done * 100L / progress.total).toInt() else null
        val stage = ctx.getString(when (progress.stage) {
            WatchStage.CHECKING -> R.string.conv_checking
            WatchStage.CLEANING -> R.string.conv_cleaning
            WatchStage.WAITING -> R.string.conv_waiting
            WatchStage.CONVERTING -> R.string.conv_converting
        })
        val others = progress.count - 1
        return builder(PROGRESS, R.string.conv_channel, NotificationManager.IMPORTANCE_LOW)
            .setSmallIcon(android.R.drawable.stat_notify_sync)
            .setContentTitle(progress.file)
            .setContentText(listOfNotNull(stage, percent?.let { "$it%" },
                if (others > 0) ctx.resources.getQuantityString(R.plurals.conv_others, others, others) else null)
                .joinToString(" · "))
            .setProgress(100, percent ?: 0, percent == null)
            .setContentIntent(open(0, MainActivity.OPEN_CONVERT, null))
            .setOngoing(true)
            .setSilent(true)
            .build()
    }

    fun ended(conversion: EndedConversion): Notification {
        val id = conversion.item.noticeId
        val bookId = conversion.bookId.takeUnless { conversion.failed }
        val notice = builder(ENDED, R.string.conv_ended_channel, NotificationManager.IMPORTANCE_DEFAULT)
            .setSmallIcon(if (conversion.failed) android.R.drawable.stat_notify_error
                else android.R.drawable.stat_sys_download_done)
            .setContentTitle(ctx.getString(if (conversion.failed) R.string.conv_failed else R.string.conv_finished))
            .setContentText(conversion.item.file)
            .setContentIntent(open(id, if (bookId != null) MainActivity.OPEN_BOOK else MainActivity.OPEN_CONVERT, bookId))
            .setAutoCancel(true)
            .setOnlyAlertOnce(true) // posted again if the app was closed right after the first time
        if (bookId != null) {
            notice.addAction(android.R.drawable.stat_sys_download, ctx.getString(R.string.download),
                download(id, bookId, conversion))
        }
        return notice.build()
    }

    // Extras don't tell two PendingIntents apart, so each notice's id is also the request code.

    private fun open(id: Int, action: String, bookId: String?): PendingIntent = PendingIntent.getActivity(ctx, id,
        Intent(ctx, MainActivity::class.java).setAction(action).putExtra(MainActivity.EXTRA_BOOK, bookId),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

    private fun download(id: Int, bookId: String, conversion: EndedConversion): PendingIntent =
        PendingIntent.getBroadcast(ctx, id, Intent(ctx, NoticeDownloadReceiver::class.java)
            .putExtra(NoticeDownloadReceiver.BOOK, bookId)
            .putExtra(NoticeDownloadReceiver.CHAPTERS, conversion.chapters?.toIntArray())
            .putExtra(NoticeDownloadReceiver.NOTICE, id),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
}

/** Download on a "finished" notice. Only the app can send to it. */
class NoticeDownloadReceiver : BroadcastReceiver() {
    companion object {
        const val BOOK = "book"
        const val CHAPTERS = "chapters"
        const val NOTICE = "notice"
    }

    override fun onReceive(context: Context, intent: Intent) {
        val bookId = intent.getStringExtra(BOOK) ?: return
        val chapters = intent.getIntArrayExtra(CHAPTERS)
        val notice = intent.getIntExtra(NOTICE, 0)
        val app = context.applicationContext
        val pending = goAsync() // until the job is saved: Android may end the process after this
        app.graph.scope.launch {
            try {
                Downloads.addLater(app, "notice-download-$notice", bookId, chapters)
                ConversionNotifier(app).cancel(notice) // setAutoCancel is only for taps on the notice itself
            } finally {
                pending.finish()
            }
        }
    }
}
