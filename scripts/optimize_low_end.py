from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()
app_gradle = project / "app/build.gradle.kts"
manifest = project / "app/src/main/AndroidManifest.xml"
ui = project / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
viewmodel = project / "app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"
player = project / "app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"

for path in (app_gradle, manifest, ui, viewmodel, player):
    if not path.is_file():
        raise SystemExit(f"Required CINORA file is missing: {path}")

# Lifecycle-aware collection pauses UI state observation while the app is backgrounded.
gradle = app_gradle.read_text(encoding="utf-8")
dependency = '    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.4")\n'
if "lifecycle-runtime-compose" not in gradle:
    anchor = '    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.11.0")\n'
    if anchor not in gradle:
        raise SystemExit("Lifecycle dependency anchor missing")
    gradle = gradle.replace(anchor, anchor + dependency, 1)
app_gradle.write_text(gradle, encoding="utf-8")

xml = manifest.read_text(encoding="utf-8")
xml = xml.replace(
    '<uses-feature android:name="android.software.leanback" android:required="true" />',
    '<uses-feature android:name="android.software.leanback" android:required="false" />'
)
xml = xml.replace(
    '<supports-screens\n        android:smallScreens="false"',
    '<supports-screens\n        android:smallScreens="true"'
)
manifest.write_text(xml, encoding="utf-8")

source = ui.read_text(encoding="utf-8")
source = source.replace("import androidx.compose.runtime.collectAsState\n", "")
if "import androidx.lifecycle.compose.collectAsStateWithLifecycle" not in source:
    anchor = "import androidx.compose.runtime.Composable\n"
    if anchor not in source:
        raise SystemExit("Compose import anchor missing in AppUi.kt")
    source = source.replace(
        anchor,
        anchor + "import androidx.lifecycle.compose.collectAsStateWithLifecycle\n",
        1
    )
source = source.replace(
    "viewModel.state.collectAsState()",
    "viewModel.state.collectAsStateWithLifecycle()"
)
if "collectAsStateWithLifecycle()" not in source:
    raise SystemExit("Lifecycle-aware state collection was not applied")
ui.write_text(source, encoding="utf-8")

vm = viewmodel.read_text(encoding="utf-8")
for import_line in (
    "import kotlinx.coroutines.Dispatchers\n",
    "import kotlinx.coroutines.async\n",
    "import kotlinx.coroutines.coroutineScope\n"
):
    if import_line.strip() not in vm:
        vm = vm.replace("import kotlinx.coroutines.Job\n",
                        "import kotlinx.coroutines.Job\n" + import_line, 1)
if "private var homeJob: Job? = null" not in vm:
    anchor = "    private var peopleSearchJob: Job? = null\n"
    if anchor not in vm:
        raise SystemExit("ViewModel job declaration anchor missing")
    vm = vm.replace(anchor, anchor + "    private var homeJob: Job? = null\n", 1)

old_refresh = """    fun refreshHome() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val trending = repository.trending()
                val movies = repository.popularMovies()
                val series = repository.popularSeries()
                _state.update {
                    it.copy(loading = false, trending = trending, movies = movies, series = series, error = null)
                }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.localizedMessage ?: "Не удалось загрузить каталог") }
            }
        }
    }"""
new_refresh = """    fun refreshHome() {
        homeJob?.cancel()
        homeJob = viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val (trending, movies, series) = coroutineScope {
                    val trendingTask = async(Dispatchers.IO) { repository.trending() }
                    val moviesTask = async(Dispatchers.IO) { repository.popularMovies() }
                    val seriesTask = async(Dispatchers.IO) { repository.popularSeries() }
                    Triple(trendingTask.await(), moviesTask.await(), seriesTask.await())
                }
                _state.update {
                    it.copy(loading = false, trending = trending, movies = movies, series = series, error = null)
                }
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.localizedMessage ?: "Не удалось загрузить каталог") }
            }
        }
    }"""
if old_refresh in vm:
    vm = vm.replace(old_refresh, new_refresh, 1)
elif "val trendingTask = async(Dispatchers.IO)" not in vm:
    raise SystemExit("Home refresh implementation anchor missing")
viewmodel.write_text(vm, encoding="utf-8")

ps = player.read_text(encoding="utf-8")
if "import androidx.media3.exoplayer.DefaultLoadControl" not in ps:
    anchor = "import androidx.media3.exoplayer.ExoPlayer\n"
    if anchor not in ps:
        raise SystemExit("ExoPlayer import anchor missing")
    ps = ps.replace(anchor, "import androidx.media3.exoplayer.DefaultLoadControl\n" + anchor, 1)
old_player = """    val exoPlayer = remember(sourceUri) {
        ExoPlayer.Builder(context).build().apply {
            setMediaItem(androidx.media3.common.MediaItem.fromUri(sourceUri))
            prepare()
            playWhenReady = true
        }
    }"""
new_player = """    val exoPlayer = remember(sourceUri) {
        val loadControl = DefaultLoadControl.Builder()
            .setBufferDurationsMs(
                15_000, // minimum buffer
                30_000, // maximum buffer
                1_000,  // start playback
                3_000   // resume after rebuffering
            )
            .setPrioritizeTimeOverSizeThresholds(true)
            .build()
        ExoPlayer.Builder(context)
            .setLoadControl(loadControl)
            .build()
            .apply {
                setMediaItem(androidx.media3.common.MediaItem.fromUri(sourceUri))
                prepare()
                playWhenReady = true
            }
    }"""
if old_player in ps:
    ps = ps.replace(old_player, new_player, 1)
elif "setBufferDurationsMs(" not in ps:
    raise SystemExit("Player construction anchor missing")
player.write_text(ps, encoding="utf-8")

print("CINORA low-memory and lifecycle optimizations applied; visual components and features retained.")
