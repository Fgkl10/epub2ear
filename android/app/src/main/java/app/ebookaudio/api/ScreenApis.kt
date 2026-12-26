package app.ebookaudio.api

/*
 * What the ViewModels call on the PC (A-029). ApiClient implements both, and the ViewModel tests use fakes, so polling
 * can be tested with virtual time.
 */

/** The Convert tab's calls. */
interface ConvertApi {
    val baseUrl: String
    suspend fun info(): Info
    suspend fun drafts(): List<Draft>
    suspend fun draft(id: String): DraftDetail
    suspend fun jobs(): List<Job>
    suspend fun approve(id: String, voice: String, speed: Double, chapters: List<Int>): JobCreated
    suspend fun cancelDraft(id: String): Job
    suspend fun discardDraft(id: String)
    suspend fun cancelJob(id: String): Job

    /**
     * The voice to show for a language (desktop D-078): the first of [prefer] that the PC offers and that speaks it,
     * else the language's default. [prefer] can have voices of any language.
     */
    suspend fun startVoice(lang: String, prefer: List<String>): StartVoice

    /** A voice sample's audio, blocking. */
    fun voiceSampleBytes(voice: String): ByteArray
}

/** The Library and Book screens' calls. */
interface LibraryApi {
    val baseUrl: String
    suspend fun books(): List<BookSummary>
    suspend fun book(id: String): Book
    suspend fun deleteBook(id: String)

    /** A file URL the player or image loader can fetch by itself. */
    fun fileUrl(bookId: String, name: String): String
}
