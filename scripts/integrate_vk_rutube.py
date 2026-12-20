from pathlib import Path
import re
import shutil
import sys

project = Path(sys.argv[1])
ui_path = project / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
ui = ui_path.read_text(encoding="utf-8")

if "var platformSearch by remember" not in ui:
    anchor = "    var addStreamDialog by remember { mutableStateOf(false) }\n"
    if anchor not in ui:
        raise SystemExit("Missing platform search state anchor")
    ui = ui.replace(anchor, anchor +
        "    var platformSearch by remember { mutableStateOf<Pair<String, String>?>(null) }\n" +
        "    var platformSearchFor by remember { mutableStateOf<CatalogItem?>(null) }\n", 1)

ui = ui.replace(
    "enabled = playback != null || resumePrompt != null || sourcePickerFor != null ||",
    "enabled = platformSearch != null || playback != null || resumePrompt != null || sourcePickerFor != null ||", 1)
ui = ui.replace(
    "        when {\n            playback != null -> playback = null",
    "        when {\n            platformSearch != null -> { platformSearch = null; platformSearchFor = null }\n            playback != null -> playback = null", 1)

if "val activePlatformSearch = platformSearch" not in ui:
    marker = "            val sourceItem = sourcePickerFor\n"
    block = """            val activePlatformSearch = platformSearch
            if (activePlatformSearch != null) {
                PlatformVideoDialog(
                    provider = activePlatformSearch.first,
                    query = activePlatformSearch.second,
                    onDismiss = { platformSearch = null; platformSearchFor = null },
                    onVideoSelected = { videoUrl ->
                        platformSearchFor?.let { playback = PlaybackRequest(it, videoUrl, 0L) }
                        platformSearch = null
                        platformSearchFor = null
                    }
                )
            }

"""
    if marker not in ui:
        raise SystemExit("Missing source picker state anchor")
    ui = ui.replace(marker, block + marker, 1)

if "onSearchVk =" not in ui:
    anchor = "                    onAddUrl = { addStreamDialog = true },\n"
    callbacks = """                    onSearchVk = {
                        platformSearchFor = sourceItem
                        val query = buildString {
                            append(sourceItem.title)
                            sourceItem.year.takeIf { it.isNotBlank() }?.let { append(" ").append(it) }
                            append(if (sourceItem.mediaType == "tv") " сериал" else " фильм")
                        }
                        platformSearch = "VK Видео" to query
                        sourcePickerFor = null
                    },
                    onSearchRutube = {
                        platformSearchFor = sourceItem
                        val query = buildString {
                            append(sourceItem.title)
                            sourceItem.year.takeIf { it.isNotBlank() }?.let { append(" ").append(it) }
                            append(if (sourceItem.mediaType == "tv") " сериал" else " фильм")
                        }
                        platformSearch = "RUTUBE" to query
                        sourcePickerFor = null
                    },
"""
    if anchor not in ui:
        raise SystemExit("Missing source picker callback anchor")
    ui = ui.replace(anchor, anchor + callbacks, 1)

signature = "    onAddUrl: () -> Unit,\n    onSelect: (CatalogItem) -> Unit"
if "onSearchVk: () -> Unit" not in ui:
    if signature not in ui:
        raise SystemExit("Missing SourcePickerDialog signature")
    ui = ui.replace(signature,
        "    onAddUrl: () -> Unit,\n    onSearchVk: () -> Unit,\n    onSearchRutube: () -> Unit,\n    onSelect: (CatalogItem) -> Unit", 1)

button_anchor = '''                OutlinedButton(onClick = onPickLocal, modifier = Modifier.fillMaxWidth()) { Text("Добавить локальный файл") }
                OutlinedButton(onClick = onAddUrl, modifier = Modifier.fillMaxWidth()) { Text("Добавить HTTPS-ссылку") }'''
if "OutlinedButton(onClick = onSearchVk)" not in ui:
    if button_anchor not in ui:
        raise SystemExit("Missing source picker button anchor")
    ui = ui.replace(button_anchor, '''                Text("Найти видео по названию", color = Accent, fontWeight = FontWeight.SemiBold)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = onSearchVk) { Text("VK Видео") }
                    OutlinedButton(onClick = onSearchRutube) { Text("RUTUBE") }
                }
''' + button_anchor, 1)

episode_call = """                            onLoadEpisodes = { number -> viewModel.loadEpisodes(details, number) },
                            onBack = { selectedItem = null }"""
episode_call_new = """                            onLoadEpisodes = { number -> viewModel.loadEpisodes(details, number) },
                            onSearchEpisode = { provider, query ->
                                platformSearchFor = details
                                platformSearch = provider to query
                            },
                            onBack = { selectedItem = null }"""
if "onSearchEpisode = {" not in ui:
    if episode_call not in ui:
        raise SystemExit("Detail-page episode callback anchor was not found")
    ui = ui.replace(episode_call, episode_call_new, 1)

episode_signature = """    onLoadEpisodes: (Int) -> Unit,
    onBack: () -> Unit"""
episode_signature_new = """    onLoadEpisodes: (Int) -> Unit,
    onSearchEpisode: (String, String) -> Unit,
    onBack: () -> Unit"""
if "onSearchEpisode: (String, String) -> Unit" not in ui:
    if episode_signature not in ui:
        raise SystemExit("DetailPage signature anchor was not found")
    ui = ui.replace(episode_signature, episode_signature_new, 1)

episode_row = """                                Text(listOfNotNull(episode.runtime?.let { "$it мин" }).joinToString(), color = TextMuted, fontSize = 11.sp)
                            }"""
episode_row_new = """                                Text(listOfNotNull(episode.runtime?.let { "$it мин" }).joinToString(), color = TextMuted, fontSize = 11.sp)
                                val episodeQuery = buildString {
                                    append(item.title)
                                    item.year.takeIf { it.isNotBlank() }?.let { append(" ").append(it) }
                                    append(" сезон ").append(selectedSeason)
                                    append(" серия ").append(episode.number)
                                    append(" ").append(episode.title)
                                }
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    TextButton(onClick = { onSearchEpisode("VK Видео", episodeQuery) }) { Text("VK Видео") }
                                    TextButton(onClick = { onSearchEpisode("RUTUBE", episodeQuery) }) { Text("RUTUBE") }
                                }
                            }"""
if "val episodeQuery = buildString" not in ui:
    if episode_row not in ui:
        raise SystemExit("Episode row anchor was not found")
    ui = ui.replace(episode_row, episode_row_new, 1)

ui_path.write_text(ui, encoding="utf-8")
template = Path(__file__).parent / "templates/PlatformVideoDialog.kt"
target = project / "app/src/main/java/ru/lumen/tv/ui/PlatformVideoDialog.kt"
target.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(template, target)

player_path = project / "app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"
player = player_path.read_text(encoding="utf-8")
if "import android.content.Intent" not in player:
    player = player.replace(
        "package ru.lumen.tv.player",
        "package ru.lumen.tv.player" + chr(10) + chr(10) +
        "import android.content.Intent" + chr(10) + "import android.net.Uri", 1)
player = player.replace(
    "OfficialEmbedPlayer(item.title, embedUrl, onExit)",
    "OfficialEmbedPlayer(item.title, embedUrl, sourceUri, onExit)", 1)
player = player.replace(
    "private fun OfficialEmbedPlayer(title: String, embedUrl: String, onExit: () -> Unit)",
    "private fun OfficialEmbedPlayer(title: String, embedUrl: String, originalUrl: String, onExit: () -> Unit)", 1)
fallback_anchor = '            TextButton(onClick = onExit) { Text("Закрыть") }'
if "Открыть на платформе" not in player:
    if fallback_anchor not in player:
        raise SystemExit("Official player fallback button anchor was not found")
    player = player.replace(fallback_anchor,
        '            TextButton(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(originalUrl))) } }) { Text("Открыть на платформе") }' + chr(10) +
        fallback_anchor, 1)
player_path.write_text(player, encoding="utf-8")

gradle_path = project / "app/build.gradle.kts"
gradle = gradle_path.read_text(encoding="utf-8")
gradle, c = re.subn(r"versionCode\s*=\s*\d+", "versionCode = 10", gradle, count=1)
gradle, n = re.subn(r'versionName\s*=\s*"[^"]+"', 'versionName = "2.0.5"', gradle, count=1)
if c != 1 or n != 1:
    raise SystemExit("Could not set CINORA 2.0.5 version metadata")
gradle_path.write_text(gradle, encoding="utf-8")

for token in ("onSearchVk =", "onSearchRutube =", "onVideoSelected ="):
    if token not in ui:
        raise SystemExit("Integration check failed: " + token)
print("VK Video/RUTUBE search and official-player handoff installed.")

# Build trigger: keep this integration in the Android CI path.

# CI rerun after correcting the Android workflow command.
