package app.ebookaudio.library

import androidx.activity.compose.BackHandler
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
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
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
import androidx.media3.session.MediaController
import app.ebookaudio.R
import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.download.Downloads
import app.ebookaudio.download.DownloadsButton
import app.ebookaudio.download.QueueItem
import app.ebookaudio.download.QueuedIcon
import app.ebookaudio.download.addable
import app.ebookaudio.graph
import app.ebookaudio.player.Playlist
import app.ebookaudio.player.rememberNowPlaying
import app.ebookaudio.ui.Format
import app.ebookaudio.ui.errorText
import coil3.compose.AsyncImage
import kotlinx.coroutines.launch
import java.io.IOException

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
) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val res = LocalResources.current
    val graph = context.graph
    val library = graph.library
    var local by remember { mutableStateOf(library.book(bookId)) }
    var server by remember { mutableStateOf<Book?>(null) }
    var api by remember { mutableStateOf<ApiClient?>(null) }
    var serverError by remember { mutableStateOf<String?>(null) }
    var confirmDelete by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }
    var confirmPcDelete by remember { mutableStateOf(false) }
    var pcMessage by remember { mutableStateOf<String?>(null) }
    val queue by graph.queue.items.collectAsState()
    val queued = queue.filter { it.bookId == bookId }
    var selecting by rememberSaveable { mutableStateOf(false) }
    var picked by rememberSaveable { mutableStateOf(emptyList<Int>()) } // chapter numbers
    val position by remember(bookId) { graph.settings.positionFlow(bookId) }.collectAsState(null)
    val speed by graph.settings.speedFlow.collectAsState(1f)
    val now by rememberNowPlaying(controller)

    var refresh by remember { mutableIntStateOf(0) }
    LifecycleResumeEffect(bookId) {
        refresh++
        onPauseOrDispose { }
    }
    var downloading by remember { mutableStateOf(false) }
    LaunchedEffect(queued.isEmpty()) {
        if (downloading && queued.isEmpty()) refresh++ // this book's downloads ended (not: started)
        downloading = queued.isNotEmpty()
    }
    // On opening, coming back, and when this book's downloads end: a conversion may have finished more chapters.
    // Not before the first resume: the manifest can be megabytes, and a restarted effect doesn't stop its request.
    LaunchedEffect(bookId, refresh) {
        if (refresh == 0) return@LaunchedEffect
        api = graph.api()
        try {
            server = api?.book(bookId)
            serverError = null
        } catch (e: IOException) {
            serverError = res.errorText(e)
        }
    }
    LaunchedEffect(queued) { local = library.book(bookId) } // a chapter finished, or left the list

    // What can be added to the downloads: missing or changed, and not already waiting or downloading
    val toGet = server?.let { queued.addable(bookId, Versions.toDownload(local, it)) }.orEmpty()
    val selectable = toGet.map { it.number }.toSet()
    val chosen = toGet.filter { it.number in picked }
    LaunchedEffect(selectable, server) {
        if (server != null) picked = picked.filter { it in selectable }
    }
    fun stopSelecting() {
        selecting = false
        picked = emptyList()
    }
    BackHandler(enabled = selecting) { stopSelecting() }

    Scaffold(
        contentWindowInsets = WindowInsets(0),
        topBar = {
            if (selecting) {
                TopAppBar(
                    title = { Text(pluralStringResource(R.plurals.n_selected, chosen.size, chosen.size)) },
                    navigationIcon = {
                        IconButton(onClick = { stopSelecting() }) {
                            Icon(Icons.Filled.Close, stringResource(R.string.stop_selecting))
                        }
                    },
                    actions = {
                        TextButton(onClick = { picked = selectable.toList() }, enabled = chosen.size < selectable.size) {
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
                                    onClick = { menu = false; selecting = true })
                                DropdownMenuItem(text = { Text(stringResource(R.string.delete_from_pc)) },
                                    onClick = { menu = false; confirmPcDelete = true })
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
                        onClick = {
                            server?.let { Downloads.add(context, it, chosen) }
                            stopSelecting()
                        },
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
            Message(serverError ?: stringResource(R.string.loading), isError = serverError != null)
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
                    val s = server
                    if (s != null && toGet.isNotEmpty() && !selecting) {
                        OutlinedButton(onClick = { Downloads.add(context, s, toGet) }) {
                            Text(stringResource(R.string.download_all, toGet.size, Format.size(toGet.sumOf { it.sizeBytes })))
                        }
                    }
                    if (queued.any { it.waiting }) {
                        OutlinedButton(onClick = { Downloads.remove(context) { it.bookId == bookId && it.waiting } }) {
                            Text(stringResource(R.string.stop_download))
                        }
                    }
                    if (local != null) {
                        TextButton(onClick = { confirmDelete = true }) { Text(stringResource(R.string.delete_from_phone)) }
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
                    pcMessage?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.tertiary) }
                    if (server == null && api != null && serverError == null && pcMessage == null) {
                        Text(stringResource(R.string.loading_chapters), style = MaterialTheme.typography.bodySmall)
                    }
                    if (server == null && serverError != null) {
                        Text(stringResource(R.string.pc_out_of_reach),
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                }
            }
            items(numbers, key = { it }) { number ->
                val chapter = onPc[number] ?: have.getValue(number)
                val state = if (server == null) Versions.State.DOWNLOADED else Versions.state(have[number], onPc[number])
                fun toggle() {
                    picked = if (number in picked) picked - number else picked + number
                }
                ChapterRow(
                    chapter = chapter,
                    state = state,
                    queued = queued.firstOrNull { it.number == number },
                    playing = now?.bookId == bookId && now?.chapter == number,
                    playable = have.containsKey(number) || server != null,
                    selecting = selecting,
                    selectable = number in selectable,
                    selected = number in selectable && number in picked,
                    onPlay = { play(number, 0) },
                    onToggle = { toggle() },
                    onSelect = { selecting = true; picked = listOf(number) },
                    onDownload = { server?.let { Downloads.add(context, it, listOf(chapter)) } },
                    onRetry = { Downloads.retry(context) { it.isFor(bookId, number) } },
                )
            }
        }
    }

    if (confirmPcDelete) {
        AlertDialog(
            onDismissRequest = { confirmPcDelete = false },
            title = { Text(stringResource(R.string.delete_from_pc_title)) },
            text = {
                Text(stringResource(R.string.delete_from_pc_text) +
                    if (local != null) " " + stringResource(R.string.copy_stays) else "")
            },
            confirmButton = {
                TextButton(onClick = {
                    confirmPcDelete = false
                    val a = api ?: return@TextButton
                    scope.launch {
                        try {
                            a.deleteBook(bookId) // 409 while it's converting (A-014)
                            if (local == null) onBack()
                            else { server = null; pcMessage = res.getString(R.string.deleted_from_pc) }
                        } catch (e: IOException) {
                            pcMessage = res.errorText(e)
                        }
                    }
                }) { Text(stringResource(R.string.delete)) }
            },
            dismissButton = { TextButton(onClick = { confirmPcDelete = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text(stringResource(R.string.delete_from_phone_title)) },
            text = { Text(stringResource(R.string.delete_from_phone_text)) },
            confirmButton = {
                TextButton(onClick = {
                    confirmDelete = false
                    if (controller?.currentMediaItem?.mediaId?.startsWith("$bookId|") == true) controller.stop()
                    scope.launch {
                        Downloads.deleteFromPhone(context, bookId)
                        local = library.book(bookId)
                    }
                }) { Text(stringResource(R.string.delete)) }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text(stringResource(R.string.cancel)) } },
        )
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
