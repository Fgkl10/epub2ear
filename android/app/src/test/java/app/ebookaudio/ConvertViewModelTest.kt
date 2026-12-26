package app.ebookaudio

import androidx.lifecycle.viewModelScope
import app.ebookaudio.api.ApiError
import app.ebookaudio.api.ConvertApi
import app.ebookaudio.api.NotPaired
import app.ebookaudio.api.Report
import app.ebookaudio.api.ServerTooOld
import app.ebookaudio.convert.ConfirmAction
import app.ebookaudio.convert.ConvertViewModel
import app.ebookaudio.settings.ConvertVoice
import app.ebookaudio.ui.UiError
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancel
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.io.IOException

/** AND-20: the Convert screen's state (A-029). */
@OptIn(ExperimentalCoroutinesApi::class)
class ConvertViewModelTest {
    @get:Rule
    val main = MainDispatcherRule()

    private val pc = FakeConvertApi()
    private var paired: ConvertApi? = pc
    private val memory = FakeVoiceMemory()
    private val vm = ConvertViewModel({ paired }, memory)
    private val state get() = vm.uiState.value

    /** runTest ends by running everything still scheduled, which a polling loop never finishes: it is stopped first. */
    private fun test(body: suspend TestScope.() -> Unit) = runTest(main.dispatcher) {
        try {
            body()
        } finally {
            vm.viewModelScope.cancel()
        }
    }

    private fun TestScope.openDialog() {
        vm.openDialog("d1")
        runCurrent()
    }

    @Test
    fun pollsOnlyWhileResumed() = test {
        runCurrent()
        assertEquals(0, pc.count("drafts"))
        val shown = vm.resume()
        runCurrent()
        assertEquals(1, pc.count("drafts"))
        advanceTimeBy(4_001)
        assertEquals(3, pc.count("drafts"))
        shown.cancel()
        advanceTimeBy(60_000)
        assertEquals(3, pc.count("drafts"))
        vm.resume()
        runCurrent()
        assertEquals(4, pc.count("drafts"))
    }

    @Test
    fun onlyOneLoopRuns() = test {
        val old = vm.resume()
        runCurrent()
        vm.resume()
        runCurrent()
        assertEquals(2, pc.count("drafts"))
        advanceTimeBy(2_001)
        assertEquals(3, pc.count("drafts"))
        old.cancel() // the old screen goes after the new one came: the new one's loop goes on
        advanceTimeBy(2_001)
        assertEquals(4, pc.count("drafts"))
    }

    @Test
    fun aStalledRequestDoesNotHoldUpTheNextScreen() = test {
        val stalled = pc.hold("jobs")
        val old = vm.resume()
        runCurrent()
        assertNull(state.drafts)
        old.cancel()
        vm.resume()
        runCurrent()
        assertEquals(listOf("d1"), state.drafts?.map { it.id })
        stalled.complete(Unit)
        runCurrent()
        assertEquals(1, pc.count("drafts")) // the old loop ended with its request
    }

    @Test
    fun aLateAnswerDoesNotReplaceANewerOne() = test {
        vm.resume()
        runCurrent()
        val late = pc.hold("drafts") // the refresh after an action, answered with the old list
        vm.ask(ConfirmAction.CancelJob("j1"))
        vm.confirm()
        runCurrent()
        pc.drafts = listOf(FakeConvertApi.readyDraft("new"))
        advanceTimeBy(2_001)
        assertEquals(listOf("new"), state.drafts?.map { it.id })
        pc.drafts = emptyList()
        late.complete(Unit)
        runCurrent()
        assertEquals(listOf("new"), state.drafts?.map { it.id })
    }

    @Test
    fun errorsKeepTheListsAndClear() = test {
        vm.resume()
        runCurrent()
        pc.failure = IOException("timeout")
        advanceTimeBy(2_001)
        assertEquals(UiError.CantReach("http://pc:8000"), state.error)
        assertEquals(1, state.drafts?.size)
        pc.failure = null
        advanceTimeBy(2_001)
        assertNull(state.error)
    }

    @Test
    fun anOldPcAndAReplacedTokenRecover() = test {
        pc.failure = ServerTooOld()
        vm.resume()
        runCurrent()
        assertTrue(state.tooOld && state.drafts == null)
        assertTrue((state.error as UiError.Failed).cause is ServerTooOld)
        pc.failure = NotPaired()
        advanceTimeBy(2_001)
        assertTrue(state.notPaired)
        pc.failure = null
        advanceTimeBy(2_001)
        assertFalse(state.tooOld || state.notPaired)
        assertEquals(1, state.drafts?.size)
    }

    @Test
    fun pairingAgainDropsTheOldPc() = test {
        paired = null
        vm.resume()
        runCurrent()
        assertTrue(state.notPaired)
        paired = pc
        advanceTimeBy(2_001)
        assertFalse(state.notPaired)
        openDialog()
        vm.ask(ConfirmAction.DiscardDraft("d1"))

        val late = pc.hold("draft d1") // the old PC answers after the new pairing
        vm.openDialog("d1")
        runCurrent()
        val other = FakeConvertApi("http://other:8000").apply { drafts = emptyList() }
        paired = other
        advanceTimeBy(2_001)
        assertEquals(other, state.api)
        assertEquals(0, state.drafts?.size)
        assertNull(state.dialog)
        assertNull(state.confirm)
        assertTrue(state.starting.isEmpty())
        late.complete(Unit)
        runCurrent()
        assertNull(state.dialog)
    }

    @Test
    fun theDialogSurvivesANewScreen() = test {
        memory.saved = ConvertVoice(mapOf("en" to "bm_george"), "en", 1.2)
        val old = vm.resume()
        runCurrent()
        openDialog()
        assertEquals("bm_george" to 1.2, state.dialog?.let { it.voice to it.speed })
        assertEquals(setOf(2, 3), state.dialog?.picked)
        vm.pickVoice("zf_001", 0.9)
        vm.askAnyway(true)
        old.cancel() // the phone is turned
        vm.resume()
        runCurrent()
        val q = state.dialog!!
        assertEquals("zf_001" to 0.9, q.voice to q.speed)
        assertTrue(q.askAnyway)
        assertEquals(listOf("en", "zh"), q.languages.map { it.code })
        assertEquals(listOf(Triple("zh", "zf_001", 0.9)), memory.remembered)
    }

    /** AND-20e (A-037): the PC picks the voice, of the ones remembered here. */
    @Test
    fun theDialogStartsOnTheVoiceThePcPicks() = test {
        memory.saved = ConvertVoice(mapOf("en" to "bm_george", "zh" to "zf_001"), "en", 1.0)
        vm.resume()
        runCurrent()
        pc.detail = pc.detail.copy(report = Report(language = "zh"))
        openDialog()
        assertEquals("zf_001", state.dialog?.voice)
        assertEquals(1, pc.count("startVoice zh [bm_george, zf_001]"))
        vm.dismissDialog()
        pc.detail = pc.detail.copy(startVoice = "af_heart") // chapters added to a library book: its own voice
        openDialog()
        assertEquals("af_heart", state.dialog?.voice)
        assertEquals(1, pc.calls.count { it.startsWith("startVoice") })
    }

    @Test
    fun anotherLanguageRestoresItsLastVoice() = test {
        memory.saved = ConvertVoice(mapOf("en" to "bm_george", "zh" to "zf_001"), "zh", 1.0)
        vm.resume()
        runCurrent()
        pc.detail = pc.detail.copy(startVoice = "zf_001")
        openDialog()
        vm.pickLanguage("en")
        assertTrue(state.dialog!!.choosing)
        vm.convert() // waits for the voice
        assertEquals("d1", state.dialog?.detail?.id)
        runCurrent()
        assertEquals("bm_george" to false, state.dialog?.let { it.voice to it.choosing })
        assertEquals(listOf(Triple("en", "bm_george", 1.0)), memory.remembered)
    }

    @Test
    fun onlyTheNewestPickCounts() = test {
        vm.resume()
        runCurrent()
        openDialog()
        val late = pc.hold("startVoice zh []")
        vm.pickLanguage("zh")
        runCurrent()
        vm.pickVoice("af_heart", 1.5) // only the speed: still waiting
        assertTrue(state.dialog!!.choosing)
        vm.pickVoice("bm_george", 1.5) // by hand
        assertFalse(state.dialog!!.choosing)
        late.complete(Unit)
        runCurrent()
        assertEquals("bm_george" to 1.5, state.dialog?.let { it.voice to it.speed })

        val closed = pc.hold("startVoice zh []")
        vm.pickLanguage("zh")
        runCurrent()
        vm.dismissDialog()
        openDialog()
        closed.complete(Unit)
        runCurrent()
        assertEquals("af_heart" to false, state.dialog?.let { it.voice to it.choosing })
    }

    @Test
    fun aFailedLanguagePickKeepsTheVoice() = test {
        vm.resume()
        runCurrent()
        openDialog()
        pc.refused["startVoice zh []"] = ServerTooOld()
        vm.pickLanguage("zh")
        runCurrent()
        assertEquals("af_heart" to false, state.dialog?.let { it.voice to it.choosing })
        assertTrue(state.actionError is ServerTooOld)
    }

    @Test
    fun theVoicesAreReadAgainAfterAResume() = test {
        val shown = vm.resume()
        runCurrent()
        openDialog()
        openDialog()
        assertEquals(1, pc.count("info"))
        shown.cancel()
        vm.resume()
        runCurrent()
        openDialog()
        assertEquals(2, pc.count("info"))
    }

    @Test
    fun theDialogClosesWhenItsBookCantBeConverted() = test {
        vm.resume()
        runCurrent()
        openDialog()
        advanceTimeBy(2_001)
        assertEquals("d1", state.dialog?.detail?.id)
        pc.drafts = listOf(FakeConvertApi.readyDraft("d1", convert = false)) // converted from the PC's page
        advanceTimeBy(2_001)
        assertNull(state.dialog)
    }

    @Test
    fun convertFinishesWithNoScreen() = test {
        val shown = vm.resume()
        runCurrent()
        openDialog()
        val approving = pc.hold("approve d1 af_heart 1.0 [2, 3]")
        vm.convert()
        runCurrent()
        assertNull(state.dialog)
        assertEquals(setOf("d1"), state.starting)
        shown.cancel() // the phone is turned while the request runs
        approving.complete(Unit)
        pc.drafts = listOf(FakeConvertApi.readyDraft("d1", convert = false))
        runCurrent()
        assertTrue(state.starting.isEmpty())
        assertFalse(state.drafts!!.single().actions.convert) // it asked again by itself
        assertEquals(1, pc.count("approve d1 af_heart 1.0 [2, 3]"))
    }

    @Test
    fun confirmDoesTheActionOnce() = test {
        val old = vm.resume()
        runCurrent()
        vm.ask(ConfirmAction.DiscardDraft("d1"))
        old.cancel()
        vm.resume()
        runCurrent()
        assertEquals(ConfirmAction.DiscardDraft("d1"), state.confirm)
        vm.dismissConfirm()
        vm.confirm()
        runCurrent()
        assertEquals(0, pc.count("discardDraft d1"))
        for (action in listOf(ConfirmAction.DiscardDraft("d1"), ConfirmAction.CancelDraft("d2"),
            ConfirmAction.CancelJob("j3"))) {
            vm.ask(action)
            vm.confirm()
            vm.confirm() // a second tap
        }
        runCurrent()
        assertNull(state.confirm)
        assertEquals(listOf("discardDraft d1", "cancelDraft d2", "cancelJob j3"),
            pc.calls.filter { it.startsWith("discard") || it.startsWith("cancel") })
    }

    @Test
    fun aRefusedConvertCanBeTriedAgain() = test {
        vm.resume()
        runCurrent()
        pc.refused["draft d1"] = ApiError(409, "No")
        openDialog()
        assertNull(state.dialog)
        assertTrue(state.starting.isEmpty())
        assertEquals("No", state.actionError?.message)
        pc.refused.clear()
        openDialog() // the next action clears the error
        assertNull(state.actionError)

        pc.refused["approve d1 af_heart 1.0 [2, 3]"] = ApiError(409, "Not now")
        vm.convert()
        runCurrent()
        assertTrue(state.starting.isEmpty()) // its button works again
        assertEquals("Not now", state.actionError?.message) // the refresh after it worked
        assertNull(state.error)
        pc.refused.clear()
        openDialog()
        vm.convert()
        runCurrent()
        assertNull(state.actionError)
        assertEquals(2, pc.count("approve d1 af_heart 1.0 [2, 3]"))
    }

    @Test
    fun anActionsErrorStaysUntilTheNextAction() = test {
        val shown = vm.resume()
        runCurrent()
        pc.refused["cancelJob j1"] = ApiError(409, "Already done")
        vm.ask(ConfirmAction.CancelJob("j1"))
        vm.confirm()
        runCurrent()
        assertEquals("Already done", state.actionError?.message)
        advanceTimeBy(10_001) // the list is read again and again
        assertEquals("Already done", state.actionError?.message)
        assertNull(state.error)

        pc.failure = IOException("timeout") // both are kept
        advanceTimeBy(2_001)
        assertEquals(UiError.CantReach("http://pc:8000"), state.error)
        assertEquals("Already done", state.actionError?.message)
        pc.failure = null
        advanceTimeBy(2_001)
        assertNull(state.error)
        shown.cancel() // the phone is turned
        vm.resume()
        runCurrent()
        assertEquals("Already done", state.actionError?.message)

        vm.ask(ConfirmAction.DiscardDraft("d1")) // only asked: nothing is done yet
        assertEquals("Already done", state.actionError?.message)
        vm.confirm()
        runCurrent()
        assertNull(state.actionError)
    }

    @Test
    fun pairingAgainDropsAnActionsError() = test {
        vm.resume()
        runCurrent()
        pc.refused["cancelJob j1"] = ApiError(409, "Already done")
        vm.ask(ConfirmAction.CancelJob("j1"))
        vm.confirm()
        runCurrent()
        assertEquals("Already done", state.actionError?.message)
        paired = FakeConvertApi("http://other:8000")
        advanceTimeBy(2_001)
        assertNull(state.actionError)
    }
}
