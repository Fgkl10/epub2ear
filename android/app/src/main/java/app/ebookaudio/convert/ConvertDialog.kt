package app.ebookaudio.convert

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.media3.session.MediaController
import app.ebookaudio.R
import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.VoiceLanguage
import app.ebookaudio.graph
import kotlinx.coroutines.launch

/** A ready book to convert in one tap: its detail, the chapters Convert sends, and the voice to start on. */
class QuickConvert(val detail: DraftDetail, val picked: Set<Int>, val voice: String, val speed: Double)

/**
 * The voice for one ready book, picked when Convert is tapped (A-025): Language ▸ Voice ▸ ▶ ▸ Speed, starting where
 * Review would (the book's voice, else the last one picked for its language). A voice in another language than the
 * book's, or one that would mix voices in the book, asks before converting.
 */
@Composable
fun ConvertDialog(
    q: QuickConvert,
    languages: List<VoiceLanguage>,
    api: ApiClient?,
    sample: SamplePlayer,
    book: MediaController?,
    onDismiss: () -> Unit,
    onConvert: (voice: String, speed: Double) -> Unit,
) {
    val graph = LocalContext.current.graph
    val scope = rememberCoroutineScope()
    var voice by remember { mutableStateOf(q.voice) }
    var speed by remember { mutableDoubleStateOf(q.speed) }
    var askAnyway by remember { mutableStateOf<List<String>?>(null) }

    fun keep(v: String, s: Double) {
        voice = v
        speed = s
        scope.launch { graph.settings.rememberConvertVoice(ConvertRules.languageOf(languages, v), v, s) }
    }

    val warnings = convertWarnings(q.detail, q.picked, voice, speed, languages)
    AlertDialog(
        onDismissRequest = { sample.stop(); onDismiss() },
        title = { Text(q.detail.file, maxLines = 2, overflow = TextOverflow.Ellipsis) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                VoiceAndSpeed(languages, voice, speed, { keep(it, speed) }, { keep(voice, it) }, api, sample, book)
                warnings.forEach {
                    Text(it, color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = {
            Button(onClick = {
                if (warnings.isEmpty()) { sample.stop(); onConvert(voice, speed) } else askAnyway = warnings
            }, enabled = voice.isNotBlank()) {
                Text(approveText(ConvertRules.approveLabel(q.detail, q.picked)))
            }
        },
        dismissButton = { TextButton(onClick = { sample.stop(); onDismiss() }) { Text(stringResource(R.string.cancel)) } },
    )
    askAnyway?.let { w ->
        ConvertAnyway(w, onYes = { askAnyway = null; sample.stop(); onConvert(voice, speed) }, onNo = { askAnyway = null })
    }
}
