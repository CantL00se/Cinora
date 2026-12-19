#!/usr/bin/env python3
"""Keep home catalog sections independent and preserve coroutine cancellation."""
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
                    val requestScope = this
                    fun <T> independentRequest(block: suspend () -> T) = requestScope.async(Dispatchers.IO) {
                        try {
                            Result.success(block())
                        } catch (e: kotlinx.coroutines.CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            Result.failure<T>(e)
                        }
                    }
                    val trendingTask = independentRequest { repository.trending() }
                    val moviesTask = independentRequest { repository.popularMovies() }
                    val seriesTask = independentRequest { repository.popularSeries() }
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
if old in text:
    text = text.replace(old, new, 1)
elif "independentRequest" not in text:
    raise SystemExit("Could not locate home refresh block for cancellation-safe patch")

outer_old = '''            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.localizedMessage ?: "Не удалось загрузить каталог") }
            }'''
outer_new = '''            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.localizedMessage ?: "Не удалось загрузить каталог") }
            }'''
if outer_old in text:
    text = text.replace(outer_old, outer_new, 1)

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
if old in text:
    text = text.replace(old, new, 1)
elif "state.trending.isEmpty() && state.movies.isEmpty() && state.series.isEmpty()" not in text:
    raise SystemExit("Could not locate home catalog unavailable message")
ui.write_text(text, encoding="utf-8")
print("Home catalog requests are isolated; cancellation propagates; partial catalog results remain visible.")
