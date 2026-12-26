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
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.media3.session.MediaController
import app.ebookaudio.R
import app.ebookaudio.api.ConvertApi

/**
 * The voice for one ready book, picked when Convert is tapped (A-025): Language ▸ Voice ▸ ▶ ▸ Speed, starting where
 * Review would (the book's voice, else the last one picked for its language). A voice in another language than the
 * book's, or one that would mix voices in the book, asks before converting. What is picked is in [q] (A-029).
 */
@Composable
fun ConvertDialog(
    q: QuickConvert,
    api: ConvertApi?,
    sample: SamplePlayer,
    book: MediaController?,
    onLanguage: (String) -> Unit,
    onPick: (voice: String, speed: Double) -> Unit,
    onAskAnyway: (Boolean) -> Unit,
    onDismiss: () -> Unit,
    onConvert: () -> Unit,
) {
    val warnings = convertWarnings(q.detail, q.picked, q.voice, q.speed, q.languages)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(q.detail.file, maxLines = 2, overflow = TextOverflow.Ellipsis) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                VoiceAndSpeed(q.languages, q.voice, q.speed, onLanguage, { onPick(it, q.speed) }, { onPick(q.voice, it) },
                    api, sample, book)
                warnings.forEach {
                    Text(it, color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = {
            Button(onClick = { if (warnings.isEmpty()) onConvert() else onAskAnyway(true) },
                enabled = q.voice.isNotBlank() && !q.choosing) {
                Text(approveText(ConvertRules.approveLabel(q.detail, q.picked)))
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.cancel)) } },
    )
    if (q.askAnyway) ConvertAnyway(warnings, onYes = onConvert, onNo = { onAskAnyway(false) })
}
