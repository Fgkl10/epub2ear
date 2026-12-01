package app.ebookaudio.download

import app.ebookaudio.api.ApiError
import app.ebookaudio.api.BadAnswer
import app.ebookaudio.api.NotPaired
import java.io.IOException

/** Moving a background job's chapters to the download list: one queued before A-027, or from a notice (A-036). */
object OldDownloads {
    enum class Result { MOVED, RETRY, GIVE_UP }

    /**
     * Runs [move], which asks the PC for the book and queues its chapters. Until then the chapters are only in the
     * old job, so giving up loses them with nothing to see or retry. It doesn't look at the number of attempts, which
     * includes the older app's: while the PC can't be reached, it always tries again.
     */
    suspend fun move(move: suspend () -> Unit): Result = try {
        move()
        Result.MOVED
    } catch (_: NotPaired) {
        Result.GIVE_UP
    } catch (e: ApiError) {
        if (e.code == 404) Result.GIVE_UP else Result.RETRY // 404: the book was deleted from the PC
    } catch (_: BadAnswer) {
        Result.GIVE_UP
    } catch (_: IOException) {
        Result.RETRY
    } catch (_: IllegalArgumentException) { // other bad data
        Result.GIVE_UP
    }
}
