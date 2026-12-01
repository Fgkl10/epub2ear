package app.ebookaudio.ui

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import app.ebookaudio.R
import app.ebookaudio.api.ApiClient
import app.ebookaudio.graph
import app.ebookaudio.pairing.Pairing
import kotlinx.serialization.SerializationException
import java.io.IOException

/**
 * The PC's version and the app's, one under the other (A-033). They are only shown, never compared: the PC and the
 * app can be built from different commits and still work together (that is what api_version is for).
 */
@Composable
fun VersionTexts(pairing: Pairing?) {
    val context = LocalContext.current
    if (pairing != null) Text(stringResource(R.string.pc_version, pcVersion(pairing)))
    val own = remember {
        context.packageManager.getPackageInfo(context.packageName, 0).versionName.orEmpty()
    }
    Text(stringResource(R.string.app_version, own.ifBlank { stringResource(R.string.version_unknown) }))
}

/**
 * The state belongs to this pairing, and a new pairing cancels the request. The request uses this pairing's address,
 * not the saved one, so a late answer from another PC is never shown.
 */
@Composable
private fun pcVersion(pairing: Pairing): String {
    val graph = LocalContext.current.graph
    var version by remember(pairing) { mutableStateOf<String?>(null) }
    var failed by remember(pairing) { mutableStateOf(false) }
    LaunchedEffect(pairing) {
        try {
            version = ApiClient(pairing.baseUrl, pairing.token, graph.http).info().version
        } catch (e: IOException) {
            failed = true // the speech engine section below shows why
        } catch (e: SerializationException) {
            failed = true // not the PC's answer, such as a Wi-Fi login page
        }
    }
    val v = version
    return when {
        failed -> stringResource(R.string.version_failed)
        v == null -> stringResource(R.string.version_loading)
        v.isBlank() || v == "unknown" -> stringResource(R.string.version_unknown) // a PC before desktop D-063, or no git there
        else -> v
    }
}
