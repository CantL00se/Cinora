#!/usr/bin/env python3
"""Expand CINORA catalog pages and make empty tabs useful without fake entries."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
ui = root / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
text = ui.read_text(encoding="utf-8")

old = '''                            Section.FAVORITES -> SavedPage(
                                title = "Избранное",
                                items = state.favorites,
                                emptyText = "Здесь будут фильмы и сериалы, которые вы добавите в избранное.",
                                onOpen = { item -> selectedItem = item; viewModel.loadDetails(item) }
                            )'''
new = '''                            Section.FAVORITES -> SavedPage(
                                title = "Избранное",
                                items = state.favorites,
                                recommendations = (state.trending + state.movies + state.series).distinctBy { it.id }.take(18),
                                emptyText = "Здесь будут фильмы и сериалы, которые вы добавите в избранное.",
                                onOpen = { item -> selectedItem = item; viewModel.loadDetails(item) }
                            )'''
if old not in text:
    raise SystemExit("Favorites page call not found")
text = text.replace(old, new, 1)

old = '''        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(onClick = onPickLocal) { Text("Добавить видеофайл") }
            OutlinedButton(onClick = onAddStream) { Text("Добавить HTTPS-поток") }
        }
        if (state.watchLater.isNotEmpty()) MediaRow("Посмотреть позже", state.watchLater, onOpen)'''
new = '''        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(onClick = onPickLocal) { Text("Добавить видеофайл") }
            OutlinedButton(onClick = onAddStream) { Text("Добавить HTTPS-поток") }
        }
        val recommendations = (state.trending + state.movies + state.series).distinctBy { it.id }.take(18)
        if (recommendations.isNotEmpty()) MediaRow("Рекомендуем добавить", recommendations, onOpen)
        if (state.watchLater.isNotEmpty()) MediaRow("Посмотреть позже", state.watchLater, onOpen)'''
if old not in text:
    raise SystemExit("Library page insertion point not found")
text = text.replace(old, new, 1)

old = '''private fun SavedPage(title: String, items: List<CatalogItem>, emptyText: String, onOpen: (CatalogItem) -> Unit) {
    Column(Modifier.fillMaxSize().padding(horizontal = 36.dp, vertical = 22.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text(title, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        if (items.isEmpty()) Text(emptyText, color = TextMuted)
        else LazyVerticalGrid(
            columns = GridCells.Adaptive(155.dp),
            modifier = Modifier.weight(1f).fillMaxWidth(),
            contentPadding = PaddingValues(bottom = 24.dp),
            horizontalArrangement = Arrangement.spacedBy(15.dp),
            verticalArrangement = Arrangement.spacedBy(15.dp)
        ) { gridItems(items, key = { it.id }) { MediaCard(it, onClick = { onOpen(it) }) } }
    }
}'''
new = '''private fun SavedPage(
    title: String,
    items: List<CatalogItem>,
    recommendations: List<CatalogItem>,
    emptyText: String,
    onOpen: (CatalogItem) -> Unit
) {
    Column(Modifier.fillMaxSize().padding(horizontal = 36.dp, vertical = 22.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text(title, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        if (items.isEmpty()) {
            Text(emptyText, color = TextMuted)
            if (recommendations.isNotEmpty()) MediaRow("Популярное — выберите карточку и добавьте её в избранное", recommendations, onOpen)
        } else {
            LazyVerticalGrid(
                columns = GridCells.Adaptive(155.dp),
                modifier = Modifier.weight(1f).fillMaxWidth(),
                contentPadding = PaddingValues(bottom = 24.dp),
                horizontalArrangement = Arrangement.spacedBy(15.dp),
                verticalArrangement = Arrangement.spacedBy(15.dp)
            ) { gridItems(items, key = { it.id }) { MediaCard(it, onClick = { onOpen(it) }) } }
            if (recommendations.isNotEmpty()) MediaRow("Возможно, вам понравится", recommendations, onOpen)
        }
    }
}'''
if old not in text:
    raise SystemExit("SavedPage function not found")
text = text.replace(old, new, 1)

anchor = '''        if (query.isNotBlank() && peopleMode) {'''
insert = '''        if (query.isBlank()) {
            val suggestions = (state.trending + state.movies + state.series).distinctBy { it.id }.take(18)
            if (suggestions.isNotEmpty()) MediaRow("Популярное сейчас", suggestions, onOpen)
        }
        if (query.isNotBlank() && peopleMode) {'''
if anchor not in text:
    raise SystemExit("Search suggestions insertion point not found")
text = text.replace(anchor, insert, 1)

text = text.replace(
    'Text("Добавьте TMDB Read Access Token в local.properties, чтобы включить каталог.", color = Color(0xFFB8A7FF))',
    'Text("Каталог временно недоступен. Проверьте подключение и попробуйте обновить позже.", color = Color(0xFFB8A7FF))'
)

old = '''        Text(title, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {'''
new = '''        Text(title, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        Text(if (items.isEmpty()) "Загружаем подборку…" else "Найдено карточек: ${items.size} · страница $page из $totalPages", color = TextMuted, fontSize = 12.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {'''
if old not in text:
    raise SystemExit("Catalog header insertion point not found")
text = text.replace(old, new, 1)

ui.write_text(text, encoding="utf-8")
print("Expanded CINORA tabs: favorites, library and search now show real catalog cards; catalog page status improved.")
