package app.ebookaudio.api

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.MissingFieldException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okio.BufferedSink
import okio.source
import java.io.IOException
import java.io.InputStream
import java.net.URLEncoder
import java.util.concurrent.TimeUnit

/** The PC answered 401: the token is missing, wrong or was replaced with --new-token (D-037). */
class NotPaired : IOException("This phone isn't paired with the PC: scan the QR code on the PC's page again")

/** The PC's answer lacks fields the Convert tab needs: it runs an epub2ear older than desktop D-057 (A-028). */
class ServerTooOld : IOException("Update epub2ear on the PC")

/**
 * The answer isn't what the PC sends: something else answered at its address, such as a Wi-Fi login page, or the data
 * is damaged (A-034). An IOException like the others here, so a screen that handles those handles this too.
 */
class BadAnswer(cause: Throwable) : IOException("The answer didn't come from epub2ear", cause)

/**
 * Any other refusal, with the server's {"detail": "...", "code": "..."}: the message to show, and [errorCode] to check
 * ([ErrorCodes]; null from a PC older than desktop D-057). [code] is the HTTP status.
 */
class ApiError(val code: Int, message: String, val errorCode: String? = null) : IOException(message)

/** A book file to upload, streamed from [open] (a ContentResolver stream: never held in memory, A-012). Each call
 * of [open] must return a fresh stream from the start: a retry reads the file again. */
class UploadFile(val name: String, val size: Long, val open: () -> InputStream)

/** Calls to one paired PC. Every request carries `Authorization: Bearer <token>`. */
class ApiClient(override val baseUrl: String, private val token: String, http: OkHttpClient) : ConvertApi, LibraryApi {
    val client: OkHttpClient = http.newBuilder()
        .addInterceptor { chain ->
            chain.proceed(chain.request().newBuilder().header("Authorization", "Bearer $token").build())
        }
        .build()

    /** Uploads can be hundreds of MB over a slow VPN. */
    private val uploads: OkHttpClient = client.newBuilder()
        .writeTimeout(10, TimeUnit.MINUTES)
        .readTimeout(10, TimeUnit.MINUTES)
        .build()

    fun url(path: String): String = "$baseUrl/api/v1$path"

    /** Without the token: this client adds the header itself, and [MediaAuth] for the player and image loader. */
    override fun fileUrl(bookId: String, name: String): String = url("/books/${enc(bookId)}/files/${enc(name)}")

    /** The sample's audio, blocking: the PC makes it on the first request (up to ~20 s while its model loads). */
    override fun voiceSampleBytes(voice: String): ByteArray =
        client.newCall(Request.Builder().url(url("/voices/${enc(voice)}/sample")).build()).execute().use { r ->
            check(r)
            r.body.bytes()
        }

    private fun call(request: Request, http: OkHttpClient = client): String =
        http.newCall(request).execute().use { r ->
            check(r)
            r.body.string()
        }

    /** GET a JSON path, blocking. */
    fun get(path: String): String = call(Request.Builder().url(url(path)).build())

    private fun post(path: String, json: String = "{}"): String =
        call(Request.Builder().url(url(path)).post(json.toRequestBody(JSON_TYPE)).build())

    private fun put(path: String, json: String): String =
        call(Request.Builder().url(url(path)).put(json.toRequestBody(JSON_TYPE)).build())

    private fun delete(path: String): String = call(Request.Builder().url(url(path)).delete().build())

    private suspend inline fun <reified T> decode(crossinline block: () -> String): T =
        withContext(Dispatchers.IO) { JSON.decodeFromString<T>(block()) }

    /** Every JSON answer is read through this or [convertIo]. What can't be read is a [BadAnswer]. */
    private suspend inline fun <reified T> io(crossinline block: () -> String): T =
        try { decode<T>(block) } catch (e: SerializationException) { throw BadAnswer(e) }

    /** [io] for drafts and jobs: a missing field means the PC is too old for the Convert tab. */
    @OptIn(ExperimentalSerializationApi::class)
    private suspend inline fun <reified T> convertIo(crossinline block: () -> String): T =
        try {
            decode<T>(block)
        } catch (_: MissingFieldException) { // a SerializationException too, so it comes first
            throw ServerTooOld()
        } catch (e: SerializationException) {
            throw BadAnswer(e)
        }

    override suspend fun info(): Info = io { get("/info") }
    override suspend fun books(): List<BookSummary> = io { get("/books") }
    override suspend fun book(id: String): Book = io { get("/books/${enc(id)}") }
    override suspend fun deleteBook(id: String) { io<Ok> { delete("/books/${enc(id)}") } }

    override suspend fun drafts(): List<Draft> = convertIo { get("/drafts") }
    override suspend fun draft(id: String): DraftDetail = convertIo { get("/drafts/${enc(id)}") }
    suspend fun draftChapter(id: String, index: Int): DraftChapter = io { get("/drafts/${enc(id)}/chapters/$index") }
    override suspend fun jobs(): List<Job> = convertIo { get("/jobs") }

    /** A PC older than desktop D-078 doesn't have this route. */
    override suspend fun startVoice(lang: String, prefer: List<String>): StartVoice =
        try {
            convertIo { get("/voices/start?lang=${enc(lang)}" + prefer.joinToString("") { "&prefer=${enc(it)}" }) }
        } catch (e: ApiError) {
            throw if (e.code == 404) ServerTooOld() else e
        }

    /** Converts the chosen chapters (1-based). */
    override suspend fun approve(id: String, voice: String, speed: Double, chapters: List<Int>): JobCreated = io {
        post("/drafts/${enc(id)}/approve", Json.encodeToString(ApproveRequest.serializer(),
            ApproveRequest(voice, speed, chapters)))
    }
    override suspend fun cancelDraft(id: String): Job = convertIo { post("/drafts/${enc(id)}/cancel") }
    override suspend fun discardDraft(id: String) { io<Ok> { delete("/drafts/${enc(id)}") } }
    override suspend fun cancelJob(id: String): Job = convertIo { post("/jobs/${enc(id)}/cancel") }

    /** The PC's speech engine (Settings, A-025). */
    suspend fun ttsSettings(): TtsSettings = io { get("/settings/tts") }

    /** Switches the PC's engine. 409 while a conversion runs or when the PC's start fixed it; 400 for one not set up. */
    suspend fun setTts(backend: String): TtsSettings =
        io { put("/settings/tts", Json.encodeToString(TtsChoice.serializer(), TtsChoice(backend))) }

    /** The voice samples kept on the PC, and deleting them (the next ▶ makes each again). */
    suspend fun voiceSamples(): SampleCount = io { get("/voices/samples") }
    suspend fun deleteVoiceSamples(): SampleCount = io { delete("/voices/samples") }

    /** Uploads a book to clean (POST /drafts); [auto] converts right after cleaning, [ocrLang] is a scan's language. */
    suspend fun upload(file: UploadFile, voice: String, speed: Double, auto: Boolean, ocr: String,
                       ocrLang: String = "en", progress: (Long) -> Unit = {}): DraftCreated =
        io { multipart("/drafts", file, progress, "voice" to voice, "speed" to speed.toString(),
            "auto" to auto.toString(), "ocr" to ocr, "ocr_lang" to ocrLang) }

    /** Uploads an already-cleaned .std.epub (POST /drafts/cleaned); it converts right away. */
    suspend fun uploadCleaned(file: UploadFile, voice: String, speed: Double,
                              progress: (Long) -> Unit = {}): DraftCreated =
        io { multipart("/drafts/cleaned", file, progress, "voice" to voice, "speed" to speed.toString()) }

    private fun multipart(path: String, file: UploadFile, progress: (Long) -> Unit,
                          vararg fields: Pair<String, String>): String {
        val body = MultipartBody.Builder().setType(MultipartBody.FORM).apply {
            fields.forEach { (k, v) -> addFormDataPart(k, v) }
            addFormDataPart("file", file.name, StreamBody(file, progress))
        }.build()
        return call(Request.Builder().url(url(path)).post(body).build(), uploads)
    }

    /**
     * Streams the file into the request; reports bytes written. Not one-shot: each write reopens the file, so OkHttp
     * can send it again on a fresh connection when a pooled one turns out closed (the server drops idle connections
     * after 5 s, e.g. while a dialog was open).
     */
    private class StreamBody(private val file: UploadFile, private val progress: (Long) -> Unit) : RequestBody() {
        override fun contentType(): MediaType = "application/octet-stream".toMediaType()
        override fun contentLength(): Long = if (file.size > 0) file.size else -1
        override fun isOneShot(): Boolean = false
        override fun writeTo(sink: BufferedSink) {
            file.open().source().use { source ->
                var written = 0L
                while (true) {
                    val n = source.read(sink.buffer, 64 * 1024L)
                    if (n == -1L) break
                    sink.emitCompleteSegments()
                    written += n
                    progress(written)
                }
            }
        }
    }

    companion object {
        private val JSON_TYPE = "application/json".toMediaType()

        fun enc(s: String): String = URLEncoder.encode(s, "UTF-8").replace("+", "%20")

        /** Throws [NotPaired] for 401 and [ApiError] for any other error status. */
        fun check(r: Response) {
            if (r.code == 401) throw NotPaired()
            if (!r.isSuccessful && r.code != 416) throw error(r)
        }

        private fun error(r: Response): ApiError {
            val body = runCatching { JSON.parseToJsonElement(r.peekBody(16_384).string()).jsonObject }.getOrNull()
            // a 422's detail is a list: not a message to show
            fun text(key: String) = runCatching { body?.get(key)?.jsonPrimitive?.content }.getOrNull()
            return ApiError(r.code, text("detail") ?: "The PC answered ${r.code}", text("code"))
        }
    }
}

@kotlinx.serialization.Serializable
data class Ok(val ok: Boolean = true)
