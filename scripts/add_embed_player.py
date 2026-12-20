from pathlib import Path
import sys

project = Path(sys.argv[1])
player = project / "app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"
source = player.read_text()

if "fun officialEmbedUrl(" not in source:
    wrapper = r"""
@Composable
fun PlayerScreen(
    item: CatalogItem,
    sourceUri: String,
    startPositionMs: Long,
    preferredAudioLanguage: String,
    preferredSubtitleLanguage: String,
    preferredQuality: String,
    onProgress: (Long, Long) -> Unit,
    onExit: () -> Unit
) {
    val embedUrl = remember(sourceUri) { officialEmbedUrl(sourceUri) }
    if (embedUrl != null) {
        OfficialEmbedPlayer(item.title, embedUrl, onExit)
    } else {
        Media3PlayerScreen(
            item = item,
            sourceUri = sourceUri,
            startPositionMs = startPositionMs,
            preferredAudioLanguage = preferredAudioLanguage,
            preferredSubtitleLanguage = preferredSubtitleLanguage,
            preferredQuality = preferredQuality,
            onProgress = onProgress,
            onExit = onExit
        )
    }
}

private fun officialEmbedUrl(raw: String): String? {
    val uri = runCatching { android.net.Uri.parse(raw.trim()) }.getOrNull() ?: return null
    if (!uri.scheme.equals("https", true)) return null
    val host = uri.host?.lowercase() ?: return null
    val path = uri.path.orEmpty()

    if (host == "rutube.ru" || host == "www.rutube.ru" || host == "m.rutube.ru") {
        val segments = path.split('/').filter { it.isNotBlank() }
        val id = when {
            segments.size >= 3 && segments[0] == "play" && segments[1] == "embed" -> segments[2]
            segments.size >= 2 && segments[0] == "video" -> segments[1]
            else -> return null
        }
        if (!id.matches(Regex("[A-Za-z0-9_-]{8,64}"))) return null
        return "https://rutube.ru/play/embed/$id"
    }

    if (host == "vk.com" || host == "www.vk.com" || host == "m.vk.com" ||
        host == "vkvideo.ru" || host == "www.vkvideo.ru") {
        if (path == "/video_ext.php") {
            val oid = uri.getQueryParameter("oid") ?: return null
            val id = uri.getQueryParameter("id") ?: return null
            if (!oid.matches(Regex("-?[0-9]{1,15}")) || !id.matches(Regex("[0-9]{1,20}"))) return null
            val hash = uri.getQueryParameter("hash")
            return android.net.Uri.Builder()
                .scheme("https").authority("vk.com").path("/video_ext.php")
                .appendQueryParameter("oid", oid)
                .appendQueryParameter("id", id)
                .apply { if (!hash.isNullOrBlank()) appendQueryParameter("hash", hash) }
                .build().toString()
        }
        val match = Regex("/video(-?[0-9]+)_([0-9]+)").find(path) ?: return null
        return android.net.Uri.Builder()
            .scheme("https").authority("vk.com").path("/video_ext.php")
            .appendQueryParameter("oid", match.groupValues[1])
            .appendQueryParameter("id", match.groupValues[2])
            .apply {
                uri.getQueryParameter("hash")?.takeIf { it.isNotBlank() }?.let {
                    appendQueryParameter("hash", it)
                }
            }.build().toString()
    }
    return null
}

@Composable
private fun OfficialEmbedPlayer(title: String, embedUrl: String, onExit: () -> Unit) {
    val context = androidx.compose.ui.platform.LocalContext.current
    var pageError by remember(embedUrl) { mutableStateOf<String?>(null) }
    var webView by remember { mutableStateOf<android.webkit.WebView?>(null) }

    BackHandler { onExit() }

    DisposableEffect(embedUrl) {
        onDispose {
            webView?.apply {
                stopLoading()
                loadUrl("about:blank")
                clearHistory()
                removeAllViews()
                destroy()
            }
            webView = null
        }
    }

    Box(Modifier.fillMaxSize().background(Color.Black)) {
        AndroidView(
            factory = { viewContext ->
                android.webkit.WebView(viewContext).apply {
                    settings.javaScriptEnabled = true
                    settings.domStorageEnabled = true
                    settings.mediaPlaybackRequiresUserGesture = false
                    settings.loadsImagesAutomatically = true
                    settings.mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
                    settings.allowFileAccess = false
                    settings.allowContentAccess = false
                    webViewClient = object : android.webkit.WebViewClient() {
                        override fun shouldOverrideUrlLoading(
                            view: android.webkit.WebView,
                            request: android.webkit.WebResourceRequest
                        ): Boolean {
                            val target = request.url
                            val targetHost = target.host?.lowercase().orEmpty()
                            val allowed = target.scheme == "https" && (
                                targetHost == "vk.com" || targetHost.endsWith(".vk.com") ||
                                targetHost == "vkvideo.ru" || targetHost.endsWith(".vkvideo.ru") ||
                                targetHost == "rutube.ru" || targetHost.endsWith(".rutube.ru")
                            )
                            return !allowed
                        }

                        override fun onReceivedError(
                            view: android.webkit.WebView,
                            request: android.webkit.WebResourceRequest,
                            error: android.webkit.WebResourceError
                        ) {
                            if (request.isForMainFrame) pageError = "Не удалось загрузить встроенный плеер. Проверьте доступность видео и подключение к интернету."
                        }
                    }
                    webChromeClient = android.webkit.WebChromeClient()
                    setBackgroundColor(android.graphics.Color.BLACK)
                    loadUrl(embedUrl)
                }.also { webView = it }
            },
            update = { view -> if (view.url == null || view.url == "about:blank") view.loadUrl(embedUrl) },
            modifier = Modifier.fillMaxSize()
        )
        Column(
            Modifier.align(Alignment.TopStart)
                .background(Color(0xB9000000), RoundedCornerShape(bottomEnd = 14.dp))
                .padding(horizontal = 16.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(title, color = Color.White, fontSize = 14.sp)
            Text("Официальный встроенный плеер", color = Color.LightGray, fontSize = 11.sp)
            if (pageError != null) Text(pageError!!, color = Color(0xFFFFB4AB), fontSize = 12.sp)
            TextButton(onClick = onExit) { Text("Закрыть") }
        }
    }
}

"""
    anchor = "@Composable\nfun PlayerScreen("
    if anchor not in source:
        raise SystemExit("PlayerScreen composable anchor not found")
    source = source.replace(anchor, wrapper + "@Composable\nprivate fun Media3PlayerScreen(", 1)

player.write_text(source)

ui = project / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
text = ui.read_text()
text = text.replace(
    'label = { Text("HTTPS-ссылка на видео или поток") }',
    'label = { Text("HTTPS-ссылка на видео, VK Видео или RUTUBE") }'
)
text = text.replace(
    'Text("Используйте ссылку на медиаконтент, к которому у вас есть права доступа. Поддерживаемые форматы зависят от Media3 и источника.", color = TextMuted, fontSize = 12.sp)',
    'Text("Поддерживаются прямые HTTPS-видеопотоки, а также публичные ссылки VK Видео и RUTUBE через их официальные встроенные плееры. Защищённые и недоступные для встраивания ролики могут не запускаться.", color = TextMuted, fontSize = 12.sp)'
)
ui.write_text(text)

# Mark this as a distinct app build instead of reusing the old 2.0.0 package version.
import re
gradle = project / "app/build.gradle.kts"
gradle_source = gradle.read_text()
gradle_source, code_count = re.subn(r"versionCode\\s*=\\s*5", "versionCode = 6", gradle_source, count=1)
gradle_source, name_count = re.subn(r'versionName\\s*=\\s*"2\\.0\\.0"', 'versionName = "2.0.1"', gradle_source, count=1)
if code_count != 1 or name_count != 1:
    raise SystemExit("Could not safely advance CINORA versionCode/versionName in source archive")
gradle.write_text(gradle_source)
