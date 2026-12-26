package app.ebookaudio.convert

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.ebookaudio.api.ConvertApi
import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.Info
import app.ebookaudio.api.Job
import app.ebookaudio.api.NotPaired
import app.ebookaudio.api.ServerTooOld
import app.ebookaudio.api.VoiceLanguage
import app.ebookaudio.settings.VoiceMemory
import app.ebookaudio.ui.UiError
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.IOException
import kotlinx.coroutines.Job as CoroutineJob

data class ConvertUiState(
    /** The paired PC, whose drafts and jobs these are. */
    val api: ConvertApi? = null,
    /** Null until the PC has answered. */
    val drafts: List<Draft>? = null,
    val jobs: List<Job> = emptyList(),
    /** Why the last refresh failed. The next one that works clears it. */
    val error: UiError? = null,
    /** Why the last action failed. It stays until the next action, whatever the refreshes say (A-030). */
    val actionError: IOException? = null,
    val notPaired: Boolean = false,
    /** The PC must be updated first (A-028): nothing is loading. */
    val tooOld: Boolean = false,
    /** Drafts whose Convert is on its way. */
    val starting: Set<String> = emptySet(),
    /** The voice dialog of a Convert tap. */
    val dialog: QuickConvert? = null,
    /** The action the user is asked to confirm. */
    val confirm: ConfirmAction? = null,
)

/**
 * A ready book to convert in one tap: its detail, the chapters Convert sends, and the voice picked so far. It keeps
 * its own [languages], because the PC's are read again when the screen comes back.
 */
data class QuickConvert(
    val detail: DraftDetail,
    val picked: Set<Int>,
    val languages: List<VoiceLanguage>,
    val voice: String,
    val speed: Double,
    /** Another language was picked, and the PC hasn't said yet which voice to show. */
    val choosing: Boolean = false,
    /** "Convert anyway?" is open over the dialog. */
    val askAnyway: Boolean = false,
)

/** What the user is asked about before it is done on the PC. */
sealed interface ConfirmAction {
    data class DiscardDraft(val id: String) : ConfirmAction
    data class CancelDraft(val id: String) : ConfirmAction
    data class CancelJob(val id: String) : ConfirmAction
}

/**
 * The Convert screen's state (A-029). It belongs to the activity, because switching tabs drops the screen's
 * navigation entry. [connect] gives the paired PC, the same object until the phone is paired again. [follower] is told
 * about the conversions to follow (A-036).
 */
class ConvertViewModel(
    private val connect: suspend () -> ConvertApi?,
    private val memory: VoiceMemory,
    private val follower: ConversionFollower = ConversionFollower.None,
    private val pollMs: Long = 2_000,
) : ViewModel() {
    private val state = MutableStateFlow(ConvertUiState())
    val uiState: StateFlow<ConvertUiState> = state.asStateFlow()

    private var polling: CoroutineJob? = null
    private var info: Info? = null
    private var choosing: CoroutineJob? = null // asks the PC for the voice of the language picked in the dialog
    private var asked = 0 // refreshes started
    private var shown = 0 // the latest of them whose answer is in the state

    /** The screen is shown: polls the PC until the returned job is cancelled. Only the latest call's loop runs. */
    fun resume(): CoroutineJob {
        info = null // the PC's voices are read again: the speech engine may have changed in Settings
        polling?.cancel()
        return viewModelScope.launch {
            while (true) {
                refresh()
                delay(pollMs)
            }
        }.also { polling = it }
    }

    /** Asks the PC again. A late answer never replaces a newer one, or one from a newly paired PC. */
    private suspend fun refresh() {
        val mine = ++asked
        val a = connect()
        if (a !== state.value.api) { // first call, or paired again: nothing of the old PC stays
            info = null
            state.value = ConvertUiState(api = a)
        }
        if (a == null) {
            state.update { it.copy(notPaired = true) }
            return
        }
        fun show(change: (ConvertUiState) -> ConvertUiState) {
            if (mine < shown) return
            shown = mine
            update(a, change)
        }
        try {
            val jobs = a.jobs()
            val drafts = a.drafts()
            if (state.value.api === a) follower.seen(a.baseUrl, drafts, jobs)
            show { s ->
                // the dialog can stay open for long: it closes when its book can't be converted like this any more
                val dialog = s.dialog?.takeIf { q -> drafts.any { it.id == q.detail.id && it.actions.convert } }
                s.copy(jobs = jobs, drafts = drafts, error = null, notPaired = false, tooOld = false, dialog = dialog)
            }
        } catch (_: NotPaired) {
            show { it.copy(notPaired = true) }
        } catch (e: ServerTooOld) {
            show { it.copy(tooOld = true, error = UiError.Failed(e)) }
        } catch (_: IOException) {
            show { it.copy(error = UiError.CantReach(a.baseUrl)) }
        }
    }

    /** Changes the state, unless the phone was paired again since [a] was asked. */
    private fun update(a: ConvertApi, change: (ConvertUiState) -> ConvertUiState) =
        state.update { if (it.api === a) change(it) else it }

    /** Runs an action. It clears the last action's error first. */
    private suspend fun attempt(a: ConvertApi, block: suspend () -> Unit) {
        update(a) { it.copy(actionError = null) }
        try {
            block()
        } catch (e: IOException) {
            update(a) { it.copy(actionError = e) }
        }
    }

    fun ask(action: ConfirmAction) = state.update { it.copy(confirm = action) }

    fun dismissConfirm() = state.update { it.copy(confirm = null) }

    /** Yes to the question: does it on the PC. */
    fun confirm() {
        val action = state.value.confirm ?: return
        val a = state.value.api
        dismissConfirm()
        if (a == null) return
        viewModelScope.launch {
            attempt(a) {
                when (action) {
                    is ConfirmAction.DiscardDraft -> a.discardDraft(action.id)
                    is ConfirmAction.CancelDraft -> a.cancelDraft(action.id)
                    is ConfirmAction.CancelJob -> a.cancelJob(action.id)
                }
            }
            refresh()
        }
    }

    /** Convert on a ready book: opens the voice dialog, starting where Review would (A-025). */
    fun openDialog(id: String) {
        val a = state.value.api ?: return
        update(a) { it.copy(starting = it.starting + id) }
        viewModelScope.launch {
            attempt(a) {
                val languages = (info ?: a.info().also { if (state.value.api === a) info = it }).languages
                val detail = a.draft(id)
                val saved = memory.convertVoice()
                val dialog = QuickConvert(detail, detail.defaultChapters.toSet(), languages,
                    a.startVoiceFor(detail, saved), detail.startSpeed ?: saved.speed)
                choosing?.cancel()
                update(a) { it.copy(dialog = dialog) }
            }
            update(a) { it.copy(starting = it.starting - id) }
        }
    }

    private fun changeDialog(change: (QuickConvert) -> QuickConvert) =
        state.update { s -> s.copy(dialog = s.dialog?.let(change)) }

    /** A voice or speed picked in the dialog, also remembered for next time. */
    fun pickVoice(voice: String, speed: Double) {
        val dialog = state.value.dialog ?: return
        val languages = dialog.languages
        if (voice != dialog.voice) choosing?.cancel() // picked by hand: a late answer doesn't replace it
        changeDialog { it.copy(voice = voice, speed = speed, choosing = it.choosing && voice == it.voice) }
        viewModelScope.launch { memory.rememberConvertVoice(ConvertRules.languageOf(languages, voice), voice, speed) }
    }

    /** A language picked in the dialog: the PC says which voice to show, of the ones remembered here (desktop D-078). */
    fun pickLanguage(lang: String) {
        val a = state.value.api ?: return
        choosing?.cancel()
        changeDialog { it.copy(choosing = true) }
        choosing = viewModelScope.launch {
            attempt(a) {
                val voice = a.startVoice(lang, memory.convertVoice())
                state.value.dialog?.let { pickVoice(voice, it.speed) }
            }
            changeDialog { it.copy(choosing = false) }
        }
    }

    fun askAnyway(open: Boolean) = changeDialog { it.copy(askAnyway = open) }

    fun dismissDialog() {
        choosing?.cancel()
        state.update { it.copy(dialog = null) }
    }

    /** Approves the dialog's book, with its chapters and the voice picked there. */
    fun convert() {
        val q = state.value.dialog?.takeIf { !it.choosing } ?: return
        val a = state.value.api ?: return
        val id = q.detail.id
        update(a) { it.copy(dialog = null, starting = it.starting + id) }
        viewModelScope.launch {
            attempt(a) {
                val job = a.approve(id, q.voice, q.speed, q.picked.sorted())
                if (state.value.api === a) follower.started(a.baseUrl, q.detail.file, job.jobId, id)
            }
            refresh()
            update(a) { it.copy(starting = it.starting - id) }
        }
    }
}
