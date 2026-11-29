package app.ebookaudio.ui

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.stringResource
import app.ebookaudio.R
import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.SampleCount
import app.ebookaudio.api.TtsBackend
import app.ebookaudio.api.TtsSettings
import app.ebookaudio.graph
import app.ebookaudio.pairing.Pairing
import kotlinx.coroutines.launch
import java.io.IOException

/**
 * The PC's speech engine and its saved voice samples, like the Settings pop-up on the PC's page (desktop D-049,
 * A-025). Voice downloads per engine stay on the PC's page.
 */
@Composable
fun PcEngineSection(pairing: Pairing?) {
    val graph = LocalContext.current.graph
    val res = LocalResources.current
    val scope = rememberCoroutineScope()
    var api by remember { mutableStateOf<ApiClient?>(null) }
    var tts by remember { mutableStateOf<TtsSettings?>(null) }
    var samples by remember { mutableStateOf<SampleCount?>(null) }
    var message by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    LaunchedEffect(pairing) {
        tts = null
        samples = null
        message = null
        if (pairing == null) return@LaunchedEffect
        try {
            val a = graph.api() ?: return@LaunchedEffect
            api = a
            tts = a.ttsSettings()
            samples = a.voiceSamples()
        } catch (e: IOException) {
            message = res.errorText(e)
        }
    }

    fun run(block: suspend (ApiClient) -> Unit) {
        val a = api ?: return
        busy = true
        message = null
        scope.launch {
            try { block(a) } catch (e: IOException) { message = res.errorText(e) }
            busy = false
        }
    }

    if (pairing == null) {
        Text(stringResource(R.string.pc_engine_not_paired))
        return
    }
    val t = tts
    if (t == null) {
        message?.let { Text(it, color = MaterialTheme.colorScheme.error) } ?: LinearProgressIndicator(Modifier.fillMaxWidth())
        return
    }
    val current = t.backends.firstOrNull { it.id == t.backend }
    val label = { b: TtsBackend ->
        if (b.available) b.name else res.getString(R.string.pc_engine_not_set_up, b.name)
    }
    DropdownField(
        label = stringResource(R.string.pc_engine_label),
        value = current?.let(label) ?: t.backend,
        items = if (t.fixedBy != null || busy) emptyList() else t.backends.map { it.id to label(it) },
        onPick = { id ->
            val b = t.backends.firstOrNull { it.id == id }
            when {
                id == t.backend -> Unit
                // an engine that isn't set up can't be picked; say why (Azure without its key, Piper not installed)
                b != null && !b.available -> message = b.reason ?: res.getString(R.string.pc_engine_not_set_up, b.name)
                // 409 while a conversion runs: the PC's message says so
                else -> run { tts = it.setTts(id) }
            }
        },
        modifier = Modifier.fillMaxWidth(),
    )
    t.fixedBy?.let { Text(stringResource(R.string.pc_engine_fixed, it), style = MaterialTheme.typography.bodySmall) }
    message?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
    // Azure's privacy and cost note, while it is picked or not set up (the PC's page does the same)
    if (t.backends.any { it.noteKey != null && it.id == "azure" && (it.id == t.backend || !it.available) }) {
        Text(stringResource(R.string.pc_engine_azure_note), style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
    Text(stringResource(R.string.pc_engine_more), style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant)
    samples?.let { s ->
        Text(stringResource(R.string.pc_samples, Format.smallSize(s.bytes)))
        if (s.count > 0) OutlinedButton(onClick = { run { samples = it.deleteVoiceSamples() } }, enabled = !busy) {
            Text(stringResource(R.string.pc_samples_delete))
        }
    }
}
