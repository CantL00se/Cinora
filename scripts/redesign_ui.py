from pathlib import Path
import re, sys
root = Path(sys.argv[1]) / 'app/src/main/java/ru/lumen/tv/ui/AppUi.kt'
s = root.read_text()
start = s.index('@Composable\nprivate fun SettingsPage(')
end = s.index('\n@Composable\nprivate fun SourcePickerDialog', start)
replacement = r'''@Composable
private fun SettingsPage(
    state: AppUiState,
    onQuality: (String) -> Unit,
    onAudio: (String) -> Unit,
    onSubtitles: (String) -> Unit,
    onClearProgress: () -> Unit,
    onClearHistory: () -> Unit
) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(start = 42.dp, end = 42.dp, top = 28.dp, bottom = 42.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Text("Настройки", color = TextMain, fontSize = 30.sp, fontWeight = FontWeight.Bold)
            Text("Настройте воспроизведение и поведение CINORA", color = TextMuted, fontSize = 14.sp)
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            SettingsGroup("ВОСПРОИЗВЕДЕНИЕ", "Качество видео и языковые предпочтения", Modifier.weight(1f)) {
                SettingDropdown("Качество видео", state.settings.preferredQuality,
                    listOf("Авто", "480p", "720p", "1080p", "1440p", "2160p"), onQuality)
                SettingsDivider()
                SettingDropdown("Язык аудио", state.settings.audioLanguage,
                    listOf("ru", "en", "ja", "de"), onAudio)
                SettingsDivider()
                SettingDropdown("Язык субтитров", state.settings.subtitleLanguage,
                    listOf("ru", "en", "ja", "de", "off"), onSubtitles)
            }
            SettingsGroup("ДАННЫЕ", "Управление локальной историей", Modifier.weight(1f)) {
                SettingsAction("Продолжение просмотра", "Удалить сохранённые позиции и прогресс", "Очистить", onClearProgress)
                SettingsDivider()
                SettingsAction("История поиска", "Удалить недавние поисковые запросы", "Очистить", onClearHistory)
            }
        }
        SettingsGroup("О ПРИЛОЖЕНИИ", "Информация и источники данных", Modifier.fillMaxWidth()) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("CINORA", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
                    Text("Версия 2.0.0 · Android TV", color = TextMuted, fontSize = 12.sp)
                }
                Text("2.0.0", color = Color(0xFFD3C7FF), fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.background(Color(0x332D2450), RoundedCornerShape(20.dp)).padding(horizontal = 13.dp, vertical = 7.dp))
            }
            SettingsDivider()
            Text("Метаданные и изображения предоставляет TMDB. CINORA не связана с TMDB и не является официальным продуктом TMDB.", color = TextMuted, fontSize = 12.sp, lineHeight = 18.sp)
        }
    }
}

@Composable
private fun SettingsGroup(title: String, subtitle: String, modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.background(Brush.linearGradient(listOf(Color(0xFF191B29), Color(0xFF11131D))), RoundedCornerShape(19.dp))
        .border(1.dp, Color(0xFF2B2D40), RoundedCornerShape(19.dp)).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(15.dp)) {
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(title, color = Color(0xFFBBA6FF), fontSize = 10.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = 1.4.sp)
            Text(subtitle, color = TextMuted, fontSize = 12.sp)
        }
        content()
    }
}

@Composable
private fun SettingsDivider() {
    Box(Modifier.fillMaxWidth().height(1.dp).background(Color(0xFF2A2D3C)))
}

@Composable
private fun SettingsAction(title: String, description: String, action: String, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Text(title, color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            Text(description, color = TextMuted, fontSize = 11.sp)
        }
        var focused by remember { mutableStateOf(false) }
        val scale by animateFloatAsState(if (focused) 1.045f else 1f, label = "settingsActionScale")
        OutlinedButton(onClick = onClick, modifier = Modifier.scale(scale).onFocusChanged { focused = it.isFocused },
            shape = RoundedCornerShape(11.dp),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = if (focused) Color.White else Color(0xFFD0C3FF))) {
            Text(action, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
        }
    }
}

@Composable
private fun SettingDropdown(label: String, current: String, options: List<String>, onSelected: (String) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (focused) 1.025f else 1f, label = "settingDropdownScale")
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(label, color = TextMain, fontSize = 13.sp, modifier = Modifier.weight(1f))
        Box {
            OutlinedButton(onClick = { expanded = true }, modifier = Modifier.scale(scale).onFocusChanged { focused = it.isFocused },
                shape = RoundedCornerShape(11.dp), colors = ButtonDefaults.outlinedButtonColors(
                    contentColor = if (focused) Color.White else Color(0xFFD0C3FF))) {
                Text(if (current == "off") "Выключены" else current.uppercase(), fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
            }
            DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                options.forEach { option ->
                    DropdownMenuItem(text = { Text(if (option == "off") "Выключены" else option.uppercase()) },
                        onClick = { onSelected(option); expanded = false })
                }
            }
        }
    }
}
'''
s = s[:start] + replacement + s[end:]
s = s.replace('import androidx.compose.foundation.layout.Column\n', 'import androidx.compose.foundation.layout.Column\nimport androidx.compose.foundation.layout.ColumnScope\n', 1)
s = s.replace('val highlighted = active || focused\n                TextButton(', 'val highlighted = active || focused\n                val navScale by animateFloatAsState(if (focused) 1.07f else 1f, label = "navScale")\n                TextButton(', 1)
s = s.replace('modifier = Modifier.onFocusChanged { focused = it.isFocused }\n                        .background(', 'modifier = Modifier.scale(navScale).onFocusChanged { focused = it.isFocused }\n                        .background(', 1)
s = s.replace('val scale by animateFloatAsState(if (focused) 1.055f else 1f, label = "posterScale")', 'val scale by animateFloatAsState(if (focused) 1.075f else 1f, label = "posterScale")', 1)
# Restore local media and user-owned HTTPS sources in the title source chooser.
source_anchor = '''                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(onClick = {
                                    platformSearch = "VK Видео" to providerItem.title
                                    sourcePickerFor = null
                                }) { Text("VK Видео") }
                                Button(onClick = {
                                    platformSearch = "RUTUBE" to providerItem.title
                                    sourcePickerFor = null
                                }) { Text("RUTUBE") }
                            }'''
source_replacement = source_anchor + '''
                            Text("Мои источники", color = Accent, fontWeight = FontWeight.SemiBold)
                            if (state.localMedia.isEmpty()) {
                                Text("Локальных файлов и добавленных ссылок пока нет.", color = TextMuted, fontSize = 12.sp)
                            } else {
                                state.localMedia.forEach { source ->
                                    TextButton(onClick = {
                                        val uri = source.sourceUri
                                        if (!uri.isNullOrBlank()) {
                                            val progress = state.progress.firstOrNull { it.id == source.id }
                                            playback = PlaybackRequest(source, uri, progress?.positionMs ?: 0L)
                                            sourcePickerFor = null
                                        }
                                    }) {
                                        Text(source.title, color = TextMain, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    }
                                }
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = { sourcePickerFor = null; onPickLocalVideo() }) { Text("Добавить файл") }
                                OutlinedButton(onClick = { sourcePickerFor = null; addStreamDialog = true }) { Text("Добавить HTTPS") }
                            }'''
if source_anchor in s:
    s = s.replace(source_anchor, source_replacement, 1)
else:
    print("Local-source chooser enhancement skipped: source archive uses a different UI layout")
root.write_text(s)
print('CINORA UI redesign applied')


# Smooth native player controls and lightweight transitions.
player = root.parents[1] / "player/PlayerScreen.kt"
if player.exists():
    ps = player.read_text()
    back = "import androidx.activity.compose.BackHandler"
    if "import androidx.compose.animation.AnimatedVisibility" not in ps:
        ps = ps.replace(back, back + "\n" + """import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.core.tween
""", 1)
    old_controls = """        if (controlsVisible) {
            Column(
                modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth()
                    .background(Color(0xD9090A10), RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))
                    .padding(horizontal = 34.dp, vertical = 17.dp),
                verticalArrangement = Arrangement.spacedBy(9.dp)
            ) {"""
    new_controls = """        AnimatedVisibility(
            visible = controlsVisible,
            modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth(),
            enter = fadeIn(animationSpec = tween(220)) +
                slideInVertically(initialOffsetY = { it / 4 }, animationSpec = tween(220)),
            exit = fadeOut(animationSpec = tween(180)) +
                slideOutVertically(targetOffsetY = { it / 4 }, animationSpec = tween(180))
        ) {
            Column(
                modifier = Modifier.fillMaxWidth()
                    .background(Color(0xD9090A10), RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))
                    .padding(horizontal = 34.dp, vertical = 17.dp),
                verticalArrangement = Arrangement.spacedBy(9.dp)
            ) {"""
    if old_controls in ps:
        ps = ps.replace(old_controls, new_controls, 1)
    elif "AnimatedVisibility(\\n            visible = controlsVisible" not in ps:
        print("Player controls animation skipped: source archive uses a different player layout")
    tick_block = """    LaunchedEffect(exoPlayer) {
        while (true) {
            currentPosition = exoPlayer.currentPosition.coerceAtLeast(0L)
            duration = exoPlayer.duration.takeIf { it > 0 && it != C.TIME_UNSET } ?: 0L
            if (duration > 0L) onProgress(currentPosition, duration)
            delay(3_000)
        }
    }
"""
    smooth_tick_block = """    LaunchedEffect(exoPlayer) {
        var persistTicks = 0
        while (true) {
            currentPosition = exoPlayer.currentPosition.coerceAtLeast(0L)
            duration = exoPlayer.duration.takeIf { it > 0 && it != C.TIME_UNSET } ?: 0L
            persistTicks += 1
            if (duration > 0L && persistTicks >= 6) {
                onProgress(currentPosition, duration)
                persistTicks = 0
            }
            delay(500)
        }
    }
"""
    if tick_block in ps:
        ps = ps.replace(tick_block, smooth_tick_block, 1)
    player.write_text(ps)
    print("Smooth player controls and timeline updates applied")


# Fix Android Compose key handling: nativeKeyEvent is unavailable in the
# Compose UI version resolved by this project. Use Compose Key values instead.
player_file = root.parents[1] / "player/PlayerScreen.kt"
if player_file.exists():
    source = player_file.read_text()
    source = source.replace("import android.view.KeyEvent as AndroidKeyEvent\n", "")
    source = source.replace("import androidx.compose.ui.input.key.nativeKeyEvent\n", "")
    if "import androidx.compose.ui.input.key.Key\n" not in source:
        source = source.replace(
            "import androidx.compose.ui.input.key.KeyEventType\n",
            "import androidx.compose.ui.input.key.Key\nimport androidx.compose.ui.input.key.KeyEventType\n",
            1
        )
    source = source.replace("val key = event.nativeKeyEvent.keyCode", "val key = event.key")
    source = source.replace("AndroidKeyEvent.KEYCODE_DPAD_CENTER, AndroidKeyEvent.KEYCODE_ENTER", "Key.DirectionCenter, Key.Enter")
    source = source.replace("AndroidKeyEvent.KEYCODE_DPAD_LEFT", "Key.DirectionLeft")
    source = source.replace("AndroidKeyEvent.KEYCODE_DPAD_RIGHT", "Key.DirectionRight")
    source = source.replace("AndroidKeyEvent.KEYCODE_BACK", "Key.Back")
    player_file.write_text(source)
    print("Compose player key handling fixed")


# KeyEvent.key is an extension property in the Compose UI version used here.
player_file = root.parents[1] / "player/PlayerScreen.kt"
if player_file.exists():
    source = player_file.read_text()
    key_import = "import androidx.compose.ui.input.key.Key\n"
    key_extension_import = "import androidx.compose.ui.input.key.key\n"
    if key_import in source and key_extension_import not in source:
        source = source.replace(key_import, key_import + key_extension_import, 1)
        player_file.write_text(source)
        print("Compose KeyEvent.key extension import added")
