package app.ebookaudio.library

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.ebookaudio.api.BadAnswer
import app.ebookaudio.api.Book
import app.ebookaudio.api.BookSummary
import app.ebookaudio.api.LibraryApi
import app.ebookaudio.api.NotPaired
import app.ebookaudio.download.DownloadActions
import app.ebookaudio.ui.UiError
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.IOException

data class LibraryUiState(
    /** 0: on this phone, 1: on the PC. */
    val tab: Int,
    val local: List<Book>,
    val api: LibraryApi? = null,
    /** The PC's books; null until it has answered. */
    val remote: List<BookSummary>? = null,
    val error: UiError? = null,
    val notPaired: Boolean = false,
    val loading: Boolean = false,
    /** Books whose chapters are being queued. */
    val adding: Set<String> = emptySet(),
)

/** How "download all" ended, shown once. */
sealed interface LibraryMessage {
    data object NothingNew : LibraryMessage
    data class Added(val chapters: Int, val bytes: Long) : LibraryMessage
    data class Failed(val cause: IOException) : LibraryMessage
    data object BadData : LibraryMessage
}

/** The Library screen's state (A-029). It belongs to the activity, like Convert's. */
class LibraryViewModel(
    private val saved: SavedStateHandle,
    private val connect: suspend () -> LibraryApi?,
    private val library: LocalLibrary,
    private val downloads: DownloadActions,
    private val io: CoroutineDispatcher = Dispatchers.IO,
) : ViewModel() {
    private companion object {
        const val TAB = "tab"
    }

    private val state = MutableStateFlow(library.books().let { books ->
        LibraryUiState(tab = saved[TAB] ?: if (books.isEmpty()) 1 else 0, local = books)
    })
    val uiState: StateFlow<LibraryUiState> = state.asStateFlow()

    // a channel keeps a message while no screen is there to show it, as during a rotation
    private val messageChannel = Channel<LibraryMessage>(Channel.BUFFERED)
    val messages: Flow<LibraryMessage> = messageChannel.receiveAsFlow()

    private var loads = 0
    private val reading = Mutex()

    init {
        saved[TAB] = state.value.tab
    }

    /** The screen is shown: asks the PC once, and follows the downloads until the returned job is cancelled. */
    fun resume(): Job {
        load()
        return viewModelScope.launch {
            downloads.items.collect { readLocal() } // now, and when a chapter finished or left the list
        }
    }

    fun refresh() {
        load()
        viewModelScope.launch { readLocal() }
    }

    fun selectTab(tab: Int) {
        saved[TAB] = tab
        state.update { it.copy(tab = tab) }
    }

    /** One at a time, so an older list never replaces a newer one. */
    private suspend fun readLocal() = reading.withLock {
        val books = withContext(io) { library.books() }
        state.update { it.copy(local = books) }
    }

    /** Reads the PC's books. Only the latest call's answer counts. */
    private fun load() {
        val mine = ++loads
        state.update { it.copy(loading = true) }
        viewModelScope.launch {
            val a = connect()
            if (mine != loads) return@launch
            if (a !== state.value.api) state.update { it.copy(api = a, remote = null, error = null) } // another PC
            val result = fetch(a)
            if (mine == loads) state.update { result(it).copy(loading = false) }
        }
    }

    private suspend fun fetch(a: LibraryApi?): (LibraryUiState) -> LibraryUiState {
        if (a == null) return { it.copy(notPaired = true, error = null) }
        try {
            val books = a.books()
            return { it.copy(remote = books, notPaired = false, error = null) }
        } catch (e: NotPaired) {
            return { it.copy(notPaired = true, error = UiError.Failed(e)) }
        } catch (_: IOException) {
            return { it.copy(notPaired = false, error = UiError.CantReach(a.baseUrl)) }
        }
    }

    /** Queues all that is converted of a book on the PC and not on the phone yet. */
    fun downloadAll(bookId: String) {
        val a = state.value.api ?: return
        state.update { it.copy(adding = it.adding + bookId) }
        viewModelScope.launch {
            val message = try {
                val added = downloads.addAll(a, bookId)
                if (added.isEmpty()) LibraryMessage.NothingNew
                else LibraryMessage.Added(added.size, added.sumOf { it.sizeBytes })
            } catch (_: BadAnswer) {
                LibraryMessage.BadData
            } catch (e: IOException) {
                LibraryMessage.Failed(e)
            } catch (_: IllegalArgumentException) {
                LibraryMessage.BadData
            }
            state.update { it.copy(adding = it.adding - bookId) }
            messageChannel.send(message)
        }
    }
}
