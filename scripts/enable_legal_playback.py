from pathlib import Path
import sys

root = Path(sys.argv[1]) / "app/src/main/java/ru/lumen/tv"

def edit(rel, transform, label):
    path = root / rel
    source = path.read_text()
    updated = transform(source)
    if updated == source:
        print("Already applied " + label)
        return
    path.write_text(updated)
    print("Applied " + label)

def models(source):
    if "data class ArchiveSearchResponse" not in source:
        source += r"""

data class ArchiveSearchResponse(
    val results: List<ArchiveFilm> = emptyList(),
    val source: String? = null,
    val notice: String? = null
)
data class ArchiveFilm(
    val id: String = "",
    val title: String = "",
    val description: String = "",
    val year: String = "",
    @SerializedName("license_url") val licenseUrl: String = "",
    @SerializedName("source_url") val sourceUrl: String = "",
    @SerializedName("direct_url") val directUrl: String = ""
)
"""
    if "fun isAllowedArchiveLicenseUrl" not in source:
        source += r"""

fun isAllowedArchiveLicenseUrl(value: String): Boolean {
    val uri = android.net.Uri.parse(value.trim())
    val path = uri.path.orEmpty().trimEnd('/')
    val allowed = setOf(
        "/publicdomain/mark/1.0", "/publicdomain/zero/1.0",
        "/licenses/by/4.0", "/licenses/by-sa/4.0",
        "/licenses/by/3.0", "/licenses/by-sa/3.0"
    )
    return uri.scheme in setOf("http", "https") &&
        uri.host == "creativecommons.org" && path in allowed
}
"""
    return source

def api(source):
    anchor = '    @GET("search/person")'
    if anchor not in source:
        raise SystemExit("TMDB API insertion anchor missing")
    if "searchPublicDomain" not in source:
        method = '''    @GET("/api/v1/public-domain/search")
    suspend fun searchPublicDomain(
        @Query("q") query: String
    ): ArchiveSearchResponse

'''
        source = source.replace(anchor, method + anchor, 1)
    if "searchCommonsVideos" not in source:
        method = '''    @GET("/api/v1/commons/search")
    suspend fun searchCommonsVideos(
        @Query("q") query: String
    ): ArchiveSearchResponse

'''
        source = source.replace(anchor, method + anchor, 1)
    return source

def repository(source):
    old_country = '''        val country = java.util.Locale.getDefault().country.uppercase().ifBlank { "US" }'''
    if old_country in source:
        source = source.replace(old_country, '''        val country = "DE"''')
    old_region = '''        val region = response.results[country] ?: response.results["US"] ?: return country to emptyList()'''
    if old_region in source:
        source = source.replace(old_region, '''        val region = response.results[country] ?: return country to emptyList()''')
    old_license_check = '''                film.licenseUrl.startsWith("https://creativecommons.org/")'''
    if old_license_check in source:
        source = source.replace(old_license_check, "                isAllowedArchiveLicenseUrl(film.licenseUrl)")
    anchor = "    suspend fun watchOptions(item: CatalogItem): Pair<String, List<WatchOption>> {"
    if anchor not in source:
        raise SystemExit("Repository insertion anchor missing")
    if "suspend fun searchArchiveFilms" not in source:
        method = '''    suspend fun searchArchiveFilms(query: String): List<ArchiveFilm> {
        val normalized = query.trim().take(100)
        if (normalized.isBlank()) return emptyList()
        return api.searchPublicDomain(normalized).results.filter { film ->
            val uri = android.net.Uri.parse(film.directUrl)
            uri.scheme == "https" &&
                uri.host == "archive.org" &&
                uri.path.orEmpty().startsWith("/download/") &&
                isAllowedArchiveLicenseUrl(film.licenseUrl)
        }
    }

'''
        source = source.replace(anchor, method + anchor, 1)
    if "suspend fun searchCommonsVideos" not in source:
        method = '''    suspend fun searchCommonsVideos(query: String): List<ArchiveFilm> {
        val normalized = query.trim().take(100)
        if (normalized.isBlank()) return emptyList()
        return api.searchCommonsVideos(normalized).results.filter { film ->
            val uri = android.net.Uri.parse(film.directUrl)
            uri.scheme == "https" &&
                uri.host == "upload.wikimedia.org" &&
                uri.path.orEmpty().startsWith("/wikipedia/commons/") &&
                isAllowedArchiveLicenseUrl(film.licenseUrl)
        }
    }

'''
        source = source.replace(anchor, method + anchor, 1)
    return source

def viewmodel(source):
    if "archiveFilms: List<ArchiveFilm>" not in source:
        source = source.replace(
            "import ru.lumen.tv.data.WatchOption",
            "import ru.lumen.tv.data.WatchOption\nimport ru.lumen.tv.data.ArchiveFilm",
            1
        )
        source = source.replace(
            "    val watchLoading: Boolean = false,",
            "    val watchLoading: Boolean = false,\n"
            "    val archiveFilms: List<ArchiveFilm> = emptyList(),\n"
            "    val archiveLoading: Boolean = false,\n"
            "    val archiveError: String? = null,\n"
            "    val commonsFilms: List<ArchiveFilm> = emptyList(),\n"
            "    val commonsLoading: Boolean = false,\n"
            "    val commonsError: String? = null,",
            1
        )
    start = source.index("    fun loadWatchOptions(item: CatalogItem) {")
    end = source.index("\n    fun loadSeasons(item: CatalogItem) {", start)
    method = '''    fun loadWatchOptions(item: CatalogItem) {
        viewModelScope.launch {
            _state.update {
                it.copy(
                    watchLoading = true,
                    watchOptions = emptyList(),
                    watchRegion = "",
                    archiveLoading = true,
                    archiveFilms = emptyList(),
                    archiveError = null,
                    commonsLoading = true,
                    commonsFilms = emptyList(),
                    commonsError = null
                )
            }
            try {
                val films = repository.searchArchiveFilms(item.title)
                _state.update { it.copy(archiveFilms = films, archiveLoading = false) }
            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        archiveLoading = false,
                        archiveError = e.localizedMessage ?: "Не удалось выполнить поиск в Internet Archive"
                    )
                }
            }
            try {
                val videos = repository.searchCommonsVideos(item.title)
                _state.update { it.copy(commonsFilms = videos, commonsLoading = false) }
            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        commonsLoading = false,
                        commonsError = e.localizedMessage ?: "Не удалось выполнить поиск Wikimedia Commons"
                    )
                }
            }
            try {
                val (region, options) = repository.watchOptions(item)
                _state.update { it.copy(watchLoading = false, watchRegion = region, watchOptions = options) }
            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        watchLoading = false,
                        watchOptions = emptyList(),
                        error = e.localizedMessage ?: "Не удалось найти площадки просмотра"
                    )
                }
            }
        }
    }
'''
    return source[:start] + method + source[end:]

def ui(source):
    if "state.archiveFilms.forEach" in source:
        return source
    old = '''                            Text("Регион: \${state.watchRegion.ifBlank { java.util.Locale.getDefault().country }}", color = TextMuted)
                            if (state.watchLoading) {
                                CircularProgressIndicator()
                                Text("Ищем доступные площадки…")
                            } else if (state.watchOptions.isEmpty()) {
                                Text("Бесплатные площадки для этого региона не найдены. Попробуйте другой фильм или сериал.")
                            } else {
                                state.watchOptions.forEach { option ->
                                    TextButton(onClick = {
                                        runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(option.url))) }
                                        sourcePickerFor = null
                                    }) {
                                        Column {
                                            Text(option.provider.providerName, fontWeight = FontWeight.SemiBold)
                                            Text(option.access, color = TextMuted, fontSize = 12.sp)
                                        }
                                    }
                                }
                            }'''
    new = '''                            Text("Регион: " + state.watchRegion.ifBlank { java.util.Locale.getDefault().country }, color = TextMuted)
                            Text("Бесплатные фильмы с открытой лицензией", color = Accent, fontWeight = FontWeight.SemiBold)
                            if (state.archiveLoading) {
                                CircularProgressIndicator()
                                Text("Ищем фильмы в Internet Archive…")
                            }
                            state.archiveError?.let { Text(it, color = Color(0xFFFFB4AB), fontSize = 12.sp) }
                            state.archiveFilms.forEach { film ->
                                Column(
                                    Modifier.fillMaxWidth().padding(vertical = 5.dp),
                                    verticalArrangement = Arrangement.spacedBy(3.dp)
                                ) {
                                    Text(film.title, color = TextMain, fontWeight = FontWeight.SemiBold)
                                    Text(
                                        listOf(film.year, "Лицензия Creative Commons / Public Domain")
                                            .filter { it.isNotBlank() }.joinToString(" · "),
                                        color = TextMuted,
                                        fontSize = 11.sp
                                    )
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        Button(onClick = {
                                            playback = PlaybackRequest(
                                                providerItem.copy(title = film.title),
                                                film.directUrl,
                                                0L
                                            )
                                            sourcePickerFor = null
                                        }) { Text("Смотреть") }
                                        TextButton(onClick = {
                                            runCatching {
                                                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(film.sourceUrl)))
                                            }
                                        }) { Text("Страница и права") }
                                    }
                                }
                            }
                            Text("Дополнительные открытые видео — Wikimedia Commons", color = Accent, fontWeight = FontWeight.SemiBold)
                            if (state.commonsLoading) {
                                CircularProgressIndicator()
                                Text("Ищем видео с открытой лицензией…")
                            }
                            state.commonsError?.let { Text(it, color = Color(0xFFFFB4AB), fontSize = 12.sp) }
                            state.commonsFilms.forEach { film ->
                                Column(
                                    Modifier.fillMaxWidth().padding(vertical = 5.dp),
                                    verticalArrangement = Arrangement.spacedBy(3.dp)
                                ) {
                                    Text(film.title, color = TextMain, fontWeight = FontWeight.SemiBold)
                                    Text("Wikimedia Commons · открытая лицензия", color = TextMuted, fontSize = 11.sp)
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        Button(onClick = {
                                            playback = PlaybackRequest(providerItem.copy(title = film.title), film.directUrl, 0L)
                                            sourcePickerFor = null
                                        }) { Text("Смотреть") }
                                        TextButton(onClick = {
                                            runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(film.sourceUrl))) }
                                        }) { Text("Лицензия и источник") }
                                    }
                                }
                            }
                            if (state.watchLoading) {
                                CircularProgressIndicator()
                                Text("Проверяем бесплатные площадки по региону…")
                            }
                            if (state.watchOptions.isNotEmpty()) {
                                Text("Другие бесплатные сервисы", color = Accent, fontWeight = FontWeight.SemiBold)
                                state.watchOptions.forEach { option ->
                                    TextButton(onClick = {
                                        runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(option.url))) }
                                        sourcePickerFor = null
                                    }) {
                                        Column {
                                            Text(option.provider.providerName, fontWeight = FontWeight.SemiBold)
                                            Text(option.access, color = TextMuted, fontSize = 12.sp)
                                        }
                                    }
                                }
                            }
                            Text("Бесплатные официальные каталоги", color = Accent, fontWeight = FontWeight.SemiBold)
                            listOf(
                                Triple("AKIBA ANIME", "https://akiba-anime.de/empfang/", "Бесплатный аниме-канал 24/7 с рекламой"),
                                Triple("Pluto TV", "https://pluto.tv/de", "Фильмы, сериалы и каналы бесплатно с рекламой"),
                                Triple("Rakuten TV Free", "https://www.rakuten.tv/de", "Бесплатный раздел; часть каталога платная"),
                                Triple("Plex", "https://watch.plex.tv/", "Бесплатные фильмы и сериалы с рекламой"),
                                Triple("Netzkino", "https://www.netzkino.de/", "Бесплатные фильмы с рекламой"),
                                Triple("ARD Mediathek", "https://www.ardmediathek.de/", "Бесплатные фильмы и сериалы"),
                                Triple("ZDF", "https://www.zdf.de/", "Бесплатные фильмы и сериалы"),
                                Triple("ARTE", "https://www.arte.tv/de/", "Бесплатные фильмы и сериалы"),
                                Triple("Joyn", "https://www.joyn.de/", "Есть бесплатный раздел; часть каталога платная"),
                                Triple("filmfriend", "https://www.filmfriend.de/", "Бесплатно с читательским билетом участвующей библиотеки"),
                                Triple("WikiFlix", "https://www.wikiflix.org/", "Классические фильмы общественного достояния"),
                                Triple("Popcorntimes", "https://www.popcorntimes.tv/", "Бесплатные лицензированные фильмы с рекламой"),
                                Triple("dailyme TV", "https://www.dailyme.de/", "Бесплатные фильмы, сериалы и телеканалы"),
                                Triple("Zattoo — AKIBA ANIME", "https://zattoo.com/", "Бесплатный линейный аниме-канал; доступность зависит от тарифа"),
                                Triple("Crunchyroll Deutschland — YouTube", "https://www.youtube.com/@crunchyrolldeutschland", "Официальные бесплатные эпизоды и клипы; не весь каталог")
                            ).forEach { source ->
                                TextButton(onClick = {
                                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(source.second))) }
                                }) {
                                    Column {
                                        Text(source.first, fontWeight = FontWeight.SemiBold)
                                        Text(source.third, color = TextMuted, fontSize = 12.sp)
                                    }
                                }
                            }
                            if (!state.archiveLoading && state.archiveFilms.isEmpty() &&
                                !state.watchLoading && state.watchOptions.isEmpty()
                            ) {
                                Text("Для этого названия бесплатный источник не найден. Каталог TMDB не содержит видеопотоков.")
                            }'''
    if old not in source:
        raise SystemExit("Source chooser UI anchor missing")
    return source.replace(old, new, 1)

# Archive search is optional for source archives whose repository API has a
# different shape. Avoid partially patching models/API when the repository
# insertion point is absent.
repository_path = root / "data/AppRepository.kt"
repository_source = repository_path.read_text() if repository_path.exists() else ""
archive_anchor = "    suspend fun watchOptions(item: CatalogItem): Pair<String, List<WatchOption>> {"
if archive_anchor in repository_source:
    edit("data/MediaModels.kt", models, "Archive data models")
    edit("data/TmdbApi.kt", api, "Internet Archive API endpoint")
    edit("data/AppRepository.kt", repository, "licensed Archive repository")
    edit("ui/AppViewModel.kt", viewmodel, "Archive search state")
    edit("ui/AppUi.kt", ui, "Archive source chooser and player launch")
else:
    print("Archive integration skipped: repository API anchor is not present in this source archive")


def platform_ui(source):
    original_source = source
    if "var platformSearch by remember" in source:
        return source
    source = source.replace(
        "    var addStreamDialog by remember { mutableStateOf(false) }",
        "    var addStreamDialog by remember { mutableStateOf(false) }\n" +
        "    var platformSearch by remember { mutableStateOf<Pair<String, String>?>(null) }",
        1
    )
    source = source.replace(
        "enabled = playback != null || resumePrompt != null || sourcePickerFor != null ||",
        "enabled = platformSearch != null || playback != null || resumePrompt != null || sourcePickerFor != null ||",
        1
    )
    source = source.replace(
        "        when {\n            playback != null -> playback = null",
        "        when {\n            platformSearch != null -> platformSearch = null\n            playback != null -> playback = null",
        1
    )
    marker = "            val providerItem = sourcePickerFor"
    insert = """            val activePlatformSearch = platformSearch
            if (activePlatformSearch != null) {
                PlatformVideoDialog(
                    provider = activePlatformSearch.first,
                    query = activePlatformSearch.second,
                    onDismiss = { platformSearch = null }
                )
            }

"""
    if marker not in source:
        print("VK Video/RUTUBE in-app dialog skipped: source archive uses a different UI layout")
        return original_source
    source = source.replace(marker, insert + marker, 1)
    marker = '                            Text("Регион: " + state.watchRegion.ifBlank { java.util.Locale.getDefault().country }, color = TextMuted)'
    buttons = """                            Text("Поиск видео по названию", color = Accent, fontWeight = FontWeight.SemiBold)
                            Text("Выбери платформу — поиск откроется прямо в CINORA.", color = TextMuted, fontSize = 12.sp)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(onClick = {
                                    platformSearch = "VK Видео" to providerItem.title
                                    sourcePickerFor = null
                                }) { Text("VK Видео") }
                                Button(onClick = {
                                    platformSearch = "RUTUBE" to providerItem.title
                                    sourcePickerFor = null
                                }) { Text("RUTUBE") }
                            }
"""
    if marker not in source:
        raise SystemExit("Platform search buttons insertion anchor missing")
    return source.replace(marker, buttons + marker, 1)


def create_platform_dialog():
    path = root / "ui/PlatformVideoDialog.kt"
    if path.exists():
        return
    path.write_text(r'''package ru.lumen.tv.ui

import android.net.Uri
import android.webkit.CookieManager
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

@Composable
fun PlatformVideoDialog(
    provider: String,
    query: String,
    onDismiss: () -> Unit
) {
    val searchUrl = when (provider) {
        "VK Видео" -> "https://vk.com/video?q=" + Uri.encode(query)
        else -> "https://rutube.ru/search/?query=" + Uri.encode(query)
    }
    var webView by remember { mutableStateOf<WebView?>(null) }
    var pageProgress by remember { mutableIntStateOf(0) }

    BackHandler(enabled = true) {
        val current = webView
        if (current != null && current.canGoBack()) current.goBack() else onDismiss()
    }

    DisposableEffect(Unit) {
        onDispose {
            webView?.let {
                it.stopLoading()
                it.loadUrl("about:blank")
                it.clearHistory()
                it.removeAllViews()
                it.destroy()
            }
            webView = null
        }
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier.fillMaxSize(0.98f),
            shape = RoundedCornerShape(16.dp),
            color = Color(0xFF10121A)
        ) {
            Column(Modifier.fillMaxSize().padding(10.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Column(Modifier) {
                        Text(provider, color = Color.White, fontSize = 18.sp)
                        Text("Поиск: $query", color = Color(0xFFB7B8C6), fontSize = 12.sp)
                    }
                    TextButton(onClick = onDismiss) { Text("Закрыть") }
                }
                if (pageProgress in 1..99) {
                    LinearProgressIndicator(
                        progress = { pageProgress / 100f },
                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                        color = Color(0xFF9A7BFF),
                        trackColor = Color(0xFF292B39)
                    )
                }
                AndroidView(
                    modifier = Modifier.fillMaxWidth().weight(1f),
                    factory = { context ->
                        WebView(context).apply {
                            webView = this
                            settings.javaScriptEnabled = true
                            settings.domStorageEnabled = true
                            settings.mediaPlaybackRequiresUserGesture = true
                            settings.cacheMode = android.webkit.WebSettings.LOAD_DEFAULT
                            settings.databaseEnabled = true
                            settings.setSupportMultipleWindows(false)
                            settings.loadsImagesAutomatically = true
                            settings.javaScriptCanOpenWindowsAutomatically = false
                            settings.allowFileAccess = false
                            settings.allowContentAccess = false
                            CookieManager.getInstance().setAcceptCookie(true)
                            CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)
                            webViewClient = object : WebViewClient() {
                                override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                                    pageProgress = 1
                                }
                                override fun onPageFinished(view: WebView?, url: String?) {
                                    pageProgress = 100
                                }
                            }
                            webChromeClient = object : WebChromeClient() {
                                override fun onProgressChanged(view: WebView?, newProgress: Int) {
                                    pageProgress = newProgress
                                }
                            }
                            loadUrl(searchUrl)
                        }
                    },
                    update = { /* Keep the user's navigation and playback page intact. */ }
                )
            }
        }
    }
}
''', encoding="utf-8")


create_platform_dialog()
edit("ui/AppUi.kt", platform_ui, "VK Video and RUTUBE in-app search")
