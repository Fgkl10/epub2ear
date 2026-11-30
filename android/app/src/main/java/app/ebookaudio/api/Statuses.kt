package app.ebookaudio.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/*
 * The PC's values (desktop/server/status.py, desktop D-057), compared with it by tests/test_rules.py. A value from a
 * newer PC reads as UNKNOWN. What a status allows comes from the PC too: DraftActions and JobActions.
 */

@Serializable
enum class DraftStatus {
    @SerialName("cleaning") CLEANING,
    @SerialName("review") REVIEW,
    @SerialName("queued") QUEUED,
    @SerialName("converting") CONVERTING,
    @SerialName("done") DONE,
    @SerialName("error") ERROR,
    UNKNOWN,
}

/** The Convert screen's list a draft is in. */
@Serializable
enum class DraftStage {
    /** Still cleaning, or failed. */
    @SerialName("cleaning") CLEANING,
    @SerialName("ready") READY,
    /** Converting or converted. */
    @SerialName("converting") CONVERTING,
    UNKNOWN,
}

@Serializable
enum class JobStatus {
    @SerialName("queued") QUEUED,
    @SerialName("running") RUNNING,
    @SerialName("done") DONE,
    @SerialName("error") ERROR,
    @SerialName("cancelled") CANCELLED,
    UNKNOWN,
}

/** The error codes the app acts on ([ApiError.errorCode]); it only shows the others' messages. */
object ErrorCodes {
    /** An upload to convert as it is, but it isn't a cleaned book: offer to clean it. */
    const val NOT_CLEANED = "not_cleaned"
}
