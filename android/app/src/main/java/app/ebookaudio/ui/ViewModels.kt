package app.ebookaudio.ui

import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivity
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewmodel.compose.viewModel
import app.ebookaudio.convert.ConvertViewModel
import app.ebookaudio.graph
import app.ebookaudio.library.BookViewModel
import app.ebookaudio.library.LibraryViewModel

/*
 * Makes the ViewModels from AppGraph (A-003, A-029). Convert and Library belong to the activity: switching tabs drops
 * Convert's navigation entry, and a ViewModel in it would go too. A book's belongs to its navigation entry.
 */

@Composable
fun convertViewModel(): ConvertViewModel {
    val graph = LocalContext.current.graph
    return viewModel(LocalActivity.current as ComponentActivity) {
        ConvertViewModel({ graph.api() }, graph.settings, graph.conversions)
    }
}

@Composable
fun libraryViewModel(): LibraryViewModel {
    val graph = LocalContext.current.graph
    return viewModel(LocalActivity.current as ComponentActivity) {
        LibraryViewModel(createSavedStateHandle(), { graph.api() }, graph.library, graph.downloads)
    }
}

@Composable
fun bookViewModel(bookId: String): BookViewModel {
    val graph = LocalContext.current.graph
    return viewModel { BookViewModel(bookId, createSavedStateHandle(), { graph.api() }, graph.library, graph.downloads) }
}
