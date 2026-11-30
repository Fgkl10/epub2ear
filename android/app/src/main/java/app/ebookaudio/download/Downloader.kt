package app.ebookaudio.download

import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.Book
import app.ebookaudio.api.BookChapter
import app.ebookaudio.api.JSON
import app.ebookaudio.library.LocalLibrary
import app.ebookaudio.library.Versions
import okhttp3.Call
import okhttp3.Request
import okhttp3.Response
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.concurrent.CancellationException

/**
 * Copies a book from the PC to the phone (A-006). Each chapter goes to `<audio>.part`; a retry continues it with
 * `Range: bytes=<have>-` (the PC answers 206), then the file is renamed into place and the local book.json is
 * rewritten, so every finished chapter is playable at once. A changed chapter (D-038) replaces the old copy only
 * when its new file is complete. `<audio>.part-version` says which version the part is of: a part of another version
 * is never continued (A-027). One use each: after [cancel] it stays stopped.
 */
class Downloader(private val api: ApiClient, private val library: LocalLibrary) {
    fun interface Progress {
        fun update(doneBytes: Long, totalBytes: Long, chapter: String)
    }

    companion object {
        private fun part(dest: File) = File(dest.path + ".part")
        private fun partVersion(dest: File) = File(dest.path + ".part-version")

        /** How much of [dest] is downloaded so far, 0 when nothing is. */
        fun partSize(dest: File): Long = part(dest).length()

        /** Deletes the unfinished download of [dest]; a finished file stays. */
        fun discardPart(dest: File) {
            part(dest).delete()
            partVersion(dest).delete()
        }
    }

    @Volatile private var call: Call? = null
    @Volatile private var cancelled = false

    /** Stops at once, from any thread, even in a stalled read. The download throws [CancellationException]. */
    fun cancel() {
        cancelled = true
        call?.cancel()
    }

    private fun checkCancelled() {
        if (cancelled) throw CancellationException("Download stopped")
    }

    private fun <T> request(request: Request, block: (Response) -> T): T {
        val c = api.client.newCall(request)
        call = c
        checkCancelled() // after setting call: a cancel() before that didn't reach it
        try {
            return c.execute().use(block)
        } catch (e: IOException) {
            checkCancelled() // a cancelled call fails with an IOException
            throw e
        }
    }

    /** The book on the PC. */
    fun book(bookId: String): Book =
        request(Request.Builder().url(api.url("/books/${ApiClient.enc(bookId)}")).build()) { r ->
            ApiClient.check(r)
            JSON.decodeFromString<Book>(r.body.string())
        }

    /**
     * Downloads the missing or changed chapters ([wanted] numbers, or all). [server] is the book on the PC, fetched
     * when null. Returns the local book.
     */
    fun download(
        bookId: String,
        wanted: Set<Int>? = null,
        server: Book? = null,
        progress: Progress = Progress { _, _, _ -> },
    ): Book {
        val remote = server ?: book(bookId)
        var local = library.book(bookId)
        val todo = Versions.toDownload(local, remote, wanted)
        val total = todo.sumOf { it.sizeBytes }
        var done = 0L
        library.dir(bookId).mkdirs()
        remote.cover?.let { name ->
            val cover = library.file(bookId, name)
            if (!cover.exists()) fetch(api.fileRequestUrl(bookId, name), cover)
        }
        for (chapter in todo) {
            checkCancelled()
            progress.update(done, total, chapter.title)
            val dest = library.audio(bookId, chapter)
            keepOnlySameVersion(dest, chapter)
            fetch(api.fileRequestUrl(bookId, chapter.audio), dest) { n ->
                progress.update(done + n, total, chapter.title)
            }
            partVersion(dest).delete()
            done += chapter.sizeBytes
            local = Versions.merge(local, remote, chapter)
            library.save(local)
        }
        progress.update(total, total, "")
        return Versions.merge(local, remote).also { library.save(it) }
    }

    /** Drops a part of another version (or an unknown one), and notes the version about to be fetched. */
    private fun keepOnlySameVersion(dest: File, chapter: BookChapter) {
        val version = "${chapter.sizeBytes}-${chapter.updatedMs}"
        val noted = partVersion(dest)
        if (noted.exists() && noted.readText() == version) return
        discardPart(dest)
        if (part(dest).exists()) throw IOException("Can't delete ${part(dest).name}")
        noted.writeText(version)
    }

    /** One file, resumable. [onBytes] gets the bytes of this file written so far. */
    fun fetch(url: String, dest: File, onBytes: (Long) -> Unit = {}) {
        val part = part(dest)
        val have = if (part.exists()) part.length() else 0L
        val request = Request.Builder().url(url).apply { if (have > 0) header("Range", "bytes=$have-") }.build()
        request(request) { r ->
            ApiClient.check(r)
            if (r.code == 416) return@request // the part file is already whole
            val append = r.code == 206
            // the whole file's size: from "Content-Range: bytes a-b/size" on a resume, else the body's length
            val expected = r.headers["Content-Range"]?.substringAfterLast('/')?.toLongOrNull()
                ?: if (append) null else r.body.contentLength().takeIf { it >= 0 }
            var written = if (append) have else 0L
            FileOutputStream(part, append).use { out ->
                r.body.byteStream().use { input ->
                    val buffer = ByteArray(64 * 1024)
                    var lastReport = 0L
                    while (true) {
                        checkCancelled()
                        val n = input.read(buffer)
                        if (n < 0) break
                        out.write(buffer, 0, n)
                        written += n
                        if (written - lastReport >= 256 * 1024) {
                            onBytes(written)
                            lastReport = written
                        }
                    }
                }
            }
            if (expected != null && written != expected) throw IOException("Download cut off at $written of $expected bytes")
            onBytes(written)
        }
        LocalLibrary.moveInto(part, dest)
    }
}
