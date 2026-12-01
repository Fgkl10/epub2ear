package app.ebookaudio.convert

import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.JSON
import app.ebookaudio.api.Job
import app.ebookaudio.api.JobStatus
import app.ebookaudio.library.LocalLibrary
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.Serializable
import java.io.File
import java.io.IOException

/** A conversion to tell the user about: a job, or a "clean & convert" draft until it has one. */
@Serializable
data class WatchedItem(
    /** Its notice's id, different for each item. */
    val noticeId: Int,
    val file: String,
    val jobId: String? = null,
    val draftId: String? = null,
    /** Checks in a row that didn't find it ([ConversionWatch.MAX_MISSES]). */
    val misses: Int = 0,
    /** When it was added, by the phone's clock. */
    val addedMs: Long = 0,
) {
    /** What [WatchList.notified] remembers it by. */
    val key: String? get() = jobId ?: draftId
}

/** What is watched, all on one PC. */
@Serializable
data class WatchList(
    /** The PC's address. */
    val pc: String = "",
    val items: List<WatchedItem> = emptyList(),
    /** When the PC last answered, by the phone's clock. */
    val lastAnswerMs: Long = 0,
    /** The latest items whose notice was posted: a late answer mustn't add them again. */
    val notified: List<String> = emptyList(),
    /** Never reused, even for another PC: older notices may still be shown. */
    val nextNoticeId: Int = ConversionWatch.FIRST_NOTICE,
)

/** What the Convert screen got from [pc]: used at once, between the app's own checks. */
class WatchAnswer(val pc: String, val drafts: List<Draft>, val jobs: List<Job>)

/** [CHECKING]: the PC hasn't answered yet. */
enum class WatchStage { CHECKING, CLEANING, WAITING, CONVERTING }

/** What the progress notification shows: one book, and how many are watched. */
data class WatchProgress(val file: String, val stage: WatchStage, val done: Int = 0, val total: Int = 0, val count: Int = 1)

/** A conversion that has just ended. [failed]: there is no book. */
data class EndedConversion(
    val item: WatchedItem,
    val failed: Boolean,
    val bookId: String? = null,
    /** The chapters it converted (1-based), or null for all of them. */
    val chapters: List<Int>? = null,
)

/** The ended ones stay in [list] until their notice is posted ([ConversionWatch.notified]). */
data class WatchCheck(val list: WatchList, val ended: List<EndedConversion>, val progress: WatchProgress?)

/** The rules for following conversions (A-036). Pure functions. */
object ConversionWatch {
    /** Clear of the download (1000), playback (1001, Media3's) and progress (1002) notifications. */
    const val FIRST_NOTICE = 10_000

    /**
     * The PC can be between two steps when it's asked: an automatic draft is in review just before it's approved, and
     * has its job's id just before the job is listed. An item can also be added while the PC is answering. So one
     * miss doesn't count.
     */
    const val MAX_MISSES = 2
    private const val MAX_NOTIFIED = 50

    /** Watches a conversion that was just started on [pc]: its job, or the draft of a "clean & convert". */
    fun started(list: WatchList, pc: String, file: String, jobId: String?, draftId: String?, now: Long): WatchList {
        val key = jobId ?: draftId ?: return list
        val on = if (list.pc == pc) list else cleared(list).copy(pc = pc)
        if (key in on.notified) return on
        val known = on.items.any { if (jobId != null) it.jobId == jobId else it.draftId == draftId }
        if (known) return on
        val waiting = on.items.firstOrNull { draftId != null && it.jobId == null && it.draftId == draftId }
        if (waiting != null) { // a watched draft now has its job
            return on.copy(items = on.items.map { if (it == waiting) it.copy(jobId = jobId, misses = 0) else it })
        }
        return on.copy(
            items = on.items + WatchedItem(on.nextNoticeId, file, jobId, draftId, addedMs = now),
            nextNoticeId = on.nextNoticeId + 1,
            lastAnswerMs = now, // the PC has just answered
        )
    }

    /** Watches what the Convert screen sees going on, also when it was started elsewhere. */
    fun seen(list: WatchList, pc: String, drafts: List<Draft>, jobs: List<Job>, now: Long): WatchList {
        val withJobs = jobs.filter { it.status == JobStatus.QUEUED || it.status == JobStatus.RUNNING }
            .fold(list) { l, job -> started(l, pc, job.file, job.id, job.draftId, now) }
        return drafts.filter { it.auto && it.status == DraftStatus.CLEANING }
            .fold(withJobs) { l, draft -> started(l, pc, draft.file, null, draft.id, now) }
    }

    /**
     * Compares the list with the PC's answers. [drafts] must have been asked for before [jobs], so that a draft's job
     * is among them. It doesn't look at [Job.visible], which is already false when a job of over 10 minutes ends.
     * Without [countMisses], what isn't found stays as it is: the Convert screen asks every 2 s, and for the jobs first.
     */
    fun check(
        list: WatchList,
        drafts: List<Draft>,
        jobs: List<Job>,
        now: Long,
        countMisses: Boolean = true,
    ): WatchCheck {
        val kept = mutableListOf<WatchedItem>()
        val ended = mutableListOf<EndedConversion>()
        val active = mutableListOf<WatchProgress>()

        fun keep(item: WatchedItem) { kept += item.copy(misses = 0) }
        fun end(item: WatchedItem, end: EndedConversion) { keep(item); ended += end }
        fun miss(item: WatchedItem) {
            if (!countMisses) kept += item
            else if (item.misses + 1 < MAX_MISSES) kept += item.copy(misses = item.misses + 1)
        }

        for (old in list.items) {
            val draft = drafts.firstOrNull { it.id == old.draftId }
            val item = if (old.jobId == null && draft?.jobId != null) old.copy(jobId = draft.jobId) else old
            if (item != old && (item.jobId in list.notified || list.items.any { it.jobId == item.jobId })) {
                continue // its job is watched by itself, or was
            }
            if (item.jobId == null) {
                if (draft?.status == DraftStatus.CLEANING) {
                    keep(item)
                    active += WatchProgress(item.file, WatchStage.CLEANING, draft.done, draft.total)
                } else if (draft?.status == DraftStatus.ERROR) {
                    end(item, EndedConversion(item, failed = true))
                } else {
                    miss(item)
                }
                continue
            }
            val job = jobs.firstOrNull { it.id == item.jobId }
            if (job == null) { // the PC's server was restarted, which forgets its jobs
                miss(item)
                continue
            }
            when (job.status) {
                JobStatus.CANCELLED -> Unit
                JobStatus.DONE -> end(item, EndedConversion(item, failed = false, job.bookId, job.chapters))
                JobStatus.ERROR -> end(item, EndedConversion(item, failed = true))
                JobStatus.QUEUED -> {
                    keep(item)
                    active += WatchProgress(item.file, WatchStage.WAITING)
                }
                JobStatus.RUNNING, JobStatus.UNKNOWN -> {
                    keep(item)
                    active += WatchProgress(item.file, WatchStage.CONVERTING, job.done, job.total)
                }
            }
        }
        val progress = active.maxByOrNull { it.stage }?.copy(count = active.size)
        return WatchCheck(list.copy(items = kept, lastAnswerMs = now), ended, progress)
    }

    /** [item]'s notice was posted: it leaves the list. */
    fun notified(list: WatchList, item: WatchedItem): WatchList = list.copy(
        items = list.items.filterNot { it.noticeId == item.noticeId },
        notified = (list.notified + listOfNotNull(item.key)).takeLast(MAX_NOTIFIED),
    )

    /** Nothing is watched any more. */
    fun cleared(list: WatchList): WatchList = WatchList(nextNoticeId = list.nextNoticeId)
}

/** The watch list, kept in [file] so it survives the app. Safe to call from any thread. */
class WatchStore(private val file: File) {
    private val state = MutableStateFlow(load())
    val list: StateFlow<WatchList> = state.asStateFlow()

    /** The Convert screen's latest answer, for [ConversionRunner]: only it posts notices, so none comes twice. */
    val answers = Channel<WatchAnswer>(Channel.CONFLATED)

    /** Returns whether there is something new to watch. */
    @Synchronized
    fun add(change: (WatchList) -> WatchList): Boolean {
        val before = state.value
        save(change(before))
        return state.value.items.any { new -> before.items.none { it.noticeId == new.noticeId } }
    }

    /** [ConversionWatch.check], or null when another PC's conversions are watched by now. */
    @Synchronized
    fun check(
        pc: String,
        drafts: List<Draft>,
        jobs: List<Job>,
        now: Long,
        countMisses: Boolean = true,
    ): WatchCheck? {
        if (state.value.pc != pc) return null
        return ConversionWatch.check(state.value, drafts, jobs, now, countMisses).also { save(it.list) }
    }

    @Synchronized
    fun notified(item: WatchedItem) = save(ConversionWatch.notified(state.value, item))

    /** Forgets what is watched on [pc], but not what was added for another PC meanwhile. */
    @Synchronized
    fun clear(pc: String) {
        if (state.value.pc == pc) save(ConversionWatch.cleared(state.value))
    }

    private fun save(new: WatchList) {
        if (new == state.value) return
        state.value = new
        try {
            file.absoluteFile.parentFile?.mkdirs()
            val tmp = File(file.path + ".tmp")
            tmp.writeText(JSON.encodeToString(WatchList.serializer(), new))
            LocalLibrary.moveInto(tmp, file)
        } catch (_: IOException) {
            // storage full: the list still works until the app is closed, and the next change saves it again
        }
    }

    private fun load(): WatchList =
        runCatching { JSON.decodeFromString(WatchList.serializer(), file.readText()) }.getOrDefault(WatchList())
}
