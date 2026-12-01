package app.ebookaudio

import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.MediaAuth
import app.ebookaudio.pairing.Pairing
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test

/** AND-23: the token for the player and the image loader is a header, and only for the paired PC (A-035). */
class MediaAuthTest {
    private val pc = MockWebServer()
    private val other = MockWebServer()
    private var pairing: Pairing? = null
    private val auth = MediaAuth { pairing }
    private val client = OkHttpClient.Builder().addInterceptor(auth).build()

    @Before
    fun start() {
        pc.start()
        other.start()
    }

    @After
    fun stop() {
        pc.shutdown()
        other.shutdown()
    }

    private fun get(url: String) = client.newCall(Request.Builder().url(url).build()).execute().close()

    @Test
    fun onlyThePairedPcsApiGetsTheToken() {
        pairing = Pairing("http://10.251.93.75:8000", "first")
        val url = "http://10.251.93.75:8000/api/v1/books/b/files/ch000.m4a"
        assertEquals("Bearer first", auth.header(url))
        for (elsewhere in listOf(
            "http://10.251.93.76:8000/api/v1/books/b/files/ch000.m4a", // another host
            "http://10.251.93.75:9000/api/v1/books/b/files/ch000.m4a", // another port
            "https://10.251.93.75:8000/api/v1/books/b/files/ch000.m4a", // another scheme
            "http://10.251.93.75:8000@evil.example/api/v1/books/b/files/ch000.m4a", // the PC is only a user name here
            "http://10.251.93.75:8000.evil.example/api/v1/x",
            "http://10.251.93.75:8000/static/app.js", // not the API
            "http://10.251.93.75:8000/api/v1/../../x",
            "file:///data/user/0/app/files/books/b/ch000.m4a",
            "",
        )) assertNull(elsewhere, auth.header(elsewhere))
        pairing = Pairing("http://MY-PC.example", "named") // upper case, and the default port
        assertEquals("Bearer named", auth.header("http://my-pc.example:80/api/v1/books/b/files/cover.jpg"))
    }

    @Test
    fun pairingAgainTakesEffectAtOnce() {
        val url = "http://10.251.93.75:8000/api/v1/books/b/files/ch000.m4a"
        assertNull(auth.header(url)) // not paired
        pairing = Pairing("http://10.251.93.75:8000", "first")
        assertEquals("Bearer first", auth.header(url))
        pairing = Pairing("http://10.251.93.75:8000", "second")
        assertEquals("Bearer second", auth.header(url))
        pairing = Pairing("http://192.168.1.5:8000", "third") // an old playlist's URL: not this PC's token
        assertNull(auth.header(url))
        pairing = null
        assertNull(auth.header(url))
    }

    @Test
    fun theImageLoadersRequestsCarryTheHeaderAndNoTokenInTheUrl() {
        val base = pc.url("/").toString().trimEnd('/')
        pairing = Pairing(base, "secret")
        pc.enqueue(MockResponse())
        get(ApiClient(base, "secret", OkHttpClient()).fileUrl("book é", "cover 1.jpg"))
        val r = pc.takeRequest()
        assertEquals("/api/v1/books/book%20%C3%A9/files/cover%201.jpg", r.path)
        assertEquals("Bearer secret", r.getHeader("Authorization"))
        assertFalse(r.requestUrl.toString().contains("secret"))
    }

    @Test
    fun aRedirectToAnotherServerLosesTheHeader() { // such as a Wi-Fi login page that answers for the PC
        val base = pc.url("/").toString().trimEnd('/')
        pairing = Pairing(base, "secret")
        pc.enqueue(MockResponse().setResponseCode(302).setHeader("Location", other.url("/api/v1/login").toString()))
        other.enqueue(MockResponse())
        get("$base/api/v1/books/b/files/cover.jpg")
        assertEquals("Bearer secret", pc.takeRequest().getHeader("Authorization"))
        assertNull(other.takeRequest().getHeader("Authorization"))
    }
}
