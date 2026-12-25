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
elif "val trendingTask = async(Dispatchers.IO)" not in vm and "repository.homeCatalog()" not in vm:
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


if __import__("os").environ.get("CINORA_FINAL_ADAPTIVE_PASS") == "1":
    # Responsive layouts, bounded image decoding and catalog memory protection.
    ui = ui
    source = ui.read_text(encoding="utf-8")
    
    def replace_once(old, new, label):
        global source
        if old in source:
            source = source.replace(old, new, 1)
        elif new not in source:
            print(f"Optional responsive patch skipped (source variant): {label}")
    
    for line, anchor in [
        ("import androidx.compose.foundation.layout.FlowRow\n", "import androidx.compose.foundation.layout.Column\n"),
        ("import androidx.compose.foundation.layout.widthIn\n", "import androidx.compose.foundation.layout.Column\n"),
        ("import androidx.compose.ui.platform.LocalConfiguration\n", "import androidx.compose.ui.layout.ContentScale\n"),
        ("import androidx.compose.ui.platform.LocalContext\n", "import androidx.compose.ui.layout.ContentScale\n"),
        ("import coil3.request.ImageRequest\n", "import coil3.compose.AsyncImage\n"),
        ("import androidx.compose.ui.unit.Dp\n", "import androidx.compose.ui.unit.dp\n"),
    ]:
        if line.strip() not in source:
            if anchor not in source:
                raise SystemExit(f"Responsive import anchor missing: {anchor.strip()}")
            source = source.replace(anchor, anchor + line, 1)
    
    helper = '''
    @Composable
    private fun optimizedImageRequest(url: String?, width: Int, height: Int): ImageRequest? {
        val context = LocalContext.current
        return remember(url, width, height) {
            url?.let { ImageRequest.Builder(context).data(it).size(width, height).build() }
        }
    }
    
    @Composable
    private fun responsivePagePadding(): Dp {
        val width = LocalConfiguration.current.screenWidthDp
        return when {
            width < 600 -> 16.dp
            width < 900 -> 24.dp
            else -> 36.dp
        }
    }
    
    '''
    if "private fun optimizedImageRequest(" not in source:
        anchor = "private val TextMuted = Color(0xFF9A9CAD)\n"
        if anchor not in source: raise SystemExit("Responsive theme anchor missing")
        source = source.replace(anchor, anchor + helper, 1)
    
    replace_once(".padding(start = 32.dp, end = 24.dp, top = 13.dp, bottom = 13.dp),",
        ".padding(start = if (LocalConfiguration.current.screenWidthDp < 600) 12.dp else 32.dp, end = if (LocalConfiguration.current.screenWidthDp < 600) 10.dp else 24.dp, top = 10.dp, bottom = 10.dp),", "top bar padding")
    replace_once('fontSize = 24.sp, fontWeight = FontWeight.Black',
        'fontSize = if (LocalConfiguration.current.screenWidthDp < 600) 19.sp else 24.sp, fontWeight = FontWeight.Black', "brand size")
    replace_once("Spacer(Modifier.width(24.dp))",
        "Spacer(Modifier.width(if (LocalConfiguration.current.screenWidthDp < 600) 8.dp else 24.dp))", "brand spacing")
    replace_once("contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)",
        "contentPadding = PaddingValues(horizontal = if (LocalConfiguration.current.screenWidthDp < 600) 8.dp else 12.dp, vertical = 7.dp)", "navigation button padding")
    replace_once("Text(item.label, fontSize = 13.sp, fontWeight = if (highlighted)",
        "Text(item.label, fontSize = if (LocalConfiguration.current.screenWidthDp < 600) 11.sp else 13.sp, fontWeight = if (highlighted)", "navigation label")
    replace_once("contentPadding = PaddingValues(start = 42.dp, end = 42.dp, top = 28.dp, bottom = 48.dp)",
        "contentPadding = PaddingValues(start = responsivePagePadding(), end = responsivePagePadding(), top = 18.dp, bottom = 32.dp)", "home gutters")
    replace_once("modifier = Modifier.fillMaxWidth().height(310.dp).scale(scale)",
        "modifier = Modifier.fillMaxWidth().height(if (LocalConfiguration.current.screenWidthDp < 600) 235.dp else 310.dp).scale(scale)", "hero height")
    replace_once("Modifier.align(Alignment.CenterStart).width(460.dp).padding(start = 34.dp, top = 24.dp, bottom = 24.dp)",
        "Modifier.align(Alignment.CenterStart).fillMaxWidth(0.88f).padding(start = if (LocalConfiguration.current.screenWidthDp < 600) 16.dp else 34.dp, top = 18.dp, bottom = 18.dp)", "hero text width")
    replace_once("fontSize = 31.sp, lineHeight = 36.sp",
        "fontSize = if (LocalConfiguration.current.screenWidthDp < 600) 22.sp else 31.sp, lineHeight = if (LocalConfiguration.current.screenWidthDp < 600) 27.sp else 36.sp", "hero title")
    replace_once("model = item.backdropUrl ?: item.posterUrl,",
        "model = optimizedImageRequest(item.backdropUrl ?: item.posterUrl, 1280, 720),", "hero image request")
    replace_once('val scale by animateFloatAsState(if (focused) 1.075f else 1f, label = "posterScale")',
        'val scale by animateFloatAsState(if (focused) 1.035f else 1f, label = "posterScale")', "poster focus animation")
    replace_once("modifier = Modifier.width(150.dp).scale(scale)",
        "modifier = Modifier.width(if (LocalConfiguration.current.screenWidthDp < 600) 116.dp else 150.dp).scale(scale)", "poster width")
    replace_once("model = item.posterUrl,\n                    contentDescription = item.title,",
        "model = optimizedImageRequest(item.posterUrl, 240, 360),\n                    contentDescription = item.title,", "poster image request")
    replace_once("Column(Modifier.fillMaxSize().padding(horizontal = 36.dp, vertical = 20.dp)",
        "Column(Modifier.fillMaxSize().padding(horizontal = responsivePagePadding(), vertical = 16.dp)", "catalog gutters")
    
    old_filters = """        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                SettingDropdown("Жанр", genre, listOf("Любой жанр", "Боевик", "Приключения", "Комедия", "Драма", "Фантастика", "Ужасы", "Анимация")) { genre = it }
                SettingDropdown("Год", year, listOf("Любой год", "2026", "2025", "2024", "2023", "2022", "2021", "2020", "2010")) { year = it }
                SettingDropdown("Рейтинг", rating, listOf("Любой рейтинг", "6+", "7+", "8+")) { rating = it }
                Button(onClick = {
                    val genreId = when (genre) { "Боевик" -> "28"; "Приключения" -> "12"; "Комедия" -> "35"; "Драма" -> "18"; "Фантастика" -> "878"; "Ужасы" -> "27"; "Анимация" -> "16"; else -> null }
                    onFilters(genreId, year.toIntOrNull(), rating.takeWhile { it.isDigit() }.toDoubleOrNull())
                }) { Text("Применить") }
                TextButton(onClick = { genre = "Любой жанр"; year = "Любой год"; rating = "Любой рейтинг"; onFilters(null, null, null) }) { Text("Сбросить") }
            }"""
    new_filters = """        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                SettingDropdown("Жанр", genre, listOf("Любой жанр", "Боевик", "Приключения", "Комедия", "Драма", "Фантастика", "Ужасы", "Анимация")) { genre = it }
                SettingDropdown("Год", year, listOf("Любой год", "2026", "2025", "2024", "2023", "2022", "2021", "2020", "2010")) { year = it }
                SettingDropdown("Рейтинг", rating, listOf("Любой рейтинг", "6+", "7+", "8+")) { rating = it }
                Button(onClick = {
                    val genreId = when (genre) { "Боевик" -> "28"; "Приключения" -> "12"; "Комедия" -> "35"; "Драма" -> "18"; "Фантастика" -> "878"; "Ужасы" -> "27"; "Анимация" -> "16"; else -> null }
                    onFilters(genreId, year.toIntOrNull(), rating.takeWhile { it.isDigit() }.toDoubleOrNull())
                }) { Text("Применить") }
                TextButton(onClick = { genre = "Любой жанр"; year = "Любой год"; rating = "Любой рейтинг"; onFilters(null, null, null) }) { Text("Сбросить") }
            }"""
    replace_once(old_filters, new_filters, "catalog filters wrap")

    # Source variants may change filter contents while keeping one compact Row.
    catalog_start = source.find("private fun CatalogPage(")
    loading_start = source.find("        if (loading)", catalog_start)
    filter_row_start = source.rfind("        Row(", catalog_start, loading_start)
    if catalog_start >= 0 and loading_start > catalog_start and filter_row_start >= 0:
        line_end = source.find("\n", filter_row_start)
        filter_line = source[filter_row_start:line_end]
        if "verticalAlignment = Alignment.CenterVertically" in filter_line:
            wrapped_line = filter_line.replace("Row(", "FlowRow(", 1)
            wrapped_line = wrapped_line.replace("Arrangement.spacedBy(10.dp)", "Arrangement.spacedBy(8.dp)", 1)
            wrapped_line = wrapped_line.replace("verticalAlignment = Alignment.CenterVertically", "verticalArrangement = Arrangement.spacedBy(8.dp)", 1)
            source = source[:filter_row_start] + wrapped_line + source[line_end:]

    media_start = source.find("private fun MediaCard(")
    focus_state = source.find("var focused by remember { mutableStateOf(false) }", media_start)
    if media_start >= 0 and focus_state >= 0:
        source = source[:focus_state] + source[focus_state:].replace(
            "var focused by remember { mutableStateOf(false) }",
            "var focused by remember(item.id) { mutableStateOf(false) }", 1
        )

    replace_once("Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 42.dp, vertical = 34.dp)",
        "Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = responsivePagePadding(), vertical = 20.dp)", "detail gutters")
    replace_once("model = item.posterUrl,\n                contentDescription = item.title,",
        "model = optimizedImageRequest(item.posterUrl, 360, 540),\n                contentDescription = item.title,", "detail poster request")
    replace_once("modifier = Modifier.width(230.dp).height(345.dp).background(Panel, RoundedCornerShape(16.dp))",
        "modifier = Modifier.width(if (LocalConfiguration.current.screenWidthDp < 600) 112.dp else 230.dp).aspectRatio(2f / 3f).background(Panel, RoundedCornerShape(16.dp))", "detail poster size")
    replace_once("Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {\n                    Button(onClick = onPlay)",
        "FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {\n                    Button(onClick = onPlay)", "detail primary actions")
    replace_once("Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {\n                    OutlinedButton(onClick = onWatched)",
        "FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {\n                    OutlinedButton(onClick = onWatched)", "detail secondary actions")
    replace_once("Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 36.dp, vertical = 22.dp)",
        "Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = responsivePagePadding(), vertical = 18.dp)", "library gutters")
    replace_once("Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {\n            Button(onClick = onPickLocal)",
        "FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {\n            Button(onClick = onPickLocal)", "library actions")
    replace_once("Column(Modifier.fillMaxSize().padding(horizontal = 36.dp, vertical = 22.dp)",
        "Column(Modifier.fillMaxSize().padding(horizontal = responsivePagePadding(), vertical = 18.dp)", "saved/search gutters")
    replace_once("Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {\n            OutlinedButton(onClick = { peopleMode = false })",
        "FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {\n            OutlinedButton(onClick = { peopleMode = false })", "search mode actions")
    replace_once("modifier = Modifier.fillMaxWidth(0.65f),", "modifier = Modifier.fillMaxWidth(),", "search field width")
    replace_once('AsyncImage(model = person.profilePath?.let { "https://image.tmdb.org/t/p/w185$it" }, contentDescription = person.name, modifier = Modifier.size(72.dp, 88.dp), contentScale = ContentScale.Crop)',
        'AsyncImage(model = optimizedImageRequest(person.profilePath?.let { "https://image.tmdb.org/t/p/w185$it" }, 144, 176), contentDescription = person.name, modifier = Modifier.size(72.dp, 88.dp), contentScale = ContentScale.Crop)', "person image request")
    replace_once("Modifier.fillMaxSize().verticalScroll(rememberScrollState())\n            .padding(start = 42.dp, end = 42.dp, top = 28.dp, bottom = 42.dp)",
        "Modifier.fillMaxSize().verticalScroll(rememberScrollState())\n            .padding(start = responsivePagePadding(), end = responsivePagePadding(), top = 20.dp, bottom = 30.dp)", "settings gutters")
    replace_once("Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(16.dp)) {\n            SettingsGroup(\"ВОСПРОИЗВЕДЕНИЕ\", \"Качество видео и языковые предпочтения\", Modifier.weight(1f))",
        "FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {\n            SettingsGroup(\"ВОСПРОИЗВЕДЕНИЕ\", \"Качество видео и языковые предпочтения\", Modifier.weight(1f).widthIn(min = 300.dp))", "settings groups wrap")
    replace_once('SettingsGroup("ДАННЫЕ", "Управление локальной историей", Modifier.weight(1f))',
        'SettingsGroup("ДАННЫЕ", "Управление локальной историей", Modifier.weight(1f).widthIn(min = 300.dp))', "settings data group")
    replace_once('Text("Версия 2.0.0 · Android TV"', 'Text("Версия 2.1.0 · Android / Android TV"', "settings version label")
    replace_once('Text("2.0.0", color = Color(0xFFD3C7FF)', 'Text("2.1.0", color = Color(0xFFD3C7FF)', "settings version badge")
    replace_once("Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {\n                    OutlinedButton(onClick = onSearchVk)",
        "FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {\n                    OutlinedButton(onClick = onSearchVk)", "source picker actions")
    replace_once("modifier = Modifier.fillMaxWidth().background(Color(0xFF321D25)).padding(horizontal = 34.dp, vertical = 8.dp)",
        "modifier = Modifier.fillMaxWidth().background(Color(0xFF321D25)).padding(horizontal = responsivePagePadding(), vertical = 8.dp)", "error gutters")
    
    # Bound image and result collections, and keep pagination from retaining an unbounded catalog.
    source = source.replace('AsyncImage(model = item.backdropUrl, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxWidth().height(310.dp))',
        'AsyncImage(model = optimizedImageRequest(item.backdropUrl, 1280, 720), contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxWidth().height(310.dp))', 1)
    source = source.replace('Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {\n                                    TextButton(onClick = { onSearchEpisode("VK Видео", episodeQuery) })',
        'FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {\n                                    TextButton(onClick = { onSearchEpisode("VK Видео", episodeQuery) })', 1)
    source = source.replace('Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {\n            Text("Страница $page из $totalPages", color = TextMuted)\n            if (page < totalPages) OutlinedButton(onClick = onNextPage, enabled = !loading) { Text("Загрузить ещё") }\n        }',
        'FlowRow(verticalArrangement = Arrangement.spacedBy(6.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {\n            Text("Страница $page из $totalPages", color = TextMuted)\n            if (page < totalPages && items.size < 120) OutlinedButton(onClick = onNextPage, enabled = !loading) { Text("Загрузить ещё") }\n            if (items.size >= 120) Text("Показан безопасный лимит каталога: 120 карточек. Уточните фильтры для продолжения.", color = TextMuted, fontSize = 11.sp)\n        }', 1)
    source = source.replace('''            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text("Недавние запросы", color = TextMuted)''', '''            FlowRow(verticalArrangement = Arrangement.spacedBy(6.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Недавние запросы", color = TextMuted)''', 1)
    source = source.replace('Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {\n        Text(label, color = TextMain, fontSize = 13.sp, modifier = Modifier.weight(1f))',
        'Row(Modifier.widthIn(min = 132.dp, max = 220.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {\n        Text(label, color = TextMain, fontSize = 12.sp, modifier = Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis)', 1)
    ui.write_text(source, encoding="utf-8")
    
    vm = viewmodel.read_text(encoding="utf-8")
    if "private var catalogPageJob: Job? = null" not in vm:
        anchor = "    private var homeJob: Job? = null\n"
        if anchor not in vm: raise SystemExit("Catalog job declaration anchor missing")
        vm = vm.replace(anchor, anchor + "    private var catalogPageJob: Job? = null\n", 1)
    vm = vm.replace("""                        trending = trending,
                            movies = movies,
                            series = series,""", """                        trending = trending.take(24),
                            movies = movies.take(24),
                            series = series.take(24),""", 1)
    vm = vm.replace('val results = repository.search(query.trim())\n                _state.update { it.copy(searchResults = results, error = null) }',
        'val results = repository.search(query.trim()).take(60)\n                _state.update { it.copy(searchResults = results, error = null) }', 1)
    vm = vm.replace('_state.update { it.copy(people = repository.searchPeople(query.trim())) }',
        '_state.update { it.copy(people = repository.searchPeople(query.trim()).take(30)) }', 1)
    vm = vm.replace("""    fun loadCatalog(category: String) {
            activeCategory = category""", """    fun loadCatalog(category: String) {
            catalogPageJob?.cancel()
            activeCategory = category""", 1)
    vm = vm.replace("""    fun applyCatalogFilters(genreId: String?, year: Int?, minRating: Double?) {
            activeGenre = genreId;""", """    fun applyCatalogFilters(genreId: String?, year: Int?, minRating: Double?) {
            catalogPageJob?.cancel()
            activeGenre = genreId;""", 1)
    start = vm.find("    fun loadNextCatalogPage() {")
    end = vm.find("\n    fun loadSeasons(", start)
    if start < 0 or end < 0: raise SystemExit("Catalog pagination method anchor missing")
    if "maxRetainedCatalogItems = 120" not in vm:
        vm = vm[:start] + """    fun loadNextCatalogPage() {
            val current = _state.value
            val next = current.catalogPage + 1
            val maxRetainedCatalogItems = 120
            if (next > current.catalogTotalPages || current.loading || current.catalog.size >= maxRetainedCatalogItems) return
            if (catalogPageJob?.isActive == true) return
            catalogPageJob = viewModelScope.launch {
                _state.update { it.copy(loading = true) }
                try {
                    val (items, pages) = repository.filteredCatalog(activeCategory, next, activeGenre, activeYear, activeRating)
                    _state.update { state ->
                        val merged = (state.catalog + items).distinctBy { it.mediaType + ":" + it.id }.take(maxRetainedCatalogItems)
                        state.copy(loading = false, catalog = merged, catalogPage = next, catalogTotalPages = pages)
                    }
                } catch (e: kotlinx.coroutines.CancellationException) {
                    throw e
                } catch (e: Exception) {
                    _state.update { it.copy(loading = false, error = e.localizedMessage ?: "Не удалось загрузить следующую страницу") }
                }
            }
        }
    """ + vm[end:]
    viewmodel.write_text(vm, encoding="utf-8")
    
    # Release metadata for this substantial update.
    gradle = app_gradle.read_text(encoding="utf-8")
    gradle = gradle.replace("versionCode = 14", "versionCode = 15", 1)
    gradle = gradle.replace('versionName = "2.0.9"', 'versionName = "2.1.0"', 1)
    debug_signing = """    signingConfigs {
        getByName("debug") {
            storeFile = file(System.getProperty("user.home") + "/.android/debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }

    buildTypes {
        getByName("debug") {
            signingConfig = signingConfigs.getByName("debug")
        }
    }

"""
    if "storeFile = file(System.getProperty(\\"user.home\\") + \\"/.android/debug.keystore\\")" not in gradle:
        anchor = "    defaultConfig {\\n"
        if anchor not in gradle:
            raise SystemExit("Debug signing insertion point missing in app Gradle file")
        gradle = gradle.replace(anchor, debug_signing + anchor, 1)
    app_gradle.write_text(gradle, encoding="utf-8")
    print("CINORA adaptive UI and low-memory catalog protections applied.")
    