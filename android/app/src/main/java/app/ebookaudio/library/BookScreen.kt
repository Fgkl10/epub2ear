package app.ebookaudio.library

import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Update
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.media3.session.MediaController
import app.ebookaudio.R
import app.ebookaudio.api.BookChapter
import app.ebookaudio.download.DownloadsButton
import app.ebookaudio.download.QueueItem
import app.ebookaudio.download.QueuedIcon
import app.ebookaudio.graph
import app.ebookaudio.player.Playlist
import app.ebookaudio.player.rememberNowPlaying
import app.ebookaudio.ui.Format
import app.ebookaudio.ui.bookViewModel
import app.ebookaudio.ui.errorText
import coil3.compose.AsyncImage

/**
 * One book: play or continue it, download all that is converted, the picked chapters (long press) or one, and see
 * what changed on the PC.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BookScreen(
    bookId: String,
    controller: MediaController?,
    onBack: () -> Unit,
    onPlayer: () -> Unit,
    onDownloads: () -> Unit,
    vm: BookViewModel = bookViewModel(bookId),
) {
    val activity = LocalActivity.current
    val res = LocalResources.current
    val graph = LocalContext.current.graph
    val library = graph.library
    val s by vm.uiState.collectAsStateWithLifecycle()
    val local = s.local
    val server = s.server
    val api = s.api
    val queued = s.queued
    val selecting = s.selecting
    val toGet = s.toGet
    val chosen = s.chosen
    var menu by remember { mutableStateOf(false) }
    val position by remember(bookId) { graph.settings.positionFlow(bookId) }.collectAsState(null)
    val speed by graph.settings.speedFlow.collectAsState(1f)
    val now by rememberNowPlaying(controller)

    LifecycleResumeEffect(vm) {
        val following = vm.resume()
        onPauseOrDispose {
            following.cancel()
            vm.pause(recreating = activity?.isChangingConfigurations == true)
        }
    }
    LaunchedEffect(s.gone) { if (s.gone) onBack() }
    BackHandler(enabled = selecting) { vm.stopSelecting() }

    Scaffold(
        contentWindowInsets = WindowInsets(0),
        topBar = {
            if (selecting) {
                TopAppBar(
                    title = { Text(pluralStringResource(R.plurals.n_selected, chosen.size, chosen.size)) },
                    navigationIcon = {
                        IconButton(onClick = vm::stopSelecting) {
                            Icon(Icons.Filled.Close, stringResource(R.string.stop_selecting))
                        }
                    },
                    actions = {
                        TextButton(onClick = vm::selectAll, enabled = chosen.size < s.selectable.size) {
                            Text(stringResource(R.string.select_all))
                        }
                    },
                )
            } else {
                TopAppBar(
                    title = { Text(server?.title ?: local?.title ?: "", maxLines = 1, overflow = TextOverflow.Ellipsis) },
                    navigationIcon = {
                        IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.back)) }
                    },
                    actions = {
                        DownloadsButton(onDownloads)
                        if (server != null) {
                            IconButton(onClick = { menu = true }) { Icon(Icons.Filled.MoreVert, stringResource(R.string.more)) }
                            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                                DropdownMenuItem(text = { Text(stringResource(R.string.select_chapters)) },
                                    enabled = toGet.isNotEmpty(),
                                    onClick = { menu = false; vm.startSelecting() })
                                DropdownMenuItem(text = { Text(stringResource(R.string.delete_from_pc)) },
                                    onClick = { menu = false; vm.open(BookDialog.DELETE_FROM_PC) })
                            }
                        }
                    },
                )
            }
        },
        bottomBar = {
            if (selecting) {
                Surface(tonalElevation = 3.dp) {
                    Button(
                        onClick = vm::downloadChosen,
                        enabled = chosen.isNotEmpty(),
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                    ) {
                        Text(stringResource(R.string.download_n, chosen.size, Format.size(chosen.sumOf { it.sizeBytes })))
                    }
                }
            }
        },
    ) { padding ->
        val book = server ?: local
        if (book == null) {
            Message(s.serverError?.let { res.errorText(it) } ?: stringResource(R.string.loading),
                isError = s.serverError != null)
            return@Scaffold
        }
        val have = local?.chapters?.associateBy { it.number } ?: emptyMap()
        val onPc = server?.chapters?.associateBy { it.number } ?: emptyMap()
        val numbers = (onPc.keys + have.keys).sorted()

        fun play(chapter: Int?, ms: Long) {
            val c = controller ?: return
            val items = Playlist.items(book, local, library, api)
            Playlist.play(c, items, chapter, ms, speed)
            onPlayer()
        }

        LazyColumn(Modifier.fillMaxSize().padding(padding)) {
            item {
                Row(Modifier.padding(16.dp)) {
                    Surface(Modifier.width(96.dp).height(144.dp).clip(RoundedCornerShape(8.dp)), tonalElevation = 2.dp) {
                        val cover = local?.let { library.cover(it) }
                            ?: book.cover?.let { name -> api?.fileUrl(book.id, name) }
                        if (cover != null) AsyncImage(model = cover, contentDescription = null, contentScale = ContentScale.Crop)
                    }
                    Column(Modifier.padding(start = 16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(book.title, style = MaterialTheme.typography.titleLarge)
                        if (!book.author.isNullOrBlank()) Text(book.author, style = MaterialTheme.typography.bodyMedium)
                        // Without the PC's list the total isn't known: "5 of 5" would look like everything is here
                        Text((if (server != null) {
                                pluralStringResource(R.plurals.chapters_on_phone, numbers.size, have.size, numbers.size)
                            } else {
                                pluralStringResource(R.plurals.n_on_phone, have.size, have.size)
                            }) +
                            (if (local != null) " · ${Format.size(library.sizeBytes(bookId))}" else ""),
                            style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            item {
                FlowRow(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    val p = position
                    Button(onClick = { play(p?.chapter, p?.ms ?: 0) }, enabled = controller != null) {
                        Text(if (p != null) stringResource(R.string.continue_at, p.chapter, Format.clock(p.ms))
                            else stringResource(R.string.play))
                    }
                    if (toGet.isNotEmpty() && !selecting) {
                        OutlinedButton(onClick = { vm.download(toGet) }) {
                            Text(stringResource(R.string.download_all, toGet.size, Format.size(toGet.sumOf { it.sizeBytes })))
                        }
                    }
                    if (queued.any { it.waiting }) {
                        OutlinedButton(onClick = vm::stopDownload) {
                            Text(stringResource(R.string.stop_download))
                        }
                    }
                    if (local != null) {
                        TextButton(onClick = { vm.open(BookDialog.DELETE_FROM_PHONE) }) {
                            Text(stringResource(R.string.delete_from_phone))
                        }
                    }
                }
            }
            item {
                Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                    if (queued.isNotEmpty()) {
                        Text(pluralStringResource(R.plurals.n_in_downloads, queued.size, queued.size),
                            Modifier.fillMaxWidth().clickable(onClick = onDownloads).padding(vertical = 12.dp),
                            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.primary)
                    }
                    s.pcDelete?.let { result ->
                        Text(when (result) {
                            PcDelete.Deleted -> stringResource(R.string.deleted_from_pc)
                            is PcDelete.Failed -> res.errorText(result.cause)
                        }, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.tertiary)
                    }
                    if (server == null && api != null && s.serverError == null && s.pcDelete == null) {
                        Text(stringResource(R.string.loading_chapters), style = MaterialTheme.typography.bodySmall)
                    }
                    if (server == null && s.serverError != null) {
                        Text(stringResource(R.string.pc_out_of_reach),
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                }
            }
            items(numbers, key = { it }) { number ->
                val chapter = onPc[number] ?: have.getValue(number)
                val state = if (server == null) Versions.State.DOWNLOADED else Versions.state(have[number], onPc[number])
                ChapterRow(
                    chapter = chapter,
                    state = state,
                    queued = queued.firstOrNull { it.number == number },
                    playing = now?.bookId == bookId && now?.chapter == number,
                    playable = have.containsKey(number) || server != null,
                    selecting = selecting,
                    selectable = number in s.selectable,
                    selected = number in s.selectable && number in s.picked,
                    onPlay = { play(number, 0) },
                    onToggle = { vm.toggle(number) },
                    onSelect = { vm.startSelecting(number) },
                    onDownload = { vm.download(listOf(chapter)) },
                    onRetry = { vm.retry(number) },
                )
            }
        }
    }

    when (s.dialog) {
        BookDialog.DELETE_FROM_PC -> AlertDialog(
            onDismissRequest = { vm.open(null) },
            title = { Text(stringResource(R.string.delete_from_pc_title)) },
            text = {
                Text(stringResource(R.string.delete_from_pc_text) +
                    if (local != null) " " + stringResource(R.string.copy_stays) else "")
            },
            confirmButton = { TextButton(onClick = vm::deleteFromPc) { Text(stringResource(R.string.delete)) } },
            dismissButton = { TextButton(onClick = { vm.open(null) }) { Text(stringResource(R.string.cancel)) } },
        )
        BookDialog.DELETE_FROM_PHONE -> AlertDialog(
            onDismissRequest = { vm.open(null) },
            title = { Text(stringResource(R.string.delete_from_phone_title)) },
            text = { Text(stringResource(R.string.delete_from_phone_text)) },
            confirmButton = {
                TextButton(onClick = {
                    if (controller?.currentMediaItem?.mediaId?.startsWith("$bookId|") == true) controller.stop()
                    vm.deleteFromPhone()
                }) { Text(stringResource(R.string.delete)) }
            },
            dismissButton = { TextButton(onClick = { vm.open(null) }) { Text(stringResource(R.string.cancel)) } },
        )
        null -> {}
    }
}

@Composable
private fun ChapterRow(
    chapter: BookChapter,
    state: Versions.State,
    queued: QueueItem?,
    playing: Boolean,
    playable: Boolean,
    selecting: Boolean,
    selectable: Boolean,
    selected: Boolean,
    onPlay: () -> Unit,
    onToggle: () -> Unit,
    onSelect: () -> Unit,
    onDownload: () -> Unit,
    onRetry: () -> Unit,
) {
    val tap = if (selecting) {
        Modifier.toggleable(value = selected, enabled = selectable, role = Role.Checkbox, onValueChange = { onToggle() })
    } else {
        Modifier.combinedClickable(
            enabled = playable,
            onLongClickLabel = if (selectable) stringResource(R.string.select_chapters) else null,
            onLongClick = if (selectable) onSelect else null,
            onClick = onPlay,
        )
    }
    Row(
        Modifier.fillMaxWidth()
            .then(if (playing) Modifier.background(MaterialTheme.colorScheme.secondaryContainer) else Modifier)
            .then(tap)
            .padding(start = 16.dp, end = 4.dp, top = 6.dp, bottom = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (selecting) {
            Checkbox(checked = selected, onCheckedChange = null, enabled = selectable,
                modifier = Modifier.padding(end = 12.dp))
        }
        Column(Modifier.weight(1f)) {
            Text("${chapter.number}. ${chapter.title}", maxLines = 2, overflow = TextOverflow.Ellipsis,
                fontWeight = if (playing) FontWeight.SemiBold else FontWeight.Normal,
                color = if (playable) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.outline)
            Text(Format.clock(chapter.durationMs), style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        when {
            queued != null && queued.waiting -> QueuedIcon(queued)
            queued != null -> IconButton(onClick = onRetry, enabled = !selecting) {
                Icon(Icons.Filled.ErrorOutline, stringResource(R.string.retry_download),
                    tint = MaterialTheme.colorScheme.error)
            }
            state == Versions.State.DOWNLOADED -> Icon(Icons.Filled.CheckCircle, stringResource(R.string.on_this_phone),
                Modifier.padding(12.dp).size(20.dp), tint = MaterialTheme.colorScheme.primary)
            state == Versions.State.NOT_DOWNLOADED -> IconButton(onClick = onDownload, enabled = !selecting) {
                Icon(Icons.Filled.Download, stringResource(R.string.download))
            }
            else -> IconButton(onClick = onDownload, enabled = !selecting) {
                Icon(Icons.Filled.Update, stringResource(R.string.changed_on_pc), tint = MaterialTheme.colorScheme.tertiary)
            }
        }
    }
}
