package app.ebookaudio

import android.app.Application
import android.content.Context
import app.ebookaudio.api.ApiClient
import app.ebookaudio.api.MediaAuth
import app.ebookaudio.convert.AppConversions
import app.ebookaudio.convert.SampleStore
import app.ebookaudio.convert.WatchStore
import app.ebookaudio.download.AppDownloads
import app.ebookaudio.download.DownloadActions
import app.ebookaudio.download.DownloadQueue
import app.ebookaudio.download.QueueRunner
import app.ebookaudio.library.LocalLibrary
import app.ebookaudio.pairing.Pairing
import app.ebookaudio.settings.Settings
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import java.io.File
import java.util.concurrent.TimeUnit

class EbookAudioApp : Application(), SingletonImageLoader.Factory {
    lateinit var graph: AppGraph
        private set

    override fun onCreate() {
        super.onCreate()
        graph = AppGraph(this)
    }

    /** Coil's image loader for every screen: it loads the PC's covers with the header (A-035). */
    override fun newImageLoader(context: PlatformContext): ImageLoader = ImageLoader.Builder(context)
        .components { add(OkHttpNetworkFetcherFactory(callFactory = { graph.images })) }
        .build()
}

/** The app's few long-lived objects, made once (no DI framework: A-003). */
class AppGraph(context: Context) {
    val http: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .build()
    val settings = Settings(context)

    /** Only called on loading threads, so reading the settings may block (A-035). */
    val mediaAuth = MediaAuth { runBlocking { settings.pairing.first() } }
    val images: OkHttpClient = http.newBuilder().addInterceptor(mediaAuth).build()
    val library = LocalLibrary(File(context.filesDir, "books"))
    val samples = SampleStore(File(context.filesDir, "voice-samples"))

    /** The download list and what works through it (A-027); outside books/, which "Delete all downloads" empties. */
    val queue = DownloadQueue(File(context.filesDir, "downloads.json"))
    val runner = QueueRunner(queue, library)

    /** Work that must finish even when the screen that started it is gone (saving a position). */
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    val downloads: DownloadActions = AppDownloads(context.applicationContext, queue)

    /** The conversions the app will say the end of, and what starts following them (A-036). */
    val watches = WatchStore(File(context.filesDir, "conversions.json"))
    val conversions = AppConversions(context.applicationContext, watches)

    private var client: Pair<Pairing, ApiClient>? = null

    /**
     * A client for the paired PC, or null before pairing. It stays the same object while the pairing does, so a
     * ViewModel can tell that the phone was paired again (A-029).
     */
    suspend fun api(): ApiClient? {
        val pairing = settings.pairing.first() ?: return null
        return synchronized(this) {
            client?.takeIf { it.first == pairing }?.second
                ?: ApiClient(pairing.baseUrl, pairing.token, http).also { client = pairing to it }
        }
    }
}

val Context.graph: AppGraph get() = (applicationContext as EbookAudioApp).graph
