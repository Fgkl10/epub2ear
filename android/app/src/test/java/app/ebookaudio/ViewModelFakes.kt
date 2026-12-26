package app.ebookaudio

import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.api.BookSummary
import app.ebookaudio.api.ConvertApi
import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftActions
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.DraftStage
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.Info
import app.ebookaudio.api.Job
import app.ebookaudio.api.JobActions
import app.ebookaudio.api.JobCreated
import app.ebookaudio.api.JobStatus
import app.ebookaudio.api.LibraryApi
import app.ebookaudio.api.StartVoice
import app.ebookaudio.api.VoiceLanguage
import app.ebookaudio.download.DownloadActions
import app.ebookaudio.download.QueueItem
import app.ebookaudio.settings.ConvertVoice
import app.ebookaudio.settings.VoiceMemory
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.withContext
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description
import java.io.IOException

/**
 * Runs viewModelScope on virtual time, shared with runTest. A polling loop never goes idle, so the tests use
 * runCurrent() and advanceTimeBy(), not advanceUntilIdle().
 */
@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule : TestWatcher() {
    val dispatcher = StandardTestDispatcher()
    override fun starting(description: Description) = Dispatchers.setMain(dispatcher)
    override fun finished(description: Description) = Dispatchers.resetMain()
}

/** Answers calls by name: [failure] fails all of them, [refused] only the ones it names, and [hold] makes the next one wait. */
open class FakePc {
    val calls = mutableListOf<String>()
    var failure: IOException? = null
    val refused = mutableMapOf<String, IOException>()
    private val held = mutableMapOf<String, CompletableDeferred<Unit>>()

    /** The next call named [name] reads its answer now, but returns it only when the result is completed. */
    fun hold(name: String) = CompletableDeferred<Unit>().also { held[name] = it }

    fun count(name: String) = calls.count { it == name }

    protected suspend fun <T> answer(name: String, value: () -> T): T {
        calls += name
        val error = failure ?: refused[name]
        val result = if (error == null) value() else null
        // like ApiClient: cancelling doesn't stop a blocking request, only its answer is dropped
        held.remove(name)?.let { withContext(NonCancellable) { it.await() } }
        currentCoroutineContext().ensureActive()
        if (error != null) throw error
        @Suppress("UNCHECKED_CAST")
        return result as T
    }
}

class FakeConvertApi(override val baseUrl: String = "http://pc:8000") : FakePc(), ConvertApi {
    var drafts: List<Draft> = listOf(readyDraft("d1"))
    var jobs = listOf(job("j1"))
    var detail = DraftDetail("d1", status = DraftStatus.REVIEW, actions = actions(), defaultChapters = listOf(3, 2))
    var languages = listOf(VoiceLanguage("en", listOf("af_heart", "bm_george"), "af_heart"),
        VoiceLanguage("zh", listOf("zf_001"), "zf_001"))

    override suspend fun info() = answer("info") { Info(apiVersion = 1, languageList = languages) }
    override suspend fun drafts() = answer("drafts") { drafts }
    override suspend fun draft(id: String) = answer("draft $id") { detail }
    override suspend fun jobs() = answer("jobs") { jobs }
    override suspend fun startVoice(lang: String, prefer: List<String>) = answer("startVoice $lang $prefer") {
        val l = languages.first { it.code == lang }
        StartVoice(lang, prefer.firstOrNull { it in l.voices } ?: l.defaultVoice)
    }
    override suspend fun approve(id: String, voice: String, speed: Double, chapters: List<Int>) =
        answer("approve $id $voice $speed $chapters") { JobCreated("j1") }
    override suspend fun cancelDraft(id: String) = answer("cancelDraft $id") { job("j1") }
    override suspend fun discardDraft(id: String) = answer("discardDraft $id") { }
    override suspend fun cancelJob(id: String) = answer("cancelJob $id") { job(id) }
    override fun voiceSampleBytes(voice: String) = ByteArray(0)

    companion object {
        fun actions(convert: Boolean = true) =
            DraftActions(convert = convert, approve = true, cancel = false, review = true, listen = false, discard = true)

        fun readyDraft(id: String, convert: Boolean = true) = Draft(id, status = DraftStatus.REVIEW,
            stage = DraftStage.READY, actions = actions(convert), defaultChapters = listOf(2, 3))

        fun job(id: String) = Job(id, status = JobStatus.RUNNING, actions = JobActions(true), visible = true)
    }
}

class FakeLibraryApi(override val baseUrl: String = "http://pc:8000") : FakePc(), LibraryApi {
    var books = listOf(BookSummary(id = "b1", title = "Book 1"))
    var book = book("b1", 1, 2, 3)

    override suspend fun books() = answer("books") { books }
    override suspend fun book(id: String) = answer("book") { book }
    override suspend fun deleteBook(id: String) = answer("deleteBook $id") { }
    override fun fileUrl(bookId: String, name: String) = "$baseUrl/$bookId/$name"

    companion object {
        fun chapter(number: Int) = BookChapter(index = number - 1, number = number, title = "Chapter $number",
            audio = "ch00$number.m4a", sizeBytes = 100, updatedMs = 1)

        fun book(id: String, vararg numbers: Int) = Book(id = id, title = id, chapters = numbers.map { chapter(it) })
    }
}

class FakeVoiceMemory(var saved: ConvertVoice = ConvertVoice()) : VoiceMemory {
    val remembered = mutableListOf<Triple<String?, String, Double>>()

    override suspend fun convertVoice() = saved
    override suspend fun rememberConvertVoice(lang: String?, voice: String, speed: Double) {
        remembered += Triple(lang, voice, speed)
    }
}

class FakeDownloads : FakePc(), DownloadActions {
    override val items = MutableStateFlow(emptyList<QueueItem>())
    var added = emptyList<BookChapter>()
    var badData = false
    var onDelete: (String) -> Unit = {}

    override fun add(book: Book, chapters: List<BookChapter>) {
        calls += "add ${book.id} ${chapters.map { it.number }}"
        items.value += chapters.map { item(book.id, it.number) }
    }

    override suspend fun addAll(api: LibraryApi, bookId: String) = answer("addAll $bookId") {
        require(!badData)
        added
    }

    override fun remove(which: (QueueItem) -> Boolean) {
        items.value = items.value.filterNot(which)
    }

    override fun retry(which: (QueueItem) -> Boolean) {
        items.value = items.value.map { if (which(it)) it.copy(failure = null) else it }
    }

    override suspend fun deleteFromPhone(bookId: String) = onDelete(bookId)

    companion object {
        fun item(bookId: String, number: Int) =
            QueueItem("$bookId-$number", bookId, bookId, number, "Chapter $number", "ch00$number.m4a")
    }
}
