package app.ebookaudio.convert

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import app.ebookaudio.api.ConvertApi
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.settings.ConvertVoice
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import java.io.IOException

/*
 * Which voice a picker shows (A-037). The PC decides (desktop D-078); this phone only sends the voices it remembers.
 */

/** The voice for [lang], from the PC. It picks the one in [saved] that speaks the language. */
suspend fun ConvertApi.startVoice(lang: String, saved: ConvertVoice): String =
    startVoice(lang, saved.voices.values.toList()).voice

/** The voice a conversion of [d] starts on, in Review and in Convert's dialog: a library book's own (A-028) first. */
suspend fun ConvertApi.startVoiceFor(d: DraftDetail, saved: ConvertVoice): String =
    d.startVoice ?: startVoice(d.report?.language ?: "en", saved)

/** Asks the PC for the voice when another language is picked on a screen. Only the last question's answer counts. */
class LanguageChange(private val scope: CoroutineScope) {
    private var job: Job? = null

    /** The PC hasn't answered yet. */
    var waiting by mutableStateOf(false)
        private set

    fun ask(api: ConvertApi, lang: String, saved: suspend () -> ConvertVoice, onError: (IOException) -> Unit,
            onVoice: (String) -> Unit) {
        job?.cancel()
        waiting = true
        job = scope.launch {
            try {
                onVoice(api.startVoice(lang, saved()))
            } catch (e: IOException) {
                onError(e)
            }
            waiting = false
        }
    }

    /** A voice was picked by hand: a late answer doesn't replace it. */
    fun cancel() {
        job?.cancel()
        waiting = false
    }
}
