package app.ebookaudio.library

import android.content.res.Resources
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.ebookaudio.R
import app.ebookaudio.api.Book
import app.ebookaudio.api.BookSummary
import app.ebookaudio.download.DownloadsButton
import app.ebookaudio.graph
import app.ebookaudio.ui.Format
import app.ebookaudio.ui.UiError
import app.ebookaudio.ui.durationText
import app.ebookaudio.ui.errorText
import app.ebookaudio.ui.libraryViewModel
import coil3.compose.AsyncImage

/** Two lists: the books on this phone (play offline) and the books on the PC (browse, stream, download). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LibraryScreen(
    onOpen: (String) -> Unit,
    onDownloads: () -> Unit,
    onSettings: () -> Unit,
    onPair: () -> Unit,
    vm: LibraryViewModel = libraryViewModel(),
) {
    val library = LocalContext.current.graph.library
    val res = LocalResources.current
    val snackbar = remember { SnackbarHostState() }
    val s by vm.uiState.collectAsStateWithLifecycle()
    val api = s.api

    LifecycleResumeEffect(vm) {
        val following = vm.resume()
        onPauseOrDispose { following.cancel() }
    }
    LaunchedEffect(vm, res) {
        vm.messages.collect { snackbar.showSnackbar(res.libraryMessage(it)) }
    }
    val error = when (val e = s.error) {
        is UiError.Failed -> res.errorText(e.cause)
        is UiError.CantReach -> stringResource(R.string.library_cant_reach, e.baseUrl)
        null -> null
    }

    Scaffold(
        contentWindowInsets = WindowInsets(0),
        snackbarHost = { SnackbarHost(snackbar) },
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.library_title)) },
                actions = {
                    DownloadsButton(onDownloads)
                    IconButton(onClick = vm::refresh) {
                        Icon(Icons.Filled.Refresh, stringResource(R.string.refresh))
                    }
                    IconButton(onClick = onSettings) { Icon(Icons.Filled.Settings, stringResource(R.string.settings)) }
                },
            )
        },
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            PrimaryTabRow(selectedTabIndex = s.tab) {
                Tab(selected = s.tab == 0, onClick = { vm.selectTab(0) },
                    text = { Text(stringResource(R.string.tab_on_phone, s.local.size)) })
                Tab(selected = s.tab == 1, onClick = { vm.selectTab(1) },
                    text = { Text(stringResource(R.string.tab_on_pc)) })
            }
            if (s.loading) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (s.tab == 0) {
                if (s.local.isEmpty()) {
                    Message(stringResource(R.string.library_empty_phone))
                }
                LazyColumn {
                    items(s.local, key = { it.id }) { book ->
                        BookRow(
                            title = book.title,
                            author = book.author,
                            cover = library.cover(book),
                            line = phoneLine(book, library.sizeBytes(book.id)),
                            onClick = { onOpen(book.id) },
                        )
                    }
                }
            } else {
                if (s.notPaired) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(error ?: stringResource(R.string.not_paired_yet))
                        Button(onClick = onPair) { Text(stringResource(R.string.pair_with_pc)) }
                    }
                } else {
                    error?.let { Message(it, isError = true) }
                    val list = s.remote.orEmpty()
                    if (s.remote != null && list.isEmpty()) Message(stringResource(R.string.pc_library_empty))
                    LazyColumn {
                        items(list, key = { it.id }) { book ->
                            val onPhone = s.local.firstOrNull { it.id == book.id }
                            BookRow(
                                title = book.title,
                                author = book.author,
                                cover = book.cover?.let { name -> api?.fileUrl(book.id, name) },
                                line = pcLine(book, onPhone),
                                onClick = { onOpen(book.id) },
                            ) {
                                // also when the counts match: the summary doesn't say whether a chapter changed
                                if (api != null && book.chapters > 0) {
                                    IconButton(onClick = { vm.downloadAll(book.id) }, enabled = book.id !in s.adding) {
                                        Icon(Icons.Filled.Download, stringResource(R.string.download_all_of, book.title))
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

private fun Resources.libraryMessage(m: LibraryMessage): String = when (m) {
    LibraryMessage.NothingNew -> getString(R.string.nothing_to_download)
    is LibraryMessage.Added -> getQuantityString(R.plurals.added_chapters, m.chapters, m.chapters, Format.size(m.bytes))
    is LibraryMessage.Failed -> errorText(m.cause)
    LibraryMessage.BadData -> getString(R.string.dl_bad_data)
}

@Composable
private fun phoneLine(book: Book, bytes: Long) = listOf(
    pluralStringResource(R.plurals.chapters_count, book.chapters.size, book.chapters.size),
    durationText(book.durationMs),
    Format.size(bytes),
).joinToString(" · ")

@Composable
private fun pcLine(book: BookSummary, onPhone: Book?): String {
    val total = book.chaptersTotal
    val chapters = when {
        total != null && book.chapters < total ->
            pluralStringResource(R.plurals.chapters_of_total, total, book.chapters, total)
        else -> (total ?: book.chapters).let { pluralStringResource(R.plurals.chapters_count, it, it) }
    }
    val parts = mutableListOf(chapters, durationText(book.durationMs), Format.size(book.sizeBytes))
    if (book.converting) parts += stringResource(R.string.book_converting)
    if (onPhone != null) parts += stringResource(R.string.on_phone_count, onPhone.chapters.size)
    return parts.joinToString(" · ")
}

@Composable
fun Message(text: String, isError: Boolean = false) {
    Text(text, Modifier.padding(16.dp),
        color = if (isError) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
fun BookRow(
    title: String,
    author: String?,
    cover: Any?,
    line: String,
    onClick: () -> Unit,
    trailing: @Composable () -> Unit = {},
) {
    Row(
        Modifier.fillMaxWidth().clickable(onClick = onClick).padding(horizontal = 16.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Surface(Modifier.width(48.dp).height(72.dp).clip(RoundedCornerShape(6.dp)), tonalElevation = 2.dp) {
            Box { if (cover != null) AsyncImage(model = cover, contentDescription = null, contentScale = ContentScale.Crop) }
        }
        Column(Modifier.weight(1f).padding(start = 14.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (!author.isNullOrBlank()) Text(author, style = MaterialTheme.typography.bodyMedium, maxLines = 1)
            Text(line, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        trailing()
    }
}
