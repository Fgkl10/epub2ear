package app.ebookaudio

import app.ebookaudio.api.ApiError
import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.Job
import app.ebookaudio.api.JobStatus
import app.ebookaudio.api.NotPaired
import app.ebookaudio.api.ServerTooOld
import app.ebookaudio.convert.ConversionFollower
import app.ebookaudio.convert.ConversionNotices
import app.ebookaudio.convert.ConversionRunner
import app.ebookaudio.convert.ConversionRunner.Result
import app.ebookaudio.convert.ConversionWatch
import app.ebookaudio.convert.ConvertViewModel
import app.ebookaudio.convert.EndedConversion
import app.ebookaudio.convert.WatchAnswer
import app.ebookaudio.convert.WatchList
import app.ebookaudio.convert.WatchProgress
import app.ebookaudio.convert.WatchStage
import app.ebookaudio.convert.WatchStore
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.cancel
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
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
import java.io.IOException

private const val PC = "http://pc:8000"

private fun job(id: String, status: JobStatus, draftId: String? = null, chapters: List<Int>? = null) =
    FakeConvertApi.job(id).copy(status = status, file = "$id.epub", draftId = draftId, chapters = chapters,
        bookId = "book-$id", done = 1, total = 4, visible = false) // a long job is hidden as soon as it ends

private fun draft(id: String, status: DraftStatus, jobId: String? = null, auto: Boolean = true) =
    FakeConvertApi.readyDraft(id).copy(status = status, file = "$id.epub", jobId = jobId, auto = auto)

/** AND-24: which conversions are followed, and what is said about them (A-036). */
class ConversionWatchTest {
    private fun started(list: WatchList, jobId: String?, draftId: String? = null, pc: String = PC) =
        ConversionWatch.started(list, pc, "$jobId.epub", jobId, draftId, 5)

    private fun check(list: WatchList, drafts: List<Draft> = emptyList(), jobs: List<Job> = emptyList()) =
        ConversionWatch.check(list, drafts, jobs, 9)

    @Test
    fun aLongJobIsFollowedUntilItsNoticeIsPosted() {
        var list = started(WatchList(), "j1")
        val running = check(list, jobs = listOf(job("j1", JobStatus.RUNNING)))
        assertEquals(WatchProgress("j1.epub", WatchStage.CONVERTING, 1, 4, 1), running.progress)
        assertTrue(running.ended.isEmpty())
        assertEquals(9L, running.list.lastAnswerMs)

        val done = check(running.list, jobs = listOf(job("j1", JobStatus.DONE, chapters = listOf(2, 3))))
        assertEquals(EndedConversion(list.items.single(), false, "book-j1", listOf(2, 3)), done.ended.single())
        assertNull(done.progress)
        // still there: if the app is closed now, the next check says it again, with the same notice id
        assertEquals(done.ended, check(done.list, jobs = listOf(job("j1", JobStatus.DONE, chapters = listOf(2, 3)))).ended)

        list = ConversionWatch.notified(done.list, done.ended.single().item)
        assertTrue(list.items.isEmpty())
        // a late answer that still says "running" doesn't add it again
        assertEquals(list, ConversionWatch.seen(list, PC, emptyList(), listOf(job("j1", JobStatus.RUNNING)), 10))
    }

    @Test
    fun allChaptersIsNull() {
        val done = check(started(WatchList(), "j1"), jobs = listOf(job("j1", JobStatus.DONE)))
        assertNull(done.ended.single().chapters)
    }

    @Test
    fun severalJobsEndInTheirOwnWays() {
        val list = listOf("ok", "bad", "stopped", "next", "now").fold(WatchList()) { l, id -> started(l, id) }
        assertEquals(5, list.items.map { it.noticeId }.toSet().size)
        val check = check(list, jobs = listOf(job("ok", JobStatus.DONE), job("bad", JobStatus.ERROR),
            job("stopped", JobStatus.CANCELLED), job("next", JobStatus.QUEUED), job("now", JobStatus.RUNNING)))
        assertEquals(listOf("ok" to false, "bad" to true), check.ended.map { it.item.jobId to it.failed })
        assertEquals(listOf("ok", "bad", "next", "now"), check.list.items.map { it.jobId })
        assertEquals("now.epub" to 2, check.progress!!.let { it.file to it.count })
    }

    @Test
    fun aJobThePcForgotLeavesAfterTwoChecksInARow() {
        val once = check(started(WatchList(), "j1"))
        assertEquals(1, once.list.items.size)
        val found = check(once.list, jobs = listOf(job("j1", JobStatus.RUNNING)))
        assertEquals(0, found.list.items.single().misses)
        val twice = check(check(found.list).list)
        assertTrue(twice.list.items.isEmpty() && twice.ended.isEmpty())
    }

    @Test
    fun cleanAndConvertIsFollowedFromItsDraftToItsJob() {
        val list = started(WatchList(), null, "d1")
        val cleaning = check(list, listOf(draft("d1", DraftStatus.CLEANING)))
        assertEquals(WatchStage.CLEANING, cleaning.progress!!.stage)
        // just before it's approved, then just before its job is listed
        val review = check(cleaning.list, listOf(draft("d1", DraftStatus.REVIEW)))
        assertEquals(1, review.list.items.size)
        val job = listOf(draft("d1", DraftStatus.QUEUED, "j1"))
        val queued = check(review.list, job, listOf(job("j1", JobStatus.QUEUED, "d1")))
        assertEquals(list.items.single().copy(jobId = "j1"), queued.list.items.single())
        val done = check(queued.list, job, listOf(job("j1", JobStatus.DONE, "d1")))
        val after = ConversionWatch.notified(done.list, done.ended.single().item)

        // a late "cleaning" adds the draft again, but its job was already notified
        val late = ConversionWatch.seen(after, PC, listOf(draft("d1", DraftStatus.CLEANING)), emptyList(), 10)
        val again = check(late, job, listOf(job("j1", JobStatus.DONE, "d1")))
        assertTrue(again.list.items.isEmpty() && again.ended.isEmpty())
    }

    @Test
    fun cleaningThatFailsOrStopsAtReviewEnds() {
        val failed = check(started(WatchList(), null, "d1"), listOf(draft("d1", DraftStatus.ERROR)))
        assertTrue(failed.ended.single().failed)
        assertNull(failed.ended.single().bookId)
        val review = listOf(draft("d1", DraftStatus.REVIEW))
        val stopped = check(check(started(WatchList(), null, "d1"), review).list, review)
        assertTrue(stopped.list.items.isEmpty() && stopped.ended.isEmpty())
    }

    @Test
    fun aDraftAndItsJobAreOneItem() {
        val draftFirst = started(started(WatchList(), null, "d1"), "j1", "d1")
        assertEquals("j1", draftFirst.items.single().jobId)
        assertEquals(draftFirst, started(draftFirst, "j1", "d1"))
        // the Convert screen knew the job only without its draft
        val both = started(started(WatchList(), null, "d1"), "j1")
        val check = check(both, listOf(draft("d1", DraftStatus.CONVERTING, "j1")), listOf(job("j1", JobStatus.RUNNING)))
        assertEquals(listOf("j1"), check.list.items.map { it.jobId })
    }

    @Test
    fun theConvertScreenAddsOnlyWhatIsGoingOn() {
        val jobs = JobStatus.entries.map { job(it.name, it) }
        val drafts = listOf(draft("auto", DraftStatus.CLEANING), draft("review", DraftStatus.CLEANING, auto = false),
            draft("ready", DraftStatus.REVIEW))
        val list = ConversionWatch.seen(WatchList(), PC, drafts, jobs, 5)
        assertEquals(setOf("QUEUED", "RUNNING", "auto"), list.items.map { it.key }.toSet())
        assertEquals(list, ConversionWatch.seen(list, PC, drafts, jobs, 6))
    }

    @Test
    fun anotherPcStartsANewListButNotNewNoticeIds() {
        val first = started(WatchList(), "j1")
        val second = started(first, "j2", pc = "http://other:8000")
        assertEquals(listOf("j2"), second.items.map { it.jobId })
        assertNotEquals(first.items.single().noticeId, second.items.single().noticeId)
    }
}

/** AND-25: following the conversions until none is left, and the saved list (A-036). */
@OptIn(ExperimentalCoroutinesApi::class)
class ConversionRunnerTest {
    @get:Rule
    val main = MainDispatcherRule()

    @get:Rule
    val tmp = TemporaryFolder()

    private lateinit var file: File
    private lateinit var store: WatchStore
    private val pc = FakeConvertApi().apply { drafts = emptyList() }
    private var paired: FakeConvertApi? = pc
    private var clock = 0L
    private val said = mutableListOf<String>()

    @Before
    fun start() {
        file = File(tmp.root, "files/conversions.json")
        store = WatchStore(file)
    }

    private fun watch(id: String, on: String = PC) = store.add { ConversionWatch.started(it, on, id, id, null, clock) }

    private fun watched() = store.list.value.items.map { it.jobId }

    private val runner by lazy {
        ConversionRunner(store, { paired }, object : ConversionNotices {
            override fun progress(progress: WatchProgress) { said += "progress ${progress.file}" }
            override fun ended(conversion: EndedConversion) {
                // the saved list still has it while its notice is posted
                assertTrue(WatchStore(file).list.value.items.any { it.jobId == conversion.item.jobId })
                said += "ended ${conversion.item.jobId}"
            }
        }) { clock }
    }

    @Test
    fun aNewConversionIsCheckedEvery10SecondsForTwoMinutes() = runTest(main.dispatcher) {
        pc.jobs = listOf(job("j1", JobStatus.RUNNING))
        watch("j1")
        val run = async { runner.run() }
        runCurrent()
        advanceTimeBy(10_001)
        assertEquals(2, pc.count("jobs"))
        pc.failure = IOException("no route") // quick checks that fail don't count towards the retry
        advanceTimeBy(10_000L * ConversionRunner.MAX_FAILURES)
        assertTrue(run.isActive)
        pc.failure = null
        clock = ConversionRunner.QUICK_MS
        advanceTimeBy(10_000) // the last quick wait
        val before = pc.count("jobs")
        advanceTimeBy(29_000)
        assertEquals(before, pc.count("jobs"))
        watch("j2") // a newer one: quick again after this wait
        pc.jobs = listOf(job("j1", JobStatus.RUNNING), job("j2", JobStatus.RUNNING))
        advanceTimeBy(1_001)
        assertEquals(before + 1, pc.count("jobs"))
        advanceTimeBy(10_000)
        assertEquals(before + 2, pc.count("jobs"))
        pc.jobs = listOf(job("j1", JobStatus.DONE), job("j2", JobStatus.DONE))
        assertEquals(Result.DONE, run.await())
    }

    @Test
    fun theConvertScreensAnswersAreUsedAtOnce() = runTest(main.dispatcher) {
        fun screen(vararg jobs: Job, on: String = PC) = store.answers.trySend(WatchAnswer(on, emptyList(), jobs.toList()))
        watch("j1")
        screen(job("j1", JobStatus.DONE)) // from before the run: not used
        pc.jobs = listOf(job("j1", JobStatus.RUNNING))
        val run = async { runner.run() }
        runCurrent()
        assertEquals(listOf("progress j1"), said)
        repeat(3) { // not found by the screen: doesn't count as a miss
            screen()
            runCurrent()
        }
        assertEquals(0, store.list.value.items.single().misses)
        screen(job("j1", JobStatus.DONE))
        runCurrent()
        assertTrue(run.isCompleted)
        assertEquals(listOf("progress j1", "ended j1"), said)
        assertEquals(1, pc.count("jobs"))

        watch("j2")
        pc.jobs = listOf(job("j2", JobStatus.RUNNING))
        val paired2 = async { runner.run() }
        runCurrent()
        paired = FakeConvertApi("http://other:8000")
        screen(on = "http://other:8000") // another PC's answer: the pairing is looked at again
        runCurrent()
        assertEquals(Result.DONE, paired2.await())
        assertTrue(watched().isEmpty())
    }

    @Test
    fun checksEvery30SecondsAndSeesWhatIsAddedMeanwhile() = runTest(main.dispatcher) {
        pc.jobs = listOf(job("j1", JobStatus.RUNNING))
        watch("j1")
        clock = ConversionRunner.QUICK_MS
        val run = async { runner.run() }
        runCurrent()
        assertEquals(listOf("drafts", "jobs"), pc.calls) // the drafts first
        watch("j2")
        clock += ConversionRunner.QUICK_MS // not new any more when the next wait starts
        pc.jobs = listOf(job("j1", JobStatus.DONE), job("j2", JobStatus.RUNNING))
        advanceTimeBy(29_000)
        assertEquals(1, pc.count("jobs"))
        advanceTimeBy(1_001)
        pc.jobs = listOf(job("j2", JobStatus.DONE))
        assertEquals(Result.DONE, run.await())
        assertEquals(listOf("progress j1", "ended j1", "progress j2", "ended j2"), said)
        assertTrue(watched().isEmpty() && WatchStore(file).list.value.items.isEmpty())
    }

    @Test
    fun aShortCutIsWaitedForAndALongOneIsTriedAgainLater() = runTest(main.dispatcher) {
        watch("j1")
        clock = ConversionRunner.QUICK_MS
        pc.failure = IOException("no route")
        val short = async { runner.run() }
        advanceTimeBy(ConversionRunner.POLL_MS * 3 + 1)
        pc.failure = null
        pc.jobs = listOf(job("j1", JobStatus.DONE))
        assertEquals(Result.DONE, short.await())

        watch("j2")
        clock += ConversionRunner.QUICK_MS
        pc.failure = ApiError(503, "busy")
        assertEquals(Result.RETRY, runner.run())
        assertEquals(listOf<String?>("j2"), WatchStore(file).list.value.items.map { it.jobId })
    }

    @Test
    fun givesUpAfterADayWithNoAnswer() = runTest(main.dispatcher) {
        watch("j1")
        pc.failure = IOException("no route")
        clock = ConversionRunner.GIVE_UP_MS - 1
        assertEquals(Result.RETRY, runner.run())
        assertFalse(watched().isEmpty())
        clock++
        assertEquals(Result.DONE, runner.run())
        assertTrue(watched().isEmpty() && said.isEmpty())
    }

    @Test
    fun theListGoesWithThePairing() = runTest(main.dispatcher) {
        for (error in listOf(NotPaired(), ServerTooOld())) {
            watch("j1")
            pc.failure = error
            assertEquals(Result.DONE, runner.run())
            assertTrue(watched().isEmpty())
        }
        pc.failure = null
        for (now in listOf(null, FakeConvertApi("http://other:8000"))) {
            watch("j1")
            paired = now
            assertEquals(Result.DONE, runner.run())
            assertTrue(watched().isEmpty() && said.isEmpty())
            assertTrue(now == null || now.calls.isEmpty())
        }
    }

    @Test
    fun anOldPcsAnswerAndClearLeaveTheNewPcsListAlone() {
        watch("j1")
        watch("j2", on = "http://other:8000")
        assertNull(store.check(PC, emptyList(), emptyList(), 1))
        store.clear(PC)
        assertEquals(listOf<String?>("j2"), watched())
    }

    @Test
    fun theListSurvivesTheAppAndABadFileIsEmpty() {
        assertTrue(watch("j1"))
        assertFalse(watch("j1")) // nothing new: no job to start
        store.notified(store.list.value.items.single())
        watch("j2")
        assertEquals(store.list.value, WatchStore(file).list.value)
        file.writeText("{")
        assertEquals(WatchList(), WatchStore(file).list.value)
    }

    @Test
    fun theConvertScreenSaysWhatItStartsAndSees() = runTest(main.dispatcher) {
        val told = mutableListOf<String>()
        val vm = ConvertViewModel({ paired }, FakeVoiceMemory(), object : ConversionFollower {
            override fun started(pc: String, file: String, jobId: String?, draftId: String?) {
                told += "started $pc $jobId $draftId"
            }

            override fun seen(pc: String, drafts: List<Draft>, jobs: List<Job>) {
                told += "seen $pc ${jobs.map { it.id }}"
            }
        })
        try {
            vm.resume().also { runCurrent() }.cancel()
            assertEquals(listOf("seen $PC [j1]"), told)
            pc.drafts = listOf(FakeConvertApi.readyDraft("d1"))
            vm.openDialog("d1")
            runCurrent()
            vm.convert()
            runCurrent()
            assertEquals(listOf("started $PC j1 d1", "seen $PC [j1]"), told.drop(1))

            // the old PC's late answer, after pairing with another one
            told.clear()
            val late = pc.hold("drafts")
            val old = vm.resume()
            runCurrent()
            paired = FakeConvertApi("http://other:8000")
            vm.resume()
            runCurrent()
            late.complete(Unit)
            runCurrent()
            old.cancel()
            assertEquals(listOf("seen http://other:8000 [j1]"), told)
        } finally {
            vm.viewModelScope.cancel()
        }
    }
}
