from pathlib import Path
import sys
p = Path(sys.argv[1])
ui_path = p / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
vm_path = p / "app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"
player_path = p / "app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"
dialog_path = p / "app/src/main/java/ru/lumen/tv/ui/PlatformVideoDialog.kt"
ui = ui_path.read_text(encoding="utf-8")

old = '''                    onVideoSelected = { videoUrl ->
                        platformSearchFor?.let { playback = PlaybackRequest(it, videoUrl, 0L) }
                        platformSearch = null
                        platformSearchFor = null
                    }'''
new = '''                    onVideoSelected = { videoUrl ->
                        platformSearchFor?.let { selectedMedia ->
                            val saved = state.progress.firstOrNull { it.id == selectedMedia.id }
                            val request = PlaybackRequest(selectedMedia, videoUrl, saved?.positionMs ?: 0L)
                            if (request.startPositionMs > 0L) resumePrompt = request else playback = request
                        }
                        platformSearch = null
                        platformSearchFor = null
                    }'''
if old in ui: ui = ui.replace(old, new, 1)
elif "selectedMedia.id" not in ui: raise SystemExit("Video selection progress anchor missing")

old = '''                            onSearchEpisode = { provider, query ->
                                platformSearchFor = details
                                platformSearch = provider to query
                            },'''
new = '''                            onSearchEpisode = { provider, query ->
                                val seasonNumber = Regex("""сезон\s+(\d+)""", RegexOption.IGNORE_CASE).find(query)?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 0
                                val episodeNumber = Regex("""серия\s+(\d+)""", RegexOption.IGNORE_CASE).find(query)?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 0
                                platformSearchFor = details.copy(
                                    id = details.id + ":s" + seasonNumber + ":e" + episodeNumber,
                                    title = details.title + " — S" + seasonNumber + "E" + episodeNumber
                                )
                                platformSearch = provider to query
                            },'''
if old in ui: ui = ui.replace(old, new, 1)
elif '":s" + seasonNumber' not in ui: raise SystemExit("Episode-specific progress key anchor missing")

old = '''                                    TextButton(onClick = { onSearchEpisode("VK Видео", episodeQuery) }) { Text("VK Видео") }
                                    TextButton(onClick = { onSearchEpisode("RUTUBE", episodeQuery) }) { Text("RUTUBE") }'''
new = '''                                    Button(
                                        onClick = { onSearchEpisode("VK Видео", episodeQuery) },
                                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2878D0), contentColor = Color.White),
                                        shape = RoundedCornerShape(10.dp)
                                    ) { Text("VK Видео", fontWeight = FontWeight.SemiBold) }
                                    Button(
                                        onClick = { onSearchEpisode("RUTUBE", episodeQuery) },
                                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFE34B55), contentColor = Color.White),
                                        shape = RoundedCornerShape(10.dp)
                                    ) { Text("RUTUBE", fontWeight = FontWeight.SemiBold) }'''
if old in ui: ui = ui.replace(old, new, 1)
ui = ui.replace("episodes.forEach { episode ->", "episodes.take(60).forEach { episode ->", 1)
ui = ui.replace('''TextButton(onClick = { onRememberSearch(query); onSearch(query) }) { Text("Искать") }''',
                '''Button(onClick = { onRememberSearch(query); onSearch(query) }, shape = RoundedCornerShape(10.dp)) { Text("Искать", fontWeight = FontWeight.SemiBold) }''', 1)
ui = ui.replace('''TextButton(onClick = onClearHistory) { Text("Очистить") }''',
                '''OutlinedButton(onClick = onClearHistory, shape = RoundedCornerShape(10.dp)) { Text("Очистить") }''', 1)

# Short native splash: no MP4 decode, network, or external runtime dependency at startup.
for line, anchor in (
    ("import androidx.compose.animation.core.Animatable\n", "import androidx.compose.animation.core.animateFloatAsState\n"),
    ("import androidx.compose.animation.core.tween\n", "import androidx.compose.animation.core.animateFloatAsState\n"),
    ("import androidx.compose.ui.graphics.graphicsLayer\n", "import androidx.compose.ui.graphics.Color\n"),
):
    if line.strip() not in ui:
        if anchor not in ui: raise SystemExit("Splash import anchor missing")
        ui = ui.replace(anchor, anchor + line, 1)
state_anchor = '''    val state by viewModel.state.collectAsStateWithLifecycle()
    var section by remember { mutableStateOf(Section.HOME) }'''
state_new = '''    val state by viewModel.state.collectAsStateWithLifecycle()
    val splashProgress = remember { Animatable(0f) }
    var splashVisible by remember { mutableStateOf(true) }
    LaunchedEffect(Unit) {
        splashProgress.animateTo(1f, animationSpec = tween(320))
        delay(360)
        splashProgress.animateTo(0f, animationSpec = tween(220))
        splashVisible = false
    }
    var section by remember { mutableStateOf(Section.HOME) }'''
if state_anchor in ui: ui = ui.replace(state_anchor, state_new, 1)
elif "val splashProgress = remember { Animatable(0f) }" not in ui: raise SystemExit("Splash state anchor missing")

anchor = '''            if (addStreamDialog) {
                AddStreamDialog(
                    onDismiss = { addStreamDialog = false },
                    onSave = { title, url, done ->
                        viewModel.addNetworkStream(title, url) { error ->
                            done(error)
                            if (error == null) addStreamDialog = false
                        }
                    }
                )
            }
        }
    }
}'''
overlay = '''            if (addStreamDialog) {
                AddStreamDialog(
                    onDismiss = { addStreamDialog = false },
                    onSave = { title, url, done ->
                        viewModel.addNetworkStream(title, url) { error ->
                            done(error)
                            if (error == null) addStreamDialog = false
                        }
                    }
                )
            }
            if (splashVisible) {
                Box(
                    Modifier.fillMaxSize().graphicsLayer { alpha = splashProgress.value }
                        .background(Brush.radialGradient(listOf(Color(0xFF34245F), Color(0xFF121321), Color(0xFF080910)))),
                    contentAlignment = Alignment.Center
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(13.dp)) {
                        Box(Modifier.size(82.dp)
                            .background(Brush.linearGradient(listOf(Color(0xFFB79AFF), Color(0xFF7044D8), Color(0xFF3B8BEA))), CircleShape)
                            .border(1.dp, Color(0x99E6DCFF), CircleShape), contentAlignment = Alignment.Center) {
                            Text("C", color = Color.White, fontSize = 48.sp, fontWeight = FontWeight.Black)
                        }
                        Text("CINORA", color = Color.White, fontSize = 29.sp, fontWeight = FontWeight.Black, letterSpacing = 6.sp)
                        Text("КИНО НАЧИНАЕТСЯ ЗДЕСЬ", color = Color(0xFFC9B9F5), fontSize = 10.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 2.sp)
                        androidx.compose.material3.LinearProgressIndicator(
                            progress = { splashProgress.value }, modifier = Modifier.width(116.dp).height(3.dp),
                            color = Color(0xFF9B79FF), trackColor = Color(0x443B3A50)
                        )
                    }
                }
            }
        }
    }
}'''
if anchor in ui: ui = ui.replace(anchor, overlay, 1)
elif 'Text("КИНО НАЧИНАЕТСЯ ЗДЕСЬ"' not in ui: raise SystemExit("Splash overlay anchor missing")
ui_path.write_text(ui, encoding="utf-8")

vm = vm_path.read_text(encoding="utf-8")
if "private val seasonsCache" not in vm:
    anchor = "    private var catalogPageJob: Job? = null\n"
    if anchor not in vm: raise SystemExit("ViewModel job anchor missing")
    vm = vm.replace(anchor, anchor + '''    private var seasonsJob: Job? = null
    private var episodesJob: Job? = null
    private var progressSaveJob: Job? = null
    private val seasonsCache = mutableMapOf<String, List<SeasonInfo>>()
    private val episodesCache = mutableMapOf<String, List<EpisodeInfo>>()
''', 1)
old = '''    fun loadSeasons(item: CatalogItem) {
        if (item.mediaType != "tv") return
        viewModelScope.launch {
            try { _state.update { it.copy(seasons = repository.seasons(item), episodes = emptyList()) } }
            catch (e: Exception) { _state.update { it.copy(error = e.localizedMessage ?: "Не удалось загрузить сезоны") } }
        }
    }

    fun loadEpisodes(item: CatalogItem, seasonNumber: Int) {
        viewModelScope.launch {
            try { _state.update { it.copy(episodes = repository.episodes(item, seasonNumber)) } }
            catch (e: Exception) { _state.update { it.copy(error = e.localizedMessage ?: "Не удалось загрузить серии") } }
        }
    }'''
new = '''    fun loadSeasons(item: CatalogItem) {
        if (item.mediaType != "tv") return
        seasonsJob?.cancel()
        episodesJob?.cancel()
        val cached = seasonsCache[item.id]
        _state.update { it.copy(seasons = cached.orEmpty(), episodes = emptyList(), error = null) }
        if (cached != null) return
        seasonsJob = viewModelScope.launch {
            try {
                val result = repository.seasons(item)
                seasonsCache[item.id] = result
                if (_state.value.details?.id == item.id || _state.value.seasons.isEmpty()) _state.update { it.copy(seasons = result) }
            } catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (e: Exception) { _state.update { it.copy(error = e.localizedMessage ?: "Не удалось загрузить сезоны") } }
        }
    }

    fun loadEpisodes(item: CatalogItem, seasonNumber: Int) {
        val key = item.id + ":" + seasonNumber
        episodesJob?.cancel()
        val cached = episodesCache[key]
        _state.update { it.copy(episodes = cached.orEmpty(), error = null) }
        if (cached != null) return
        episodesJob = viewModelScope.launch {
            try {
                val result = repository.episodes(item, seasonNumber)
                episodesCache[key] = result
                while (episodesCache.size > 24) episodesCache.remove(episodesCache.keys.first())
                _state.update { it.copy(episodes = result) }
            } catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (e: Exception) { _state.update { it.copy(error = e.localizedMessage ?: "Не удалось загрузить серии") } }
        }
    }'''
if old in vm: vm = vm.replace(old, new, 1)
elif "episodesCache[key]" not in vm: raise SystemExit("Season/episode loader anchor missing")
old = '''    fun saveProgress(item: CatalogItem, sourceUri: String, positionMs: Long, durationMs: Long) {
        viewModelScope.launch { repository.saveProgress(item, sourceUri, positionMs, durationMs) }
    }'''
new = '''    fun saveProgress(item: CatalogItem, sourceUri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        progressSaveJob?.cancel()
        progressSaveJob = viewModelScope.launch(Dispatchers.IO) {
            repository.saveProgress(item, sourceUri, positionMs, durationMs)
        }
    }'''
if old in vm: vm = vm.replace(old, new, 1)
elif "progressSaveJob = viewModelScope.launch(Dispatchers.IO)" not in vm: raise SystemExit("Progress save anchor missing")
vm_path.write_text(vm, encoding="utf-8")

player = player_path.read_text(encoding="utf-8")
exit_anchor = '''    BackHandler {
        if (fullScreenChromeClient?.isFullscreen == true) fullScreenChromeClient?.hideFullscreen()
        else confirmExit = true
    }
'''
helper = '''    fun exitWithProgressCheckpoint() {
        val active = webView
        if (active == null) { onExit(); return }
        active.evaluateJavascript("""(function(){
            try {
                var v = Array.prototype.slice.call(document.querySelectorAll('video')).find(function(x) { return isFinite(x.duration) && x.duration > 0; });
                return v ? Math.floor(v.currentTime * 1000) + '|' + Math.floor(v.duration * 1000) : '';
            } catch (e) { return ''; }
        })()""") { result ->
            val values = result?.trim()?.trim('"')?.split('|')
            val position = values?.getOrNull(0)?.toLongOrNull()
            val duration = values?.getOrNull(1)?.toLongOrNull()
            if (position != null && duration != null && duration > 0L && position >= 0L) onProgress(position, duration)
            onExit()
        }
    }

'''
if "fun exitWithProgressCheckpoint()" not in player:
    if exit_anchor not in player: raise SystemExit("Embed player exit anchor missing")
    player = player.replace(exit_anchor, helper + exit_anchor, 1)
    player = player.replace(
        'TextButton(onClick = { confirmExit = false; onExit() }) { Text("Закрыть плеер") }',
        'TextButton(onClick = { confirmExit = false; exitWithProgressCheckpoint() }) { Text("Закрыть плеер") }', 1)
player_path.write_text(player, encoding="utf-8")

dialog = dialog_path.read_text(encoding="utf-8")
dialog = dialog.replace(
    '''                        settings.loadsImagesAutomatically = true
                        settings.allowFileAccess = false''',
    '''                        settings.loadsImagesAutomatically = true
                        settings.cacheMode = android.webkit.WebSettings.LOAD_DEFAULT
                        settings.allowFileAccess = false''', 1)
old_js = '''                                    function normalizeLinks(root) {
                                        (root || document).querySelectorAll('a[target="_blank"], a[target="_new"]').forEach(function(a) {
                                            a.setAttribute('target', '_self');
                                        });
                                    }
                                    normalizeLinks(document);
                                    new MutationObserver(function() { normalizeLinks(document); })
                                        .observe(document.documentElement, { childList: true, subtree: true });
                                    window.open = function(url) {
                                        if (url) window.location.href = String(url);
                                        return window;
                                    };
                                    document.addEventListener('click', function(event) {
                                        var link = event.target && event.target.closest ? event.target.closest('a') : null;
                                        if (link && link.href) link.target = '_self';
                                    }, true);'''
new_js = '''                                    if (window.__cinoraNavigationHook) return;
                                    window.__cinoraNavigationHook = true;
                                    window.open = function(url) {
                                        if (url) window.location.href = String(url);
                                        return window;
                                    };
                                    document.addEventListener('click', function(event) {
                                        var link = event.target && event.target.closest ? event.target.closest('a') : null;
                                        if (link && link.href && link.target && link.target !== '_self') link.target = '_self';
                                    }, true);'''
if old_js in dialog: dialog = dialog.replace(old_js, new_js, 1)
elif "window.__cinoraNavigationHook" not in dialog: raise SystemExit("Platform search DOM hook missing")
dialog_path.write_text(dialog, encoding="utf-8")

# Make remaining secondary actions visibly button-like. Keep the top navigation tabs,
# whose capsule backgrounds and focus borders are already custom-designed.
ui = ui_path.read_text(encoding="utf-8")
nav_start = ui.find("@Composable\nprivate fun TopBar(")
nav_end = ui.find("\n@Composable\nprivate fun HomePage", nav_start)
if nav_start >= 0 and nav_end > nav_start:
    nav = ui[nav_start:nav_end]
    before = ui[:nav_start].replace("TextButton(", "OutlinedButton(")
    after = ui[nav_end:].replace("TextButton(", "OutlinedButton(")
    ui = before + nav + after
ui_path.write_text(ui, encoding="utf-8")

player = player_path.read_text(encoding="utf-8")
player = player.replace("TextButton(", "OutlinedButton(")
player = player.replace("confirmButton = { OutlinedButton(", "confirmButton = { Button(")
player_path.write_text(player, encoding="utf-8")

dialog = dialog_path.read_text(encoding="utf-8")
dialog = dialog.replace("TextButton(", "OutlinedButton(")
dialog_path.write_text(dialog, encoding="utf-8")

print("CINORA search, seasons, progress resume, visual controls and native splash upgraded.")
