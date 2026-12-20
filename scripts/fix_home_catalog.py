#!/usr/bin/env python3
"""Use the legacy, verified home route and fall back to individual catalog calls."""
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
    s = s.replace(marker, marker + '@GET("../catalog/home")\n    suspend fun homeCatalog(): HomeCatalogResponse\n\n', 1)
    s += "\n" + """data class HomeCatalogResponse(
    val trending: TmdbListResponse,
    val movies: TmdbListResponse,
    val series: TmdbListResponse
)
"""
api.write_text(s, encoding="utf-8")

s = repo.read_text(encoding="utf-8")
for coroutine_import in (
    "import kotlinx.coroutines.Dispatchers",
    "import kotlinx.coroutines.async",
    "import kotlinx.coroutines.coroutineScope",
):
    if coroutine_import not in s:
        marker = "import android.content.Context"
        marker_pos = s.find(marker)
        if marker_pos < 0:
            raise SystemExit("AppRepository Context import not found")
        line_end = s.find("\n", marker_pos)
        if line_end < 0:
            raise SystemExit("AppRepository import line is malformed")
        s = s[:line_end + 1] + coroutine_import + "\n" + s[line_end + 1:]
if "suspend fun homeCatalog()" not in s:
    marker = "    suspend fun trending(): List<CatalogItem> {\n"
    method = """    suspend fun homeCatalog(): Triple<List<CatalogItem>, List<CatalogItem>, List<CatalogItem>> {
        try {
            val response = api.homeCatalog()
            val trending = response.trending.results.mapNotNull { dto ->
                val type = dto.mediaType ?: return@mapNotNull null
                if (type != "movie" && type != "tv") return@mapNotNull null
                dto.toCatalogItem(type)
            }
            val movies = response.movies.results.map { it.toCatalogItem("movie") }
            val series = response.series.results.map { it.toCatalogItem("tv") }
            return Triple(trending, movies, series)
        } catch (e: kotlinx.coroutines.CancellationException) {
            throw e
        } catch (homeError: Exception) {
            // The consolidated endpoint is an optimization, not a single point of failure.
            // Fall back to the individual routes already used by the catalog screens.
            val (trendingResult, moviesResult, seriesResult) = coroutineScope {
                suspend fun <T> capture(block: suspend () -> T): Result<T> = try {
                    Result.success(block())
                } catch (e: kotlinx.coroutines.CancellationException) {
                    throw e
                } catch (e: Exception) {
                    Result.failure(e)
                }
                val trendingTask = async(Dispatchers.IO) { capture { trending() } }
                val moviesTask = async(Dispatchers.IO) { capture { popularMovies() } }
                val seriesTask = async(Dispatchers.IO) { capture { popularSeries() } }
                Triple(trendingTask.await(), moviesTask.await(), seriesTask.await())
            }
            val trending = trendingResult.getOrDefault(emptyList())
            val movies = moviesResult.getOrDefault(emptyList())
            val series = seriesResult.getOrDefault(emptyList())
            if (trending.isEmpty() && movies.isEmpty() && series.isEmpty()) {
                throw homeError
            }
            return Triple(trending, movies, series)
        }
    }

"""
    if marker not in s:
        raise SystemExit("AppRepository home insertion point not found")
    s = s.replace(marker, method + marker, 1)
repo.write_text(s, encoding="utf-8")

s = vm.read_text(encoding="utf-8")
start_marker = "    fun refreshHome() {"
end_marker = "    private var activeCategory: String ="
start = s.find(start_marker)
end = s.find(end_marker, start + len(start_marker)) if start >= 0 else -1
if start < 0 or end < 0:
    raise SystemExit("Could not locate complete refreshHome section")

replacement = """    fun refreshHome() {
        homeJob?.cancel()
        homeJob = viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val (trending, movies, series) = repository.homeCatalog()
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
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.update {
                    it.copy(loading = false, error = e.localizedMessage ?: "Не удалось загрузить каталог")
                }
            }
        }
    }

"""
s = s[:start] + replacement + s[end:]
vm.write_text(s, encoding="utf-8")
print("Home catalog uses the verified legacy route and falls back to independent catalog endpoints.")
