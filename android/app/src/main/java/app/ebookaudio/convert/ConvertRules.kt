package app.ebookaudio.convert

import app.ebookaudio.api.Draft
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.VoiceDetail
import app.ebookaudio.api.VoiceLanguage

/**
 * A draft's status line: [status] (null to show only the partial count) and, when only some chapters are in the
 * library, [converted] of [total]. The screen turns it into text (A-017).
 */
data class StatusLabel(val status: DraftStatus?,val converted: Int? = null, val total: Int = 0)

/** The approve button: convert all again, approve all, or convert [Some.count] chapters. */
sealed interface ApproveLabel {
    data object AllAgain : ApproveLabel
    data object All : ApproveLabel
    data class Some(val count: Int) : ApproveLabel
}

/** Kept chapters of the book use [voice] at [speed]×, unlike the new ones. */
data class MixedVoice(val voice: String, val speed: Double?)

/**
 * What the Convert tab works out on the phone, because it depends on what is picked on screen, the language
 * picked last or the app's language. What a draft or job allows, its list, and the default chapters come from the PC
 * (A-028). Pure functions, unit-tested in ConvertRulesTest. They return values, not text, so the screens can localize
 * them.
 */
object ConvertRules {
    /** "ready for review", or "converted 3 of 12" when only some chapters are in the library (D-035). */
    fun statusLabel(d: Draft): StatusLabel {
        val some = d.converted.isNotEmpty() && d.converted.size < d.chapters
        if (!some) return StatusLabel(d.status)
        return StatusLabel(if (d.status == DraftStatus.DONE) null else d.status, d.converted.size, d.chapters)
    }

    /** Chapters not converted yet (the "New only" button). */
    fun newOnly(d: DraftDetail): Set<Int> =
        (1..(d.report?.chapters?.size ?: 0)).filter { it !in d.converted.toSet() }.toSet()

    fun canApprove(d: DraftDetail, picked: Set<Int>) = picked.isNotEmpty() && d.actions.approve

    fun approveLabel(d: DraftDetail, picked: Set<Int>): ApproveLabel {
        val all = d.report?.chapters?.size ?: 0
        val n = picked.size
        return when {
            n == all && d.status == DraftStatus.DONE -> ApproveLabel.AllAgain
            n == all -> ApproveLabel.All
            else -> ApproveLabel.Some(n)
        }
    }

    /** A warning when kept chapters of the book use another voice or speed than the new ones would. */
    fun mixedVoiceWarning(d: DraftDetail, picked: Set<Int>, voice: String, speed: Double): MixedVoice? {
        val kept = d.converted.count { it !in picked }
        val bookVoice = d.bookVoice ?: return null
        if (kept == 0) return null
        if (voice == bookVoice && speed == d.bookSpeed) return null
        return MixedVoice(bookVoice, d.bookSpeed)
    }

    /** The language a voice speaks, from the PC's list (desktop D-043); null for a voice it no longer offers. */
    fun languageOf(languages: List<VoiceLanguage>, voice: String): String? =
        languages.firstOrNull { voice in it.voices }?.code

    /**
     * The voice's language when it isn't the book's (a Chinese voice for an English book), or null: they match, or
     * either is unknown (A-025).
     */
    fun otherLanguage(languages: List<VoiceLanguage>, voice: String, bookLanguage: String?): String? {
        val lang = languageOf(languages, voice) ?: return null
        return if (bookLanguage.isNullOrBlank() || lang == bookLanguage) null else lang
    }

    /**
     * The language Upload starts on (app.js setVoiceLanguages): the one last picked ([lastLang]) while the PC still
     * offers it, else the app's. Which voice to show in it, the PC says (desktop D-078).
     */
    fun startLanguage(languages: List<VoiceLanguage>, lastLang: String?, appLanguage: String): String =
        lastLang?.takeIf { l -> languages.any { it.code == l } }
            ?: if (appLanguage.startsWith("zh")) "zh" else "en"

    /**
     * What to call a voice, like the PC's page (desktop D-046): "Nicole · American woman, deep, calm (af_nicole)".
     * [word] gives the localized text for: us_female, us_male, gb_female, gb_male, female, male, low, high, slow,
     * fast, join, and numbered_female / numbered_male / label / label_plain, which hold %1$s… placeholders filled
     * here. A numbered voice's name already says woman or man.
     */
    fun voiceLabel(d: VoiceDetail, word: (String) -> String): String {
        val name = d.name ?: word("numbered_${d.gender}").format("%03d".format(d.number ?: 0))
        val who = if (d.name == null) null else word(if (d.accent != null) "${d.accent}_${d.gender}" else d.gender)
        val desc = (listOfNotNull(who) + d.traits.map(word)).joinToString(word("join"))
        return if (desc.isEmpty()) word("label_plain").format(name, d.id) else word("label").format(name, desc, d.id)
    }

    private val UPLOADABLE = Regex("""\.(epub|azw3|mobi|pdf|txt)$""", RegexOption.IGNORE_CASE)

    /** Book files the server cleans. */
    fun isUploadable(name: String) = UPLOADABLE.containsMatchIn(name)

    /** Only an EPUB can be an already-cleaned book (.std.epub). */
    fun canBeCleaned(name: String) = name.endsWith(".epub", ignoreCase = true)

    fun isPdf(name: String) = name.endsWith(".pdf", ignoreCase = true)
}
