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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.media3.session.MediaController
import app.ebookaudio.R
import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftStage
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.Job
import app.ebookaudio.api.JobStatus
import app.ebookaudio.library.Message
import app.ebookaudio.ui.UiError
import app.ebookaudio.ui.convertViewModel
import app.ebookaudio.ui.errorText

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
    vm: ConvertViewModel = convertViewModel(),
) {
    val res = LocalResources.current
    val sample = rememberSamplePlayer()
    val s by vm.uiState.collectAsStateWithLifecycle()

    LifecycleResumeEffect(vm) {
        val polling = vm.resume()
        onPauseOrDispose { polling.cancel() }
    }
    val noDialog = s.dialog == null
    LaunchedEffect(noDialog) { if (noDialog) sample.stop() } // however the dialog closed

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
            if (!s.notPaired) ExtendedFloatingActionButton(onClick = onAdd, icon = { Icon(Icons.Filled.Add, null) },
                text = { Text(stringResource(R.string.add_book)) })
        },
    ) { padding ->
        if (s.notPaired) {
            Column(Modifier.padding(padding).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(stringResource(R.string.convert_pair_hint))
                OutlinedButton(onClick = onPair) { Text(stringResource(R.string.pair_with_pc)) }
            }
            return@Scaffold
        }
        val errorText = when (val e = s.error) {
            is UiError.Failed -> res.errorText(e.cause)
            is UiError.CantReach -> stringResource(R.string.convert_cant_reach, e.baseUrl)
            null -> null
        }
        val actionErrorText = s.actionError?.let { res.errorText(it) }
        val cleaningTitle = stringResource(R.string.cleaning_title)
        val cleaningEmpty = stringResource(R.string.cleaning_empty)
        val convertingTitle = stringResource(R.string.converting_title)
        val convertingEmpty = stringResource(R.string.converting_empty)
        val progressTitle = stringResource(R.string.conversion_progress)
        val noRunning = stringResource(R.string.no_conversions)
        val readyEmpty = stringResource(R.string.ready_empty)
        val all = s.drafts
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(bottom = 88.dp)) {
            listOfNotNull(actionErrorText, errorText).distinct().forEach { item { Message(it, isError = true) } }
            if (all == null) {
                if (!s.tooOld) item { LinearProgressIndicator(Modifier.fillMaxWidth().padding(16.dp)) }
                return@LazyColumn
            }
            val cleaning = all.filter { it.stage == DraftStage.CLEANING }
            section("cleaning", cleaningTitle, cleaning.isEmpty(), cleaningEmpty)
            items(cleaning, key = { "draft-" + it.id }) { d ->
                DraftCard(d, onReview, onListen, onCancel = {},
                    onDiscard = { vm.ask(ConfirmAction.DiscardDraft(d.id)) })
            }

            val ready = all.filter { it.stage == DraftStage.READY }
            val readyTitle = res.getString(R.string.ready_title, ready.size)
            section("ready", readyTitle, ready.isEmpty(), readyEmpty)
            items(ready, key = { "draft-" + it.id }) { d ->
                DraftCard(d, onReview, onListen, onCancel = {},
                    onDiscard = { vm.ask(ConfirmAction.DiscardDraft(d.id)) },
                    onConvert = { vm.openDialog(d.id) },
                    convertEnabled = d.id !in s.starting)
            }

            val converting = all.filter { it.stage == DraftStage.CONVERTING }
            section("converting", convertingTitle, converting.isEmpty(), convertingEmpty)
            items(converting, key = { "draft-" + it.id }) { d ->
                DraftCard(d, onReview, onListen,
                    onCancel = { vm.ask(ConfirmAction.CancelDraft(d.id)) },
                    onDiscard = { vm.ask(ConfirmAction.DiscardDraft(d.id)) })
            }

            val visible = s.jobs.filter { it.visible }
            section("progress", progressTitle, visible.isEmpty(), noRunning)
            items(visible, key = { "job-" + it.id }) { j ->
                JobCard(j, onCancel = { vm.ask(ConfirmAction.CancelJob(j.id)) })
            }
        }
    }

    s.dialog?.let { q ->
        ConvertDialog(q, s.api, sample, book, onLanguage = vm::pickLanguage, onPick = vm::pickVoice, onAskAnyway = vm::askAnyway,
            onDismiss = vm::dismissDialog, onConvert = vm::convert)
    }

    s.confirm?.let { action ->
        AlertDialog(
            onDismissRequest = vm::dismissConfirm,
            text = {
                Text(when (action) {
                    is ConfirmAction.DiscardDraft -> stringResource(R.string.confirm_discard_draft)
                    is ConfirmAction.CancelDraft, is ConfirmAction.CancelJob ->
                        stringResource(R.string.confirm_cancel_conversion)
                })
            },
            confirmButton = { TextButton(onClick = vm::confirm) { Text(stringResource(R.string.yes)) } },
            dismissButton = { TextButton(onClick = vm::dismissConfirm) { Text(stringResource(R.string.no)) } },
        )
    }
}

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
