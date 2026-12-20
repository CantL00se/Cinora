#!/usr/bin/env python3
"""Use stable popular endpoints for unfiltered movie and series pages."""
from pathlib import Path
import sys

project = Path(sys.argv[1])
repo = project / "app/src/main/java/ru/lumen/tv/data/AppRepository.kt"
text = repo.read_text(encoding="utf-8")

start = text.find("    suspend fun filteredCatalog(")
end = text.find("    suspend fun addLocalMedia(", start)
if start < 0 or end < 0:
    raise SystemExit("Could not locate filteredCatalog() block")

replacement = """    suspend fun filteredCatalog(category: String, page: Int, genreId: String?, year: Int?, minRating: Double?): Pair<List<CatalogItem>, Int> {
        val noFilters = genreId == null && year == null && minRating == null
        val response = when (category) {
            "tv" -> if (noFilters) {
                api.popularSeries(page = page)
            } else {
                api.discoverSeries(page = page, genre = genreId, year = year, minRating = minRating)
            }
            "anime" -> api.anime(page = page, genres = genreId?.let { "16,$it" } ?: "16", year = year, minRating = minRating)
            "cartoon" -> api.cartoons(page = page, genres = genreId?.let { "16,$it" } ?: "16", year = year, minRating = minRating)
            else -> if (noFilters) {
                api.popularMovies(page = page)
            } else {
                api.discoverMovies(page = page, genre = genreId, year = year, minRating = minRating)
            }
        }
        val type = if (category == "tv" || category == "anime") "tv" else "movie"
        return response.results.map { it.toCatalogItem(type) } to response.totalPages
    }

"""
text = text[:start] + replacement + text[end:]
repo.write_text(text, encoding="utf-8")
print("Unfiltered Movies/Series pages now use the separately smoke-tested popular endpoints; filters retain discover endpoints.")
