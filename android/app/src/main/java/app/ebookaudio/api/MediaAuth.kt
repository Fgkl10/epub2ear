package app.ebookaudio.api

import app.ebookaudio.pairing.Pairing
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.Response

/**
 * The token for what the player, the media notification and the image loader fetch from the PC by themselves, as a
 * header: never in the URL, which other apps can see (A-035). [pairing] is asked for each request, on the thread that
 * loads it, so pairing again takes effect at once. The token only goes to the paired PC's API.
 */
class MediaAuth(private val pairing: () -> Pairing?) : Interceptor {
    /** The Authorization header for [url], or null when it isn't the paired PC's. */
    fun header(url: String): String? {
        val target = url.toHttpUrlOrNull() ?: return null // a file on the phone
        val paired = pairing() ?: return null
        val pc = paired.baseUrl.toHttpUrlOrNull() ?: return null
        val same = target.scheme == pc.scheme && target.host == pc.host && target.port == pc.port
        return if (same && target.encodedPath.startsWith("/api/v1/")) "Bearer ${paired.token}" else null
    }

    /** For the image loader. OkHttp drops the header when a redirect leads to another host. */
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val header = header(request.url.toString()) ?: return chain.proceed(request)
        return chain.proceed(request.newBuilder().header("Authorization", header).build())
    }
}
