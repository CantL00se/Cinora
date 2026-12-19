#!/usr/bin/env python3
"""Keep the home catalog usable when one upstream TMDB section fails."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
view_model = root / "app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"
ui = root / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"

text = view_model.read_text(encoding="utf-8")
old = '''                val (trending, movies, series) = coroutineScope {
                    val trendingTask = async(Dispatchers.IO) { repository.trending() }
                    val moviesTask = async(Dispatchers.IO) { repository.popularMovies() }
                    val seriesTask = async(Dispatchers.IO) { repository.popularSeries() }
                    Triple(trendingTask.await(), moviesTask.await(), seriesTask.await())
                }
                _state.update {
                    it.copy(loading = false, trending = trending, movies = movies, series = series, error = null)
                }'''
new = '''                val (trendingResult, moviesResult, seriesResult) = coroutineScope {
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
                }'''
if "repository.homeCatalog()" not in text:
    if old not in text:
        raise SystemExit("Could not locate refreshHome request block")
    text = text.replace(old, new, 1)
view_model.write_text(text, encoding="utf-8")

text = ui.read_text(encoding="utf-8")
old = '''                        if (state.error?.contains("TMDB_ACCESS_TOKEN") == true || state.trending.isEmpty()) {
                            Text("Каталог временно недоступен. Проверьте подключение и попробуйте обновить позже.", color = Color(0xFFB8A7FF))
                        }'''
new = '''                        if (state.trending.isEmpty() && state.movies.isEmpty() && state.series.isEmpty()) {
                            Text(
                                state.error?.let { "Каталог не загрузился: $it" }
                                    ?: "Каталог временно недоступен. Проверьте подключение и попробуйте обновить позже.",
                                color = Color(0xFFB8A7FF)
                            )
                        }'''
if old not in text:
    raise SystemExit("Could not locate home catalog unavailable message")
text = text.replace(old, new, 1)
ui.write_text(text, encoding="utf-8")
print("Home catalog now keeps successful sections and displays the actual error only when all sections fail.")
