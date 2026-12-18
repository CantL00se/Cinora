from pathlib import Path
import sys

root = Path(sys.argv[1]) / "app/src/main/java/ru/lumen/tv"

def edit(rel, transform, label):
    path = root / rel
    source = path.read_text()
    updated = transform(source)
    if updated == source:
        raise SystemExit("No change made for " + label)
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
    if "searchPublicDomain" in source:
        return source
    anchor = '    @GET("search/person")'
    if anchor not in source:
        raise SystemExit("TMDB API insertion anchor missing")
    method = '''    @GET("/api/v1/public-domain/search")
    suspend fun searchPublicDomain(
        @Query("q") query: String
    ): ArchiveSearchResponse

'''
    return source.replace(anchor, method + anchor, 1)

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
    if "suspend fun searchArchiveFilms" in source:
        return source
    anchor = "    suspend fun watchOptions(item: CatalogItem): Pair<String, List<WatchOption>> {"
    if anchor not in source:
        raise SystemExit("Repository insertion anchor missing")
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
    return source.replace(anchor, method + anchor, 1)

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
            "    val archiveError: String? = null,",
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
                    archiveError = null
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
                                Triple("filmfriend", "https://www.filmfriend.de/", "Бесплатно с читательским билетом участвующей библиотеки")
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

edit("data/MediaModels.kt", models, "Archive data models")
edit("data/TmdbApi.kt", api, "Internet Archive API endpoint")
edit("data/AppRepository.kt", repository, "licensed Archive repository")
edit("ui/AppViewModel.kt", viewmodel, "Archive search state")
edit("ui/AppUi.kt", ui, "Archive source chooser and player launch")
