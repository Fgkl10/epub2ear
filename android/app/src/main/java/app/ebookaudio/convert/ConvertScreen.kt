package app.ebookaudio.convert

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.media3.session.MediaController
import app.ebookaudio.R
import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftStage
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.Info
import app.ebookaudio.api.Job
import app.ebookaudio.api.JobStatus
import app.ebookaudio.api.NotPaired
import app.ebookaudio.api.ServerTooOld
import app.ebookaudio.graph
import app.ebookaudio.library.Message
import app.ebookaudio.ui.errorText
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.IOException

/**
 * What the PC is cleaning and converting, in the web page's order (desktop D-049, A-025): books cleaning, books ready
 * to convert (Convert opens a voice dialog), books converting or converted, and the conversions' progress.
 * Polls every 2 s while shown (A-011).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ConvertScreen(
    book: MediaController?,
    onAdd: () -> Unit,
    onReview: (String) -> Unit,
    onListen: (String) -> Unit,
    onSettings: () -> Unit,
    onPair: () -> Unit,
) {
    val context = LocalContext.current
    val res = LocalResources.current
    val graph = context.graph
    val scope = rememberCoroutineScope()
    val sample = rememberSamplePlayer()
    var api by remember { mutableStateOf<ApiClient?>(null) }
    var info by remember { mutableStateOf<Info?>(null) }
    var dialog by remember { mutableStateOf<QuickConvert?>(null) } // the voice dialog of a Convert tap
    var drafts by remember { mutableStateOf<List<Draft>?>(null) }
    var jobs by remember { mutableStateOf<List<Job>>(emptyList()) }
    var error by remember { mutableStateOf<String?>(null) }
    var notPaired by remember { mutableStateOf(false) }
    var tooOld by remember { mutableStateOf(false) } // the PC must be updated first (A-028): nothing is loading
    var confirm by remember { mutableStateOf<Confirm?>(null) }
    var starting by remember { mutableStateOf(emptySet<String>()) } // drafts whose Convert is on its way

    suspend fun refresh() {
        try {
            val a = api ?: graph.api().also { api = it }
            if (a == null) { notPaired = true; return }
            jobs = a.jobs()
            drafts = a.drafts()
            error = null
            tooOld = false
        } catch (e: NotPaired) {
            notPaired = true
        } catch (e: ServerTooOld) {
            tooOld = true
            error = res.errorText(e)
        } catch (e: IOException) {
            error = res.getString(R.string.convert_cant_reach, api?.baseUrl.orEmpty())
        }
    }

    LifecycleResumeEffect(Unit) {
        info = null // the PC's voices are read again: the speech engine may have changed in Settings
        val poll = scope.launch { while (isActive) { refresh(); delay(2_000) } }
        onPauseOrDispose { poll.cancel() }
    }

    fun act(block: suspend (ApiClient) -> Unit) {
        val a = api ?: return
        scope.launch {
            try { block(a) } catch (e: IOException) { error = res.errorText(e) }
            refresh()
        }
    }

    /** Approves the dialog's book, with its chapters and the voice picked there. */
    fun approve(q: QuickConvert, v: String, s: Double) {
        val a = api ?: return
        val id = q.detail.id
        starting = starting + id
        scope.launch {
            try { a.approve(id, v, s, q.picked.sorted()) } catch (e: IOException) { error = res.errorText(e) }
            refresh()
            starting = starting - id
        }
    }

    /** Convert on a ready book: opens the voice dialog, starting where Review would (A-025). */
    fun quickConvert(d: Draft) {
        val a = api ?: return
        starting = starting + d.id
        scope.launch {
            try {
                val i = info ?: a.info().also { info = it }
                val detail = a.draft(d.id)
                val saved = graph.settings.convertVoice()
                dialog = QuickConvert(detail, detail.defaultChapters.toSet(),
                    ConvertRules.startVoiceFor(detail, i.languages, saved.voices), detail.startSpeed ?: saved.speed)
            } catch (e: IOException) {
                error = res.errorText(e)
            }
            starting = starting - d.id
        }
    }

    Scaffold(
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.convert_title)) },
                actions = {
                    IconButton(onClick = onSettings) { Icon(Icons.Filled.Settings, stringResource(R.string.settings)) }
                },
            )
        },
        floatingActionButton = {
            if (!notPaired) ExtendedFloatingActionButton(onClick = onAdd, icon = { Icon(Icons.Filled.Add, null) },
                text = { Text(stringResource(R.string.add_book)) })
        },
    ) { padding ->
        if (notPaired) {
            Column(Modifier.padding(padding).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(stringResource(R.string.convert_pair_hint))
                OutlinedButton(onClick = onPair) { Text(stringResource(R.string.pair_with_pc)) }
            }
            return@Scaffold
        }
        val cancelText = stringResource(R.string.confirm_cancel_conversion)
        val discardText = stringResource(R.string.confirm_discard_draft)
        val cleaningTitle = stringResource(R.string.cleaning_title)
        val cleaningEmpty = stringResource(R.string.cleaning_empty)
        val convertingTitle = stringResource(R.string.converting_title)
        val convertingEmpty = stringResource(R.string.converting_empty)
        val progressTitle = stringResource(R.string.conversion_progress)
        val noRunning = stringResource(R.string.no_conversions)
        val readyEmpty = stringResource(R.string.ready_empty)
        val all = drafts
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(bottom = 88.dp)) {
            error?.let { item { Message(it, isError = true) } }
            if (all == null) {
                if (!tooOld) item { LinearProgressIndicator(Modifier.fillMaxWidth().padding(16.dp)) }
                return@LazyColumn
            }
            val cleaning = all.filter { it.stage == DraftStage.CLEANING }
            section("cleaning", cleaningTitle, cleaning.isEmpty(), cleaningEmpty)
            items(cleaning, key = { "draft-" + it.id }) { d ->
                DraftCard(d, onReview, onListen, onCancel = {},
                    onDiscard = { confirm = Confirm(discardText) { it.discardDraft(d.id) } })
            }

            val ready = all.filter { it.stage == DraftStage.READY }
            val readyTitle = res.getString(R.string.ready_title, ready.size)
            section("ready", readyTitle, ready.isEmpty(), readyEmpty)
            items(ready, key = { "draft-" + it.id }) { d ->
                DraftCard(d, onReview, onListen, onCancel = {},
                    onDiscard = { confirm = Confirm(discardText) { it.discardDraft(d.id) } },
                    onConvert = { quickConvert(d) },
                    convertEnabled = d.id !in starting)
            }

            val converting = all.filter { it.stage == DraftStage.CONVERTING }
            section("converting", convertingTitle, converting.isEmpty(), convertingEmpty)
            items(converting, key = { "draft-" + it.id }) { d ->
                DraftCard(d, onReview, onListen,
                    onCancel = { confirm = Confirm(cancelText) { it.cancelDraft(d.id) } },
                    onDiscard = { confirm = Confirm(discardText) { it.discardDraft(d.id) } })
            }

            val visible = jobs.filter { it.visible }
            section("progress", progressTitle, visible.isEmpty(), noRunning)
            items(visible, key = { "job-" + it.id }) { j ->
                JobCard(j, onCancel = {
                    confirm = Confirm(cancelText) { it.cancelJob(j.id) }
                })
            }
        }
    }

    dialog?.let { q ->
        ConvertDialog(q, info?.languages.orEmpty(), api, sample, book, onDismiss = { dialog = null },
            onConvert = { v, s -> dialog = null; approve(q, v, s) })
    }

    confirm?.let { c ->
        AlertDialog(
            onDismissRequest = { confirm = null },
            text = { Text(c.text) },
            confirmButton = {
                TextButton(onClick = { confirm = null; act { c.action(it) } }) { Text(stringResource(R.string.yes)) }
            },
            dismissButton = { TextButton(onClick = { confirm = null }) { Text(stringResource(R.string.no)) } },
        )
    }
}

/** A question before an action on the PC. */
private class Confirm(val text: String, val action: suspend (ApiClient) -> Unit)

private fun LazyListScope.section(key: String, title: String, empty: Boolean, emptyText: String) {
    item(key = "title-$key") {
        Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(16.dp, 16.dp, 16.dp, 4.dp))
    }
    if (empty) item(key = "empty-$key") { Message(emptyText) }
}

@Composable
private fun JobCard(j: Job, onCancel: () -> Unit) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(j.file, style = MaterialTheme.typography.titleSmall)
            val pct = if (j.total > 0) 100f * j.done / j.total else 0f
            val status = jobStatusText(j.status)
            Text(if (j.total > 0) status + " · " + stringResource(R.string.job_progress, j.done, j.total, "%.1f".format(pct))
                else status, style = MaterialTheme.typography.bodySmall)
            if (j.status == JobStatus.RUNNING) LinearProgressIndicator(progress = { pct / 100 }, modifier = Modifier.fillMaxWidth())
            val note = j.error ?: j.message
            if (note.isNotBlank()) Text(note, style = MaterialTheme.typography.bodySmall,
                color = if (j.error != null) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
            if (j.actions.cancel) TextButton(onClick = onCancel) { Text(stringResource(R.string.cancel)) }
        }
    }
}

/** A draft; a ready one ([onConvert] set) has the one-tap Convert button first. */
@Composable
private fun DraftCard(
    d: Draft,
    onReview: (String) -> Unit,
    onListen: (String) -> Unit,
    onCancel: () -> Unit,
    onDiscard: () -> Unit,
    onConvert: (() -> Unit)? = null,
    convertEnabled: Boolean = false,
) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(d.file, style = MaterialTheme.typography.titleSmall)
            val parts = mutableListOf(statusText(ConvertRules.statusLabel(d)))
            if (d.chapters > 0) {
                parts += stringResource(R.string.draft_chapters, d.chapters)
                if (d.checks > 0) parts += stringResource(R.string.draft_checks, d.checks)
            }
            if (d.stage == DraftStage.CONVERTING && d.voice.isNotBlank()) parts += d.voice
            Text(parts.joinToString(" · "), style = MaterialTheme.typography.bodySmall)
            if (d.status == DraftStatus.CLEANING && d.total > 0) {
                LinearProgressIndicator(progress = { d.done.toFloat() / d.total }, modifier = Modifier.fillMaxWidth())
            }
            val note = d.error ?: d.message
            if (note.isNotBlank() && d.stage != DraftStage.READY) Text(note, style = MaterialTheme.typography.bodySmall,
                color = if (d.error != null) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
            val nothingNew = onConvert != null && !d.actions.convert
            if (nothingNew) Text(stringResource(R.string.nothing_new), style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                if (onConvert != null) Button(onClick = onConvert, enabled = convertEnabled && !nothingNew) {
                    Text(stringResource(R.string.convert))
                }
                if (d.actions.cancel) TextButton(onClick = onCancel) { Text(stringResource(R.string.cancel)) }
                if (d.actions.review) TextButton(onClick = { onReview(d.id) }) {
                    Text(stringResource(if (d.status == DraftStatus.DONE) R.string.review_again else R.string.review))
                }
                if (d.actions.listen && d.bookId != null) TextButton(onClick = { onListen(d.bookId) }) {
                    Text(stringResource(R.string.listen))
                }
                if (d.actions.discard) TextButton(onClick = onDiscard) { Text(stringResource(R.string.discard)) }
            }
        }
    }
}
