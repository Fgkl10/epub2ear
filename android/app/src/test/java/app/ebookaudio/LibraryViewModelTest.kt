package app.ebookaudio

import androidx.lifecycle.SavedStateHandle
import app.ebookaudio.api.BadAnswer
import app.ebookaudio.api.LibraryApi
import app.ebookaudio.api.NotPaired
import app.ebookaudio.library.LibraryMessage
import app.ebookaudio.library.LibraryViewModel
import app.ebookaudio.library.LocalLibrary
import app.ebookaudio.ui.UiError
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.io.IOException

/** AND-21: the Library screen's state (A-029). */
@OptIn(ExperimentalCoroutinesApi::class)
class LibraryViewModelTest {
    @get:Rule
    val main = MainDispatcherRule()

    @get:Rule
    val tmp = TemporaryFolder()

    private val pc = FakeLibraryApi()
    private var paired: LibraryApi? = pc
    private val downloads = FakeDownloads()
    private lateinit var library: LocalLibrary

    @Before
    fun setUp() {
        library = LocalLibrary(tmp.root)
    }

    private fun viewModel(saved: SavedStateHandle = SavedStateHandle()) =
        LibraryViewModel(saved, { paired }, library, downloads, main.dispatcher)

    private fun putOnPhone(id: String) {
        library.save(FakeLibraryApi.book(id, 1))
        File(library.dir(id), "ch001.m4a").writeText("audio")
    }

    @Test
    fun theTabIsKept() = runTest(main.dispatcher) {
        val saved = SavedStateHandle()
        val first = viewModel(saved)
        assertEquals(1, first.uiState.value.tab) // nothing on the phone: the PC's books
        putOnPhone("b1")
        assertEquals(1, viewModel(saved).uiState.value.tab) // after process death
        assertEquals(0, viewModel().uiState.value.tab)
        first.selectTab(0)
        assertEquals(0, viewModel(saved).uiState.value.tab)
    }

    @Test
    fun asksThePcOnceForEachResume() = runTest(main.dispatcher) {
        val vm = viewModel()
        runCurrent()
        assertEquals(0, pc.count("books"))
        val shown = vm.resume()
        assertTrue(vm.uiState.value.loading)
        runCurrent()
        assertFalse(vm.uiState.value.loading)
        assertEquals(listOf("b1"), vm.uiState.value.remote?.map { it.id })
        testScheduler.advanceTimeBy(60_000)
        assertEquals(1, pc.count("books"))
        shown.cancel()
        vm.resume()
        runCurrent()
        assertEquals(2, pc.count("books"))
        vm.refresh()
        runCurrent()
        assertEquals(3, pc.count("books"))
    }

    @Test
    fun theNewestAnswerCounts() = runTest(main.dispatcher) {
        val vm = viewModel()
        val late = pc.hold("books")
        vm.resume()
        runCurrent()
        pc.books = emptyList()
        vm.refresh()
        runCurrent()
        assertEquals(0, vm.uiState.value.remote?.size)
        late.complete(Unit)
        runCurrent()
        assertEquals(0, vm.uiState.value.remote?.size)
        assertFalse(vm.uiState.value.loading)
    }

    @Test
    fun errorsAndPairing() = runTest(main.dispatcher) {
        val vm = viewModel()
        vm.resume()
        runCurrent()
        pc.failure = IOException("timeout")
        vm.refresh()
        runCurrent()
        assertEquals(UiError.CantReach("http://pc:8000"), vm.uiState.value.error)
        assertEquals(1, vm.uiState.value.remote?.size)
        pc.failure = NotPaired()
        vm.refresh()
        runCurrent()
        assertTrue(vm.uiState.value.notPaired)
        assertTrue((vm.uiState.value.error as UiError.Failed).cause is NotPaired)

        val other = FakeLibraryApi("http://other:8000").apply { failure = IOException("off") }
        paired = other
        vm.refresh()
        runCurrent()
        assertFalse(vm.uiState.value.notPaired)
        assertNull(vm.uiState.value.remote) // not the old PC's books
        assertEquals(UiError.CantReach("http://other:8000"), vm.uiState.value.error)

        paired = null
        vm.refresh()
        runCurrent()
        assertTrue(vm.uiState.value.notPaired)
        assertNull(vm.uiState.value.error)
    }

    @Test
    fun followsDownloadsOnlyWhileShown() = runTest(main.dispatcher) {
        val vm = viewModel()
        val shown = vm.resume()
        runCurrent()
        putOnPhone("b1")
        downloads.items.value = listOf(FakeDownloads.item("b1", 2))
        runCurrent()
        assertEquals(listOf("b1"), vm.uiState.value.local.map { it.id })
        shown.cancel()
        runCurrent()
        putOnPhone("b2")
        downloads.items.value = emptyList()
        runCurrent()
        assertEquals(1, vm.uiState.value.local.size)
        vm.resume()
        runCurrent()
        assertEquals(2, vm.uiState.value.local.size)
    }

    @Test
    fun downloadAllTellsOnceEvenWithNoScreen() = runTest(main.dispatcher) {
        val vm = viewModel()
        val shown = vm.resume()
        runCurrent()
        downloads.added = listOf(FakeLibraryApi.chapter(1), FakeLibraryApi.chapter(2))
        val adding = downloads.hold("addAll b1")
        vm.downloadAll("b1")
        runCurrent()
        assertEquals(setOf("b1"), vm.uiState.value.adding)
        shown.cancel() // the phone is turned: nothing collects the messages
        adding.complete(Unit)
        runCurrent()
        assertTrue(vm.uiState.value.adding.isEmpty())
        assertEquals(LibraryMessage.Added(2, 200), vm.messages.first())

        downloads.added = emptyList()
        vm.downloadAll("b1")
        runCurrent()
        downloads.badData = true
        vm.downloadAll("b1")
        runCurrent()
        downloads.failure = BadAnswer(IllegalStateException()) // an IOException, but still bad data (A-034)
        vm.downloadAll("b1")
        runCurrent()
        val error = IOException("off")
        downloads.failure = error
        vm.downloadAll("b1")
        runCurrent()
        // the first message isn't shown again
        assertEquals(listOf(LibraryMessage.NothingNew, LibraryMessage.BadData, LibraryMessage.BadData,
            LibraryMessage.Failed(error)), vm.messages.take(4).toList())
        assertTrue(vm.uiState.value.adding.isEmpty())
    }
}
