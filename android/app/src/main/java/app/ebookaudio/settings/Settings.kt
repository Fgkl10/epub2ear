package app.ebookaudio.settings

import android.content.Context
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import app.ebookaudio.pairing.Pairing
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.store by preferencesDataStore("settings")

/** Where a book was left: the chapter's number in the book (D-035) and the time in it. */
data class Position(val chapter: Int, val ms: Long) {
    fun encode(): String = "$chapter:$ms"

    companion object {
        fun decode(text: String?): Position? {
            val parts = text?.split(":") ?: return null
            if (parts.size != 2) return null
            val chapter = parts[0].toIntOrNull() ?: return null
            val ms = parts[1].toLongOrNull() ?: return null
            return if (chapter >= 1 && ms >= 0) Position(chapter, ms) else null
        }
    }
}

/**
 * The voice for converting, remembered like the PC's page keeps it in the browser (desktop D-043, A-025): the last
 * voice picked for each language ([voices], by language code), the last language picked, and the last speed.
 */
data class ConvertVoice(val voices: Map<String, String> = emptyMap(), val lang: String? = null, val speed: Double = 1.0)

/** Reads and saves the remembered voice for converting. */
interface VoiceMemory {
    suspend fun convertVoice(): ConvertVoice

    /** Remembers [voice] for its language [lang] (null: a voice the PC doesn't list) and [speed]. */
    suspend fun rememberConvertVoice(lang: String?, voice: String, speed: Double)
}

/** Small settings in app-private DataStore: the paired PC, playback speed, and each book's position. */
class Settings(private val context: Context) : VoiceMemory {
    private val baseUrl = stringPreferencesKey("base_url")
    private val token = stringPreferencesKey("token")
    private val pcName = stringPreferencesKey("pc_name")
    private val speed = floatPreferencesKey("speed")
    private val lastBook = stringPreferencesKey("last_book")
    private val textSize = floatPreferencesKey("text_size")
    private val showText = booleanPreferencesKey("show_text")
    private val convertLang = stringPreferencesKey("convert_lang")
    private val convertSpeed = floatPreferencesKey("convert_speed")
    private fun positionKey(bookId: String): Preferences.Key<String> = stringPreferencesKey("pos:$bookId")
    private fun convertVoiceKey(lang: String): Preferences.Key<String> = stringPreferencesKey("$CONVERT_VOICE$lang")

    val convertVoiceFlow: Flow<ConvertVoice> = context.store.data.map { p ->
        val voices = p.asMap().entries.mapNotNull { (k, v) ->
            if (k.name.startsWith(CONVERT_VOICE) && v is String) k.name.removePrefix(CONVERT_VOICE) to v else null
        }.toMap()
        ConvertVoice(voices, p[convertLang], p[convertSpeed]?.toDouble() ?: 1.0)
    }

    override suspend fun convertVoice(): ConvertVoice = convertVoiceFlow.first()

    override suspend fun rememberConvertVoice(lang: String?, voice: String, speed: Double) {
        context.store.edit {
            if (lang != null && voice.isNotBlank()) {
                it[convertVoiceKey(lang)] = voice
                it[convertLang] = lang
            }
            it[convertSpeed] = speed.toFloat()
        }
    }

    val pairing: Flow<Pairing?> = context.store.data.map { p ->
        val b = p[baseUrl]
        val t = p[token]
        if (b != null && t != null) Pairing(b, t, p[pcName] ?: "") else null
    }

    suspend fun pair(pairing: Pairing) = context.store.edit {
        it[baseUrl] = pairing.baseUrl
        it[token] = pairing.token
        it[pcName] = pairing.pcName
    }

    suspend fun unpair() = context.store.edit {
        it.remove(baseUrl)
        it.remove(token)
        it.remove(pcName)
    }

    val speedFlow: Flow<Float> = context.store.data.map { it[speed] ?: 1f }
    suspend fun setSpeed(value: Float) = context.store.edit { it[speed] = value }

    /** Read-along text size in sp (A-015). */
    val textSizeFlow: Flow<Float> = context.store.data.map { it[textSize] ?: TEXT_SIZE_DEFAULT }
    suspend fun setTextSize(value: Float) =
        context.store.edit { it[textSize] = value.coerceIn(TEXT_SIZE_MIN, TEXT_SIZE_MAX) }

    /** The player shows the chapter text (true) or the cover (false). */
    val showTextFlow: Flow<Boolean> = context.store.data.map { it[showText] ?: true }
    suspend fun setShowText(value: Boolean) = context.store.edit { it[showText] = value }

    val lastBookFlow: Flow<String?> = context.store.data.map { it[lastBook] }

    fun positionFlow(bookId: String): Flow<Position?> =
        context.store.data.map { Position.decode(it[positionKey(bookId)]) }

    suspend fun position(bookId: String): Position? = positionFlow(bookId).first()

    suspend fun savePosition(bookId: String, position: Position) = context.store.edit {
        it[positionKey(bookId)] = position.encode()
        it[lastBook] = bookId
    }

    suspend fun forget(bookId: String) = context.store.edit { it.remove(positionKey(bookId)) }

    companion object {
        private const val CONVERT_VOICE = "convert_voice:"
        const val TEXT_SIZE_DEFAULT = 18f
        const val TEXT_SIZE_MIN = 12f
        const val TEXT_SIZE_MAX = 32f
        const val TEXT_SIZE_STEP = 2f
    }
}
