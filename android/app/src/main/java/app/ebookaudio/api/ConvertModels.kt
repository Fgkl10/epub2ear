package app.ebookaudio.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonPrimitive

/*
 * The conversion side of the API (desktop/server/api.py: drafts and jobs), used by the Convert tab (M4b).
 * The fields with no default (actions, default_chapters, visible) came with desktop D-057: a PC without them is too
 * old for the Convert tab, and ApiClient throws ServerTooOld (A-028).
 */

/** What can be done with a draft now, worked out by the PC: the buttons to show. */
@Serializable
data class DraftActions(
    /** One-tap Convert: ready, with something new to convert. */
    val convert: Boolean,
    /** Review's Approve, for any chapters. */
    val approve: Boolean,
    val cancel: Boolean,
    val review: Boolean,
    val listen: Boolean,
    val discard: Boolean,
)

@Serializable
data class JobActions(val cancel: Boolean)

@Serializable
data class Draft(
    val id: String,
    val file: String = "",
    val status: DraftStatus = DraftStatus.UNKNOWN,
    val stage: DraftStage = DraftStage.UNKNOWN,
    val actions: DraftActions,
    /** The chapters (1-based) a conversion takes unless the user picks others. */
    @SerialName("default_chapters") val defaultChapters: List<Int>,
    val message: String = "",
    /** Progress while cleaning (scanned pages read). */
    val done: Int = 0,
    val total: Int = 0,
    val auto: Boolean = false,
    val voice: String = "",
    val speed: Double = 1.0,
    val ocr: String = "auto",
    /** The language the scan is read in, "en" or "zh" (desktop D-054). */
    @SerialName("ocr_lang") val ocrLang: String = "en",
    val error: String? = null,
    val created: Double = 0.0,
    val chapters: Int = 0,
    val checks: Int = 0,
    @SerialName("job_id") val jobId: String? = null,
    @SerialName("book_id") val bookId: String? = null,
    /** 1-based chapters already in the library book with this text. */
    val converted: List<Int> = emptyList(),
)

/** The cleaning report. The server sends pairs as JSON arrays: chapters [title, characters], removed [reason, text]. */
@Serializable
data class Report(
    val source: String = "",
    val method: String = "",
    /** "en" or "zh", detected from the text (desktop D-042). */
    val language: String = "en",
    @SerialName("chapters") val chapterPairs: List<JsonArray> = emptyList(),
    @SerialName("removed") val removedPairs: List<JsonArray> = emptyList(),
    val unconfirmed: List<String> = emptyList(),
    val notes: List<String> = emptyList(),
    val checks: List<String> = emptyList(),
) {
    /** (title, characters) per chapter. */
    val chapters: List<Pair<String, Int>>
        get() = chapterPairs.map { it[0].jsonPrimitive.content to (it.getOrNull(1)?.jsonPrimitive?.intOrNull ?: 0) }

    /** "reason: first characters" per removed part. */
    val removed: List<String>
        get() = removedPairs.map { it.joinToString(": ") { e -> e.jsonPrimitive.content } }
}

@Serializable
data class DraftDetail(
    val id: String,
    val file: String = "",
    val status: DraftStatus = DraftStatus.UNKNOWN,
    val actions: DraftActions,
    @SerialName("default_chapters") val defaultChapters: List<Int>,
    val voice: String = "",
    val speed: Double = 1.0,
    @SerialName("book_id") val bookId: String? = null,
    val converted: List<Int> = emptyList(),
    val report: Report? = null,
    /** The library book's voice and speed (latest conversion), or null. */
    @SerialName("book_voice") val bookVoice: String? = null,
    @SerialName("book_speed") val bookSpeed: Double? = null,
    /** Where the voice picker starts; null: ask for a voice with the ones remembered on this phone. */
    @SerialName("start_voice") val startVoice: String? = null,
    @SerialName("start_speed") val startSpeed: Double? = null,
)

@Serializable
data class DraftChapter(val index: Int, val title: String, val paragraphs: List<String> = emptyList())

@Serializable
data class Job(
    val id: String,
    val file: String = "",
    val voice: String = "",
    val speed: Double = 1.0,
    val status: JobStatus = JobStatus.UNKNOWN,
    val actions: JobActions,
    /** Worth showing: not ended, failed, or recent (by the PC's clock). */
    val visible: Boolean,
    /** Sentences made so far, of [total] (0 until known). */
    val done: Int = 0,
    val total: Int = 0,
    val message: String = "",
    @SerialName("book_id") val bookId: String? = null,
    val error: String? = null,
    val created: Double = 0.0,
    @SerialName("draft_id") val draftId: String? = null,
    /** The chapters (1-based) it converts. Null: all of them, or a PC older than A-036. */
    val chapters: List<Int>? = null,
)

@Serializable
data class DraftCreated(@SerialName("draft_id") val draftId: String, @SerialName("job_id") val jobId: String? = null)

@Serializable
data class JobCreated(@SerialName("job_id") val jobId: String)

/** The voice a picker shows for a language, and that language: the PC's first one when it doesn't have the asked one. */
@Serializable
data class StartVoice(val language: String, val voice: String)

@Serializable
data class ApproveRequest(val voice: String, val speed: Double, val chapters: List<Int>)
