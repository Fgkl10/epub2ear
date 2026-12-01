package app.ebookaudio.library

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.api.LibraryApi
import app.ebookaudio.download.DownloadActions
import app.ebookaudio.download.QueueItem
import app.ebookaudio.download.addable
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.IOException

enum class BookDialog { DELETE_FROM_PHONE, DELETE_FROM_PC }

/** How deleting the book from the PC ended. */
sealed interface PcDelete {
    data object Deleted : PcDelete
    data class Failed(val cause: IOException) : PcDelete
}

data class BookUiState(
    val bookId: String,
    /** The phone's copy. */
    val local: Book?,
    /** This book's part of the download list. */
    val queued: List<QueueItem>,
    val api: LibraryApi? = null,
    /** The book as the PC has it; null until it has answered. */
    val server: Book? = null,
    val serverError: IOException? = null,
    val pcDelete: PcDelete? = null,
    val dialog: BookDialog? = null,
    val selecting: Boolean = false,
    /** Picked chapter numbers. */
    val picked: Set<Int> = emptySet(),
    /** Deleted from the PC and not on the phone: there is nothing left to show. */
    val gone: Boolean = false,
) {
    /** What can be added to the downloads: missing or changed, and not already waiting or downloading. */
    val toGet: List<BookChapter> =
        server?.let { queued.addable(bookId, Versions.toDownload(local, it)) }.orEmpty()
    val selectable: Set<Int> = toGet.map { it.number }.toSet()
    val chosen: List<BookChapter> = toGet.filter { it.number in picked }
}

/** One Book screen's state (A-029). It belongs to the screen's navigation entry. */
class BookViewModel(
    private val bookId: String,
    private val saved: SavedStateHandle,
    private val connect: suspend () -> LibraryApi?,
    private val library: LocalLibrary,
    private val downloads: DownloadActions,
    private val io: CoroutineDispatcher = Dispatchers.IO,
) : ViewModel() {
    private companion object {
        const val SELECTING = "selecting"
        const val PICKED = "picked"
    }

    private val state = MutableStateFlow(BookUiState(
        bookId, library.book(bookId), queuedIn(downloads.items.value),
        selecting = saved[SELECTING] ?: false,
        picked = saved.get<IntArray>(PICKED)?.toSet().orEmpty(),
    ))
    val uiState: StateFlow<BookUiState> = state.asStateFlow()

    private var visible = false
    private var loads = 0
    private val reading = Mutex()

    private fun queuedIn(items: List<QueueItem>) = items.filter { it.bookId == bookId }

    /** Changes the state, drops picks that can't be downloaded any more, and saves the selection. */
    private fun change(block: (BookUiState) -> BookUiState) {
        state.update { old ->
            val new = block(old)
            // the restored picks wait for the PC's chapters
            if (new.server == null) new else new.copy(picked = new.picked intersect new.selectable)
        }
        saved[SELECTING] = state.value.selecting
        saved[PICKED] = state.value.picked.toIntArray()
    }

    /**
     * The screen is shown: follows this book's downloads until the returned job is cancelled. Asks the PC on opening
     * and on coming back, because a conversion may have finished more chapters. A recreated screen (rotation) only
     * asks again after an error: the manifest can be megabytes.
     */
    fun resume(): Job {
        if (!visible) {
            visible = true
            change { it.copy(queued = queuedIn(downloads.items.value)) } // ended while away: load() below covers it
            load()
        } else if (state.value.serverError != null) {
            load()
        }
        return viewModelScope.launch {
            downloads.items.map { queuedIn(it) }.distinctUntilChanged().collect { queued ->
                val ended = queued.isEmpty() && state.value.queued.isNotEmpty()
                change { it.copy(queued = queued) }
                if (ended) load()
                readLocal() // a chapter finished, or left the list
            }
        }
    }

    /** The screen is hidden. [recreating]: only to be shown again at once, as when the phone is turned. */
    fun pause(recreating: Boolean) {
        if (!recreating) visible = false
    }

    /** One at a time, so an older copy never replaces a newer one. */
    private suspend fun readLocal() = reading.withLock {
        val book = withContext(io) { library.book(bookId) }
        change { it.copy(local = book) }
    }

    /** Reads the book from the PC. Only the latest call's answer counts. */
    private fun load() {
        val mine = ++loads
        viewModelScope.launch {
            val a = connect()
            if (mine != loads) return@launch
            if (a !== state.value.api) change { it.copy(api = a, server = null, serverError = null) } // another PC
            if (a == null) return@launch
            try {
                val book = a.book(bookId)
                if (mine == loads) change { it.copy(server = book, serverError = null) }
            } catch (e: IOException) {
                if (mine == loads) change { it.copy(serverError = e) }
            }
        }
    }

    fun startSelecting(first: Int? = null) = change { it.copy(selecting = true, picked = setOfNotNull(first)) }

    fun stopSelecting() = change { it.copy(selecting = false, picked = emptySet()) }

    fun selectAll() = change { it.copy(picked = it.selectable) }

    fun toggle(number: Int) =
        change { it.copy(picked = if (number in it.picked) it.picked - number else it.picked + number) }

    /** Queues [chapters], as the PC lists them. */
    fun download(chapters: List<BookChapter>) {
        state.value.server?.let { downloads.add(it, chapters) }
    }

    fun downloadChosen() {
        download(state.value.chosen)
        stopSelecting()
    }

    fun stopDownload() = downloads.remove { it.bookId == bookId && it.waiting }

    fun retry(number: Int) = downloads.retry { it.isFor(bookId, number) }

    fun open(dialog: BookDialog?) = change { it.copy(dialog = dialog) }

    /** Deletes the phone's copy. The screen stops its playback first. */
    fun deleteFromPhone() {
        open(null)
        viewModelScope.launch {
            downloads.deleteFromPhone(bookId)
            readLocal()
        }
    }

    /** Deletes the book on the PC, which refuses (409) while converting it (A-014). */
    fun deleteFromPc() {
        open(null)
        val a = state.value.api ?: return
        viewModelScope.launch {
            try {
                a.deleteBook(bookId)
                loads++ // an answer still on its way would bring it back
                change {
                    if (it.local == null) it.copy(gone = true)
                    else it.copy(server = null, pcDelete = PcDelete.Deleted)
                }
            } catch (e: IOException) {
                change { it.copy(pcDelete = PcDelete.Failed(e)) }
            }
        }
    }
}
