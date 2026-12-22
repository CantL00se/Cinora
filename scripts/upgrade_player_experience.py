from pathlib import Path
import re, sys
p=Path(sys.argv[1])
main=p/"app/src/main/java/ru/lumen/tv/MainActivity.kt"
manifest=p/"app/src/main/AndroidManifest.xml"
player=p/"app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"
gradle=p/"app/build.gradle.kts"
session=p/"app/src/main/java/ru/lumen/tv/player/PlaybackSession.kt"
session.write_text("""package ru.lumen.tv.player
object PlaybackSession { @Volatile var isActive: Boolean = false }
""")
m=main.read_text()
if "PlaybackSession" not in m:
 m=m.replace("import ru.lumen.tv.ui.LumenApp\n","import ru.lumen.tv.ui.LumenApp\nimport android.app.PictureInPictureParams\nimport android.os.Build\nimport android.util.Rational\nimport ru.lumen.tv.player.PlaybackSession\n",1)
 m=m.replace("    override fun onCreate(savedInstanceState: Bundle?) {","""    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (PlaybackSession.isActive && Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            runCatching { enterPictureInPictureMode(PictureInPictureParams.Builder().setAspectRatio(Rational(16, 9)).build()) }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {""",1)
 main.write_text(m)
x=manifest.read_text()
x=x.replace('android:exported="true"\n            android:screenOrientation="landscape">','android:exported="true"\n            android:resizeableActivity="true"\n            android:supportsPictureInPicture="true">')
x=x.replace('keyboard|keyboardHidden|navigation|orientation|screenLayout|screenSize','keyboard|keyboardHidden|navigation|orientation|screenLayout|screenSize|smallestScreenSize')
manifest.write_text(x)
s=player.read_text()
if "PlaybackSession.isActive = true" not in s:
 s=s.replace("    var fullScreenChromeClient by remember { mutableStateOf<FullscreenVideoChromeClient?>(null) }","""    var fullScreenChromeClient by remember { mutableStateOf<FullscreenVideoChromeClient?>(null) }
    var confirmExit by remember { mutableStateOf(false) }
    DisposableEffect(embedUrl) { PlaybackSession.isActive = true; onDispose { PlaybackSession.isActive = false } }""",1)
 s=s.replace("        else onExit()","        else confirmExit = true",1)
 s=s.replace('TextButton(onClick = onExit) { Text("Закрыть") }','TextButton(onClick = { confirmExit = true }) { Text("Закрыть") }',1)
 embed='''        )
    }
}

@Composable
private fun Media3PlayerScreen('''
 dlg='''        )
    }
    if (confirmExit) {
        AlertDialog(
            onDismissRequest = { confirmExit = false },
            title = { Text("Завершить просмотр?") },
            text = { Text("Можно свернуть видео в плавающее окно или закрыть плеер.") },
            confirmButton = { TextButton(onClick = {
                confirmExit = false
                val activity = generateSequence(context) { (it as? android.content.ContextWrapper)?.baseContext }.filterIsInstance<android.app.Activity>().firstOrNull()
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) runCatching {
                    activity?.enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().setAspectRatio(android.util.Rational(16,9)).build())
                }
            }) { Text("Свернуть в окно") } },
            dismissButton = { TextButton(onClick = { confirmExit = false; onExit() }) { Text("Закрыть плеер") } }
        )
    }
}

@Composable
private fun Media3PlayerScreen('''
 marker = "@Composable\nprivate fun Media3PlayerScreen("
 marker_index = s.find(marker)
 if marker_index < 0:
  raise SystemExit("Media3 player composable anchor missing")
 function_end = s.rfind("\n}", 0, marker_index)
 if function_end < 0:
  raise SystemExit("Official embed player closing brace missing")
 if "Свернуть в окно" not in s[:marker_index]:
  dialog_block = """
    if (confirmExit) {
        AlertDialog(
            onDismissRequest = { confirmExit = false },
            title = { Text("Завершить просмотр?") },
            text = { Text("Можно свернуть видео в плавающее окно или закрыть плеер.") },
            confirmButton = { TextButton(onClick = {
                confirmExit = false
                val activity = generateSequence(context) { (it as? android.content.ContextWrapper)?.baseContext }.filterIsInstance<android.app.Activity>().firstOrNull()
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) runCatching {
                    activity?.enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().setAspectRatio(android.util.Rational(16,9)).build())
                }
            }) { Text("Свернуть в окно") } },
            dismissButton = { TextButton(onClick = { confirmExit = false; onExit() }) { Text("Закрыть плеер") } }
        )
    }
"""
  s = s[:function_end] + "\n" + dialog_block + s[function_end:]
 s=s.replace("    var playerView by remember { mutableStateOf<PlayerView?>(null) }","""    var playerView by remember { mutableStateOf<PlayerView?>(null) }
    var confirmExit by remember { mutableStateOf(false) }
    DisposableEffect(sourceUri) { PlaybackSession.isActive = true; onDispose { PlaybackSession.isActive = false } }""",1)
 s=s.replace("    BackHandler { onExit() }","    BackHandler { confirmExit = true }",1)
 s=s.replace("Key.Back -> { onExit(); true }","Key.Back -> { confirmExit = true; true }",1)
 s=s.replace('TextButton(onClick = onExit) { Text("Закрыть") }','TextButton(onClick = { confirmExit = true }) { Text("Закрыть") }',1)
 s=s.replace("import androidx.compose.foundation.background\n","import androidx.compose.foundation.background\nimport androidx.compose.foundation.border\nimport androidx.compose.ui.draw.shadow\n",1)
 s=s.replace(".background(Color(0xD9090A10), RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))",".background(Color(0xE6100D1B), RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))\n                    .border(1.dp, Color(0x889B6BFF), RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))\n                    .shadow(22.dp, RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))",1)
 s=s.replace("    if (showQualityMenu) {","""    if (confirmExit) {
        AlertDialog(
            onDismissRequest = { confirmExit = false },
            title = { Text("Завершить просмотр?") },
            text = { Text("Видео можно оставить в плавающем окне и продолжить пользоваться приложением.") },
            confirmButton = { TextButton(onClick = {
                confirmExit = false
                val activity = generateSequence(context) { (it as? android.content.ContextWrapper)?.baseContext }.filterIsInstance<android.app.Activity>().firstOrNull()
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) runCatching {
                    activity?.enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().setAspectRatio(android.util.Rational(16,9)).build())
                }
            }) { Text("Свернуть в окно") } },
            dismissButton = { TextButton(onClick = { confirmExit = false; onExit() }) { Text("Закрыть плеер") } }
        )
    }
    if (showQualityMenu) {""",1)
 player.write_text(s)
g=gradle.read_text()
g,n1=re.subn(r'versionCode\s*=\s*11','versionCode = 12',g,count=1)
g,n2=re.subn(r'versionName\s*=\s*"2\.0\.6"','versionName = "2.0.7"',g,count=1)
if n1!=1 or n2!=1: raise SystemExit("Version bump failed")
gradle.write_text(g)
if 'supportsPictureInPicture="true"' not in x or 'PlaybackSession.isActive = true' not in s or 'Завершить просмотр?' not in s: raise SystemExit("PiP/player validation failed")

# Revalidated by CI after workflow continuation fix.
