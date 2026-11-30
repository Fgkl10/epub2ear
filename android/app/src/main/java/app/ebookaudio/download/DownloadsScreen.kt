package app.ebookaudio.download

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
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
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.ebookaudio.R
import app.ebookaudio.graph
import app.ebookaudio.library.Message
import app.ebookaudio.ui.Format

/** The download list (A-027): every chapter that is downloading, waiting or failed, by book. Works offline. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DownloadsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val graph = context.graph
    val items by graph.queue.items.collectAsState()
    val runningFlow = remember { Downloads.running(context) }
    val running by runningFlow.collectAsState(true)
    var confirmCancel by rememberSaveable { mutableStateOf(false) }
    val nextId = items.firstOrNull { it.waiting }?.id

    Scaffold(
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.downloads)) },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.back)) }
                },
            )
        },
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            if (items.isEmpty()) {
                Message(stringResource(R.string.downloads_empty))
                return@Column
            }
            FlowRow(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = { confirmCancel = true }) { Text(stringResource(R.string.cancel_all)) }
                if (items.any { !it.waiting }) {
                    OutlinedButton(onClick = { Downloads.retry(context) }) { Text(stringResource(R.string.retry_all_failed)) }
                }
            }
            LazyColumn(Modifier.weight(1f)) {
                items.groupBy { it.bookId }.forEach { (bookId, chapters) ->
                    item(key = "book-$bookId") {
                        Text(chapters.first().bookTitle, Modifier.padding(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 4.dp),
                            style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                    items(chapters, key = { it.id }) { item ->
                        DownloadRow(item, waitingForNetwork = !running && item.id == nextId)
                    }
                }
            }
        }
    }

    if (confirmCancel) {
        AlertDialog(
            onDismissRequest = { confirmCancel = false },
            title = { Text(stringResource(R.string.cancel_all_title)) },
            text = { Text(stringResource(R.string.cancel_all_text)) },
            confirmButton = {
                TextButton(onClick = { confirmCancel = false; Downloads.remove(context) { true } }) {
                    Text(stringResource(R.string.cancel_all))
                }
            },
            dismissButton = { TextButton(onClick = { confirmCancel = false }) { Text(stringResource(R.string.back)) } },
        )
    }
}

@Composable
private fun DownloadRow(item: QueueItem, waitingForNetwork: Boolean) {
    val context = LocalContext.current
    Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 4.dp, top = 4.dp, bottom = 4.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("${item.number}. ${item.title}", maxLines = 2, overflow = TextOverflow.Ellipsis)
            val failure = item.failure
            if (failure != null) {
                Text(failureText(failure, item.detail), style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error)
            } else {
                Progress(item, waitingForNetwork)
            }
        }
        if (!item.waiting) {
            IconButton(onClick = { Downloads.retry(context) { it.id == item.id } }) {
                Icon(Icons.Filled.Refresh, stringResource(R.string.retry_download))
            }
        }
        IconButton(onClick = { Downloads.remove(context) { it.id == item.id } }) {
            Icon(Icons.Filled.Close, stringResource(R.string.remove_download))
        }
    }
}

/** Reads the progress itself, so only this part is redrawn as bytes arrive. */
@Composable
private fun Progress(item: QueueItem, waitingForNetwork: Boolean) {
    val active by LocalContext.current.graph.runner.active.collectAsState()
    val a = active?.takeIf { it.item.id == item.id }
    if (a != null && a.totalBytes > 0) {
        val part = (a.doneBytes.toFloat() / a.totalBytes).coerceIn(0f, 1f)
        LinearProgressIndicator(progress = { part }, modifier = Modifier.fillMaxWidth())
        Text(stringResource(R.string.download_bytes, Format.size(a.doneBytes), Format.size(a.totalBytes), (part * 100).toInt()),
            style = MaterialTheme.typography.bodySmall)
    } else if (a != null) {
        LinearProgressIndicator(Modifier.fillMaxWidth())
    } else {
        Text(stringResource(if (waitingForNetwork) R.string.waiting_network else R.string.download_waiting),
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun failureText(failure: Failure, detail: String?): String = when (failure) {
    Failure.NOT_PAIRED -> stringResource(R.string.not_paired_error)
    Failure.GONE -> stringResource(R.string.dl_gone)
    Failure.BAD_DATA -> stringResource(R.string.dl_bad_data)
    Failure.UNREACHABLE, Failure.SERVER ->
        stringResource(R.string.dl_failed, detail ?: stringResource(R.string.cant_reach_pc))
}

/** Opens the download list; the badge counts what is in it. */
@Composable
fun DownloadsButton(onClick: () -> Unit) {
    val items by LocalContext.current.graph.queue.items.collectAsState()
    IconButton(onClick = onClick) {
        BadgedBox(badge = { if (items.isNotEmpty()) Badge { Text("${items.size}") } }) {
            Icon(Icons.Filled.Download, stringResource(R.string.downloads))
        }
    }
}

/** A waiting or downloading chapter's state in the book's chapter list: a clock, or a ring that fills up. */
@Composable
fun QueuedIcon(item: QueueItem) {
    val active by LocalContext.current.graph.runner.active.collectAsState()
    val a = active?.takeIf { it.item.id == item.id }
    Box(Modifier.size(48.dp), contentAlignment = Alignment.Center) {
        if (a == null) {
            Icon(Icons.Filled.Schedule, stringResource(R.string.download_waiting), Modifier.size(20.dp),
                tint = MaterialTheme.colorScheme.onSurfaceVariant)
        } else {
            val label = stringResource(R.string.dl_downloading)
            val modifier = Modifier.size(20.dp).semantics { contentDescription = label }
            if (a.doneBytes > 0 && a.totalBytes > 0) {
                val part = (a.doneBytes.toFloat() / a.totalBytes).coerceIn(0f, 1f)
                CircularProgressIndicator(progress = { part }, modifier = modifier, strokeWidth = 2.dp)
            } else {
                CircularProgressIndicator(modifier = modifier, strokeWidth = 2.dp)
            }
        }
    }
}
