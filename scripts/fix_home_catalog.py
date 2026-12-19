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
s = s.replace("import kotlinx.coroutines.coroutineScope\\n", "")
s = s.replace("import kotlinx.coroutines.async\\n", "")
if "import kotlinx.coroutines.Dispatchers\\n" not in s:
    s = s.replace("import kotlinx.coroutines.Job\\n", "import kotlinx.coroutines.Job\\nimport kotlinx.coroutines.Dispatchers\\n", 1)
if "import kotlinx.coroutines.withContext" not in s:
    first_import = s.find("\\nimport ")
    if first_import < 0:
        raise SystemExit("No import section found in AppViewModel")
    insert_at = first_import + 1
    s = s[:insert_at] + "import kotlinx.coroutines.withContext\\n" + s[insert_at:]
if "import kotlinx.coroutines.Dispatchers" not in s:
    first_import = s.find("\\nimport ")
    if first_import < 0:
        raise SystemExit("No import section found in AppViewModel")
    insert_at = first_import + 1
    s = s[:insert_at] + "import kotlinx.coroutines.Dispatchers\\n" + s[insert_at:]


function_start = s.find("    fun refreshHome() {")
if function_start < 0:
    raise SystemExit("refreshHome function not found")
try_start = s.find("            try {", function_start)
catch_start = s.find("            } catch (e: kotlinx.coroutines.CancellationException)", try_start)
if try_start < 0 or catch_start < 0:
    if "repository.homeCatalog()" not in s:
        raise SystemExit("Could not locate refreshHome try/catch block")
else:
    replacement = """            try {
                val (trending, movies, series) = withContext(Dispatchers.IO) {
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
"""
    s = s[:try_start] + replacement + s[catch_start:]
vm.write_text(s, encoding="utf-8")
print("Home catalog now uses one /api/v1/catalog/home request.")
