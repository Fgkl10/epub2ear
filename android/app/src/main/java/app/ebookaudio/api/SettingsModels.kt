package app.ebookaudio.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** The PC's settings the phone's Settings screen shows (A-025): its speech engine and its saved voice samples. */

/** One speech engine the PC knows (desktop D-045). [available] false, with [reason]: it can't be used now. */
@Serializable
data class TtsBackend(
    val id: String,
    val name: String = id,
    val available: Boolean = true,
    val reason: String? = null,
    /** A note the PC's page shows for this engine (Azure: privacy and cost, desktop D-052); the app has its own text. */
    @SerialName("note_key") val noteKey: String? = null,
)

/** GET /settings/tts: the engine in use, the choices, and what fixed it at the PC's start ("--tts", or null). */
@Serializable
data class TtsSettings(
    val backend: String,
    val backends: List<TtsBackend> = emptyList(),
    @SerialName("fixed_by") val fixedBy: String? = null,
)

@Serializable
data class TtsChoice(val backend: String)

/** GET /voices/samples: the voice samples kept on the PC (desktop D-047). */
@Serializable
data class SampleCount(val count: Int = 0, val bytes: Long = 0)
