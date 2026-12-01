package app.ebookaudio.convert

import app.ebookaudio.api.ConvertApi
import app.ebookaudio.api.NotPaired
import app.ebookaudio.api.ServerTooOld
import kotlinx.coroutines.delay
import java.io.IOException

/** Shows what [ConversionRunner] finds. */
interface ConversionNotices {
    fun progress(progress: WatchProgress)
    fun ended(conversion: EndedConversion)
}

/**
 * Follows the watched conversions on the PC until none is left (A-036). [connect] gives the paired PC.
 */
class ConversionRunner(
    private val store: WatchStore,
    private val connect: suspend () -> ConvertApi?,
    private val notices: ConversionNotices,
    private val now: () -> Long = System::currentTimeMillis,
) {
    enum class Result { DONE, RETRY }

    companion object {
        const val POLL_MS = 30_000L

        /**
         * Failed checks in a row before the job ends and is tried again later. A few are worth waiting for: in the
         * background, Android 12+ doesn't let the next try be a foreground job.
         */
        const val MAX_FAILURES = 5

        /** With no answer for this long, the list is dropped. */
        const val GIVE_UP_MS = 24 * 60 * 60 * 1000L
    }

    suspend fun run(): Result {
        var failures = 0
        while (true) {
            val list = store.list.value // read again each time: conversions are added while this runs
            if (list.items.isEmpty()) return Result.DONE
            val api = connect()
            if (api == null || api.baseUrl != list.pc) { // unpaired, or paired with another PC
                store.clear(list.pc)
                continue
            }
            try {
                val drafts = api.drafts() // before the jobs: see ConversionWatch.check
                val jobs = api.jobs()
                failures = 0
                val check = store.check(list.pc, drafts, jobs, now()) ?: continue
                for (conversion in check.ended) {
                    notices.ended(conversion)
                    store.notified(conversion.item) // only now: closing the app before this can't lose the notice
                }
                check.progress?.let(notices::progress)
            } catch (_: NotPaired) {
                store.clear(list.pc)
                continue
            } catch (_: ServerTooOld) {
                store.clear(list.pc)
                continue
            } catch (_: IOException) {
                if (now() - list.lastAnswerMs >= GIVE_UP_MS) {
                    store.clear(list.pc)
                    continue
                }
                if (++failures >= MAX_FAILURES) return Result.RETRY
            }
            if (store.list.value.items.isNotEmpty()) delay(POLL_MS)
        }
    }
}
