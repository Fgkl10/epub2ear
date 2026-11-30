package app.ebookaudio.convert

import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import app.ebookaudio.R
import app.ebookaudio.api.DraftDetail
import app.ebookaudio.api.DraftStatus
import app.ebookaudio.api.JobStatus
import app.ebookaudio.api.VoiceLanguage

/** Text for the values ConvertRules returns, from the string resources (A-017). */

private const val UNKNOWN_STATUS = "?" // a status only a newer PC has

@Composable
fun draftStatusText(status: DraftStatus): String = when (status) {
    DraftStatus.CLEANING -> stringResource(R.string.status_cleaning)
    DraftStatus.REVIEW -> stringResource(R.string.status_review)
    DraftStatus.QUEUED -> stringResource(R.string.status_queued)
    DraftStatus.CONVERTING -> stringResource(R.string.status_converting)
    DraftStatus.DONE -> stringResource(R.string.status_done)
    DraftStatus.ERROR -> stringResource(R.string.status_error)
    DraftStatus.UNKNOWN -> UNKNOWN_STATUS
}

@Composable
fun statusText(label: StatusLabel): String {
    val partial = label.converted?.let { stringResource(R.string.status_partial, it, label.total) }
    val status = label.status?.let { draftStatusText(it) }
    return listOfNotNull(status, partial).joinToString(" · ")
}

@Composable
fun jobStatusText(status: JobStatus): String = when (status) {
    JobStatus.QUEUED -> stringResource(R.string.job_queued)
    JobStatus.RUNNING -> stringResource(R.string.job_running)
    JobStatus.DONE -> stringResource(R.string.job_done)
    JobStatus.ERROR -> stringResource(R.string.job_error)
    JobStatus.CANCELLED -> stringResource(R.string.job_cancelled)
    JobStatus.UNKNOWN -> UNKNOWN_STATUS
}

@Composable
fun approveText(label: ApproveLabel): String = when (label) {
    ApproveLabel.AllAgain -> stringResource(R.string.approve_all_again)
    ApproveLabel.All -> stringResource(R.string.approve_all)
    is ApproveLabel.Some -> pluralStringResource(R.plurals.approve_some, label.count, label.count)
}

@Composable
fun mixedVoiceText(m: MixedVoice): String = stringResource(R.string.mixed_voice, m.voice, m.speed.toString())

/** What converting [picked] with [voice] would get wrong (A-025): a voice in another language, voices mixed. */
@Composable
fun convertWarnings(d: DraftDetail, picked: Set<Int>, voice: String, speed: Double,
                    languages: List<VoiceLanguage>): List<String> {
    val out = mutableListOf<String>()
    val book = d.report?.language
    ConvertRules.otherLanguage(languages, voice, book)?.let { lang ->
        out += stringResource(R.string.wrong_language, languageName(book.orEmpty()), voice, languageName(lang))
    }
    ConvertRules.mixedVoiceWarning(d, picked, voice, speed)?.let { out += mixedVoiceText(it) }
    return out
}

/** The question before a conversion with [warnings]: Convert anyway, or go back and pick another voice. */
@Composable
fun ConvertAnyway(warnings: List<String>, onYes: () -> Unit, onNo: () -> Unit) {
    AlertDialog(
        onDismissRequest = onNo,
        text = { Text((warnings + stringResource(R.string.convert_anyway_question)).joinToString("\n\n")) },
        confirmButton = { TextButton(onClick = onYes) { Text(stringResource(R.string.convert_anyway)) } },
        dismissButton = { TextButton(onClick = onNo) { Text(stringResource(R.string.back)) } },
    )
}
