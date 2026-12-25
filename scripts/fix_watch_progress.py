from pathlib import Path
import sys

project = Path(sys.argv[1])
player_path = project / "app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"
player = player_path.read_text(encoding="utf-8")

old_call = "OfficialEmbedPlayer(item.title, embedUrl, sourceUri, onExit)"
new_call = "OfficialEmbedPlayer(item.title, embedUrl, sourceUri, onProgress, onExit)"
if old_call in player:
    player = player.replace(old_call, new_call, 1)
elif new_call not in player:
    raise SystemExit("OfficialEmbedPlayer call anchor missing")

old_signature = "private fun OfficialEmbedPlayer(title: String, embedUrl: String, originalUrl: String, onExit: () -> Unit)"
new_signature = "private fun OfficialEmbedPlayer(title: String, embedUrl: String, originalUrl: String, onProgress: (Long, Long) -> Unit, onExit: () -> Unit)"
if old_signature in player:
    player = player.replace(old_signature, new_signature, 1)
elif new_signature not in player:
    raise SystemExit("OfficialEmbedPlayer signature anchor missing")

poll_marker = "    DisposableEffect(embedUrl) { PlaybackSession.isActive = true; onDispose { PlaybackSession.isActive = false } }\n"
poll_block = r'''    LaunchedEffect(webView) {
        val activeWebView = webView ?: return@LaunchedEffect
        while (true) {
            activeWebView.evaluateJavascript(
                """(function(){
                    try {
                        var videos = Array.prototype.slice.call(document.querySelectorAll('video'));
                        var video = videos.find(function(v) {
                            return !isNaN(v.duration) && isFinite(v.duration) && v.duration > 0 &&
                                (v.currentTime > 0 || !v.paused);
                        }) || videos.find(function(v) {
                            return !isNaN(v.duration) && isFinite(v.duration) && v.duration > 0;
                        });
                        if (!video) return '';
                        return Math.floor(video.currentTime * 1000) + '|' + Math.floor(video.duration * 1000);
                    } catch (e) { return ''; }
                })()"""
            ) { result ->
                val values = result?.trim()?.trim('"')?.split('|')
                val position = values?.getOrNull(0)?.toLongOrNull()
                val duration = values?.getOrNull(1)?.toLongOrNull()
                if (position != null && duration != null && position >= 0L && duration > 0L) {
                    onProgress(position, duration)
                }
            }
            delay(4_000)
        }
    }

'''
if "LaunchedEffect(webView)" not in player:
    if poll_marker not in player:
        raise SystemExit("WebView lifecycle anchor missing")
    player = player.replace(poll_marker, poll_marker + poll_block, 1)

if "import kotlinx.coroutines.delay" not in player:
    player = player.replace("import java.util.Locale\n", "import java.util.Locale\nimport kotlinx.coroutines.delay\n", 1)

if new_call not in player or new_signature not in player or "LaunchedEffect(webView)" not in player or "onProgress(position, duration)" not in player:
    raise SystemExit("Embedded playback progress integration validation failed")

player_path.write_text(player, encoding="utf-8")
print("VK/RUTUBE embedded-player watch progress polling installed.")
