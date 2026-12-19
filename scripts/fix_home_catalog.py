#!/usr/bin/env python3
"""Route the Android home screen through one stable Worker endpoint."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
api = root / "app/src/main/java/ru/lumen/tv/data/TmdbApi.kt"
repo = root / "app/src/main/java/ru/lumen/tv/data/AppRepository.kt"
vm = root / "app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"

s = api.read_text(encoding="utf-8")
if "suspend fun homeCatalog()" not in s:
    marker = "interface TmdbApi {\n"
    if marker not in s:
        raise SystemExit("TmdbApi interface marker not found")
    s = s.replace(marker, marker + '    @GET("../catalog/home")\n    suspend fun homeCatalog(): HomeCatalogResponse\n\n', 1)
    s += "\n" + "data class HomeCatalogResponse(\n    val trending: TmdbListResponse,\n    val movies: TmdbListResponse,\n    val series: TmdbListResponse\n)\n"
api.write_text(s, encoding="utf-8")

s = repo.read_text(encoding="utf-8")
if "suspend fun homeCatalog()" not in s:
    marker = "    suspend fun trending(): List<CatalogItem> {\n"
    method = '''    suspend fun homeCatalog(): Triple<List<CatalogItem>, List<CatalogItem>, List<CatalogItem>> {
        val response = api.homeCatalog()
        val trending = response.trending.results.mapNotNull { dto ->
            val type = dto.mediaType ?: return@mapNotNull null
            if (type != "movie" && type != "tv") return@mapNotNull null
            dto.toCatalogItem(type)
        }
        val movies = response.movies.results.map { it.toCatalogItem("movie") }
        val series = response.series.results.map { it.toCatalogItem("tv") }
        return Triple(trending, movies, series)
    }

'''
    if marker not in s:
        raise SystemExit("AppRepository home insertion point not found")
    s = s.replace(marker, method + marker, 1)
repo.write_text(s, encoding="utf-8")

s = vm.read_text(encoding="utf-8")
s = s.replace("import kotlinx.coroutines.coroutineScope\n", "")
s = s.replace("import kotlinx.coroutines.async\n", "")
old = '''                val (trendingResult, moviesResult, seriesResult) = coroutineScope {
                    val trendingTask = async(Dispatchers.IO) { runCatching { repository.trending() } }
                    val moviesTask = async(Dispatchers.IO) { runCatching { repository.popularMovies() } }
                    val seriesTask = async(Dispatchers.IO) { runCatching { repository.popularSeries() } }
                    Triple(trendingTask.await(), moviesTask.await(), seriesTask.await())
                }
                val trending = trendingResult.getOrDefault(emptyList())
                val movies = moviesResult.getOrDefault(emptyList())
                val series = seriesResult.getOrDefault(emptyList())
                val errors = listOf(trendingResult, moviesResult, seriesResult)
                    .mapNotNull { it.exceptionOrNull()?.localizedMessage }
                val allSectionsFailed = trending.isEmpty() && movies.isEmpty() && series.isEmpty()
                _state.update {
                    it.copy(
                        loading = false,
                        trending = trending,
                        movies = movies,
                        series = series,
                        error = if (allSectionsFailed) errors.firstOrNull() ?: "Не удалось загрузить каталог" else null
                    )
                }
'''
new = '''                val (trending, movies, series) = withContext(Dispatchers.IO) {
                    repository.homeCatalog()
                }
                _state.update {
                    it.copy(
                        loading = false,
                        trending = trending,
                        movies = movies,
                        series = series,
                        error = if (trending.isEmpty() && movies.isEmpty() && series.isEmpty())
                            "Сервер не вернул данные каталога" else null
                    )
                }
'''
if old in s:
    s = s.replace(old, new, 1)
elif "repository.homeCatalog()" not in s:
    raise SystemExit("AppViewModel home refresh block did not match; no partial rewrite allowed")
if "import kotlinx.coroutines.withContext\n" not in s:
    s = s.replace("import kotlinx.coroutines.launch\n", "import kotlinx.coroutines.launch\nimport kotlinx.coroutines.withContext\n", 1)
vm.write_text(s, encoding="utf-8")
print("Home catalog now uses one /api/v1/catalog/home request.")
