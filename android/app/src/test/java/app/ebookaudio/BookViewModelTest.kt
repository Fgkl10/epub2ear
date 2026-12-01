package app.ebookaudio

import androidx.lifecycle.SavedStateHandle
import app.ebookaudio.api.ApiError
import app.ebookaudio.api.LibraryApi
import app.ebookaudio.download.Failure
import app.ebookaudio.library.BookDialog
import app.ebookaudio.library.BookViewModel
import app.ebookaudio.library.LocalLibrary
import app.ebookaudio.library.PcDelete
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.io.IOException

/** AND-22: a Book screen's state (A-029). */
@OptIn(ExperimentalCoroutinesApi::class)
class BookViewModelTest {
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
        BookViewModel("b1", saved, { paired }, library, downloads, main.dispatcher)

    private fun putOnPhone(vararg numbers: Int) {
        library.save(FakeLibraryApi.book("b1", *numbers))
        numbers.forEach { File(library.dir("b1"), "ch00$it.m4a").writeText("audio") }
    }

    @Test
    fun turningThePhoneDoesNotLoadTheBookAgain() = runTest(main.dispatcher) {
        val vm = viewModel()
        runCurrent()
        assertEquals(0, pc.count("book")) // not before the screen is shown
        val first = vm.resume()
        runCurrent()
        assertEquals(1, pc.count("book"))

        first.cancel()
        vm.pause(recreating = true)
        val second = vm.resume()
        runCurrent()
        assertEquals(1, pc.count("book"))
        assertNotNull(vm.uiState.value.server)

        second.cancel()
        vm.pause(recreating = false) // another screen or app, then back
        vm.resume()
        runCurrent()
        assertEquals(2, pc.count("book"))
    }

    @Test
    fun turningThePhoneTriesAgainAfterAnError() = runTest(main.dispatcher) {
        pc.failure = IOException("off")
        val vm = viewModel()
        val shown = vm.resume()
        runCurrent()
        assertEquals("off", vm.uiState.value.serverError?.message)
        pc.failure = null
        shown.cancel()
        vm.pause(recreating = true)
        vm.resume()
        runCurrent()
        assertNull(vm.uiState.value.serverError)
        assertNotNull(vm.uiState.value.server)
    }

    @Test
    fun loadsAgainWhenThisBooksDownloadsEnd() = runTest(main.dispatcher) {
        val vm = viewModel()
        val shown = vm.resume()
        runCurrent()
        downloads.items.value = listOf(FakeDownloads.item("b1", 1), FakeDownloads.item("other", 1))
        runCurrent()
        assertEquals(1, pc.count("book")) // started, not ended
        putOnPhone(1)
        downloads.items.value = listOf(FakeDownloads.item("other", 1))
        runCurrent()
        assertEquals(2, pc.count("book"))
        assertEquals(listOf(1), vm.uiState.value.local?.chapters?.map { it.number })
        downloads.items.value = emptyList() // another book's
        runCurrent()
        assertEquals(2, pc.count("book"))

        downloads.items.value = listOf(FakeDownloads.item("b1", 2))
        runCurrent()
        shown.cancel()
        vm.pause(recreating = false)
        downloads.items.value = emptyList() // ended while away: nothing is read until the screen is back
        runCurrent()
        assertEquals(2, pc.count("book"))
        vm.resume()
        runCurrent()
        assertEquals(3, pc.count("book")) // once, not twice
    }

    @Test
    fun downloadsThatEndWhileThePhoneTurnsAreNoticed() = runTest(main.dispatcher) {
        val vm = viewModel()
        val shown = vm.resume()
        downloads.items.value = listOf(FakeDownloads.item("b1", 1))
        runCurrent()
        shown.cancel()
        vm.pause(recreating = true)
        downloads.items.value = emptyList()
        vm.resume()
        runCurrent()
        assertEquals(2, pc.count("book"))
    }

    @Test
    fun theSelectionSurvivesProcessDeath() = runTest(main.dispatcher) {
        val saved = SavedStateHandle()
        val old = viewModel(saved)
        old.resume()
        runCurrent()
        old.startSelecting(1)
        old.toggle(2)
        old.toggle(3)
        old.toggle(3)

        putOnPhone(1) // chapter 1 was downloaded meanwhile
        val vm = viewModel(saved)
        assertTrue(vm.uiState.value.selecting)
        assertEquals(setOf(1, 2), vm.uiState.value.picked) // kept until the PC's chapters are there
        vm.resume()
        runCurrent()
        assertEquals(setOf(2), vm.uiState.value.picked)
        assertEquals(listOf(2), vm.uiState.value.chosen.map { it.number })
    }

    @Test
    fun downloadsWhatIsPicked() = runTest(main.dispatcher) {
        putOnPhone(1)
        val vm = viewModel()
        vm.resume()
        runCurrent()
        assertEquals(setOf(2, 3), vm.uiState.value.selectable)
        vm.startSelecting()
        vm.selectAll()
        vm.toggle(3)
        vm.downloadChosen()
        runCurrent()
        assertEquals(listOf("add b1 [2]"), downloads.calls)
        assertFalse(vm.uiState.value.selecting)
        assertEquals(setOf(3), vm.uiState.value.selectable) // 2 is waiting

        downloads.items.value += FakeDownloads.item("b1", 3).copy(failure = Failure.GONE)
        downloads.items.value += FakeDownloads.item("other", 1)
        vm.stopDownload()
        assertEquals(listOf("b1-3", "other-1"), downloads.items.value.map { it.id })
        vm.retry(3)
        assertTrue(downloads.items.value.first().waiting)
    }

    @Test
    fun deletesFromThePc() = runTest(main.dispatcher) {
        putOnPhone(1)
        val vm = viewModel()
        vm.resume()
        runCurrent()
        pc.failure = ApiError(409, "The book is being converted")
        vm.open(BookDialog.DELETE_FROM_PC)
        vm.deleteFromPc()
        runCurrent()
        assertNull(vm.uiState.value.dialog)
        assertEquals("The book is being converted", (vm.uiState.value.pcDelete as PcDelete.Failed).cause.message)
        assertNotNull(vm.uiState.value.server)

        pc.failure = null
        val late = pc.hold("book") // a manifest asked for before the delete
        vm.pause(recreating = false)
        vm.resume()
        runCurrent()
        vm.deleteFromPc()
        runCurrent()
        late.complete(Unit)
        runCurrent()
        assertEquals(PcDelete.Deleted, vm.uiState.value.pcDelete)
        assertNull(vm.uiState.value.server)
        assertFalse(vm.uiState.value.gone)
    }

    @Test
    fun nothingIsLeftAfterDeletingABookOnlyOnThePc() = runTest(main.dispatcher) {
        val vm = viewModel()
        vm.resume()
        runCurrent()
        vm.deleteFromPc()
        runCurrent()
        assertTrue(vm.uiState.value.gone)
    }

    @Test
    fun deletesFromThePhone() = runTest(main.dispatcher) {
        putOnPhone(1)
        downloads.onDelete = { library.delete(it) }
        val vm = viewModel()
        vm.resume()
        runCurrent()
        vm.open(BookDialog.DELETE_FROM_PHONE)
        val old = vm.uiState.value
        assertEquals(BookDialog.DELETE_FROM_PHONE, old.dialog)
        vm.deleteFromPhone()
        runCurrent()
        assertNull(vm.uiState.value.dialog)
        assertNull(vm.uiState.value.local)
        assertEquals(setOf(1, 2, 3), vm.uiState.value.selectable)
    }

    @Test
    fun pairingAgainDropsTheOldPcsBook() = runTest(main.dispatcher) {
        val vm = viewModel()
        vm.resume()
        runCurrent()
        paired = FakeLibraryApi("http://other:8000").apply { failure = ApiError(404, "No such book") }
        vm.pause(recreating = false)
        vm.resume()
        runCurrent()
        assertEquals("http://other:8000", vm.uiState.value.api?.baseUrl)
        assertNull(vm.uiState.value.server)
        assertEquals("No such book", vm.uiState.value.serverError?.message)
    }
}
