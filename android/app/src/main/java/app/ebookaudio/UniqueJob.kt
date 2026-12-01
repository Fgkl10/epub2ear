package app.ebookaudio

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.ListenableWorker
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequest
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.await
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.util.concurrent.TimeUnit

/** A request for [worker] that needs a network. Its retries wait [backoffS], 2 × [backoffS], … seconds. */
fun networkRequest(worker: Class<out ListenableWorker>, backoffS: Long): OneTimeWorkRequest.Builder =
    OneTimeWorkRequest.Builder(worker)
        .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
        // linear: one job can live long, and exponential delays would grow to hours
        .setBackoffCriteria(BackoffPolicy.LINEAR, backoffS, TimeUnit.SECONDS)

/**
 * The one WorkManager job called [name], which works through a saved list (A-027, A-036). Save the change to the list
 * first, then [start] it.
 */
class UniqueJob(private val name: String, private val request: () -> OneTimeWorkRequest) {
    private val scheduling = Mutex()

    suspend fun start(app: Context) = scheduling.withLock {
        val manager = WorkManager.getInstance(app)
        val states = manager.getWorkInfosForUniqueWorkFlow(name).first().map { it.state }
        val running = WorkInfo.State.RUNNING in states
        // A job that runs after the current one will see the new items.
        if (running && WorkInfo.State.BLOCKED in states) return@withLock
        // Running: follow it, since it may already have found the list empty (KEEP would lose the new items).
        // Waiting for its next try: replace it, to start now.
        val policy = if (running) ExistingWorkPolicy.APPEND_OR_REPLACE else ExistingWorkPolicy.REPLACE
        manager.enqueueUniqueWork(name, policy, request()).await()
    }
}
