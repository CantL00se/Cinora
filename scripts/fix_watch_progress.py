from pathlib import Path
import sys

project = Path(sys.argv[1])
player_path = project / "app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"
player = player_path.read_text(encoding="utf-8")

old_call = "OfficialEmbedPlayer(item.title, embedUrl, sourceUri, onProgress, onExit)"
new_call = "OfficialEmbedPlayer(item.title, embedUrl, sourceUri, startPositionMs, onProgress, onExit)"
if old_call in player:
    player = player.replace(old_call, new_call, 1)
elif new_call not in player:
    raise SystemExit("OfficialEmbedPlayer call anchor missing")

start = player.find("@Composable\nprivate fun OfficialEmbedPlayer(")
end = player.find("@Composable\nprivate fun Media3PlayerScreen(", start)
if start < 0 or end < 0:
    raise SystemExit("OfficialEmbedPlayer function boundaries not found")

replacement = r'''@Composable
private fun OfficialEmbedPlayer(
    title: String,
    embedUrl: String,
    originalUrl: String,
    startPositionMs: Long,
    onProgress: (Long, Long) -> Unit,
    onExit: () -> Unit
) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val hostWindow = remember(context) {
        var candidate: android.content.Context? = context
        while (candidate != null && candidate !is android.app.Activity) {
            candidate = (candidate as? android.content.ContextWrapper)?.baseContext
        }
        (candidate as? android.app.Activity)?.window
    }
    val isRutube = remember(embedUrl) { android.net.Uri.parse(embedUrl).host?.contains("rutube", true) == true }
    val providerFrameUrl = remember(embedUrl, startPositionMs) {
        val builder = android.net.Uri.parse(embedUrl).buildUpon()
        if (isRutube) {
            builder.appendQueryParameter("getPlayOptions", "duration")
            if (startPositionMs > 0L) builder.appendQueryParameter("t", (startPositionMs / 1000L).toString())
        } else {
            builder.appendQueryParameter("js_api", "1")
        }
        builder.build().toString()
    }
    val providerScript = if (isRutube) "" else """<script src="https://vk.com/js/api/videoplayer.js"></script>"""
    val allowedOrigins = if (isRutube) {
        "origin === 'https://rutube.ru' || origin.endsWith('.rutube.ru')"
    } else {
        "origin === 'https://vk.com' || origin.endsWith('.vk.com') || origin === 'https://vkvideo.ru' || origin.endsWith('.vkvideo.ru')"
    }
    val wrapperHtml = remember(providerFrameUrl, isRutube, startPositionMs) {
        """
        <!doctype html>
        <html><head>
          <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
          <meta charset="utf-8">
          <style>html,body{margin:0;padding:0;width:100%;height:100%;background:#000;overflow:hidden}
          iframe{display:block;width:100%;height:100%;border:0;background:#000}</style>
          $providerScript
        </head><body>
          <iframe id="cinora-provider" src="$providerFrameUrl"
            allow="autoplay; encrypted-media; fullscreen; picture-in-picture; clipboard-write"
            allowfullscreen webkitallowfullscreen mozallowfullscreen></iframe>
          <script>
          (function() {
            var frame = document.getElementById('cinora-provider');
            var durationMs = 0;
            window.__cinoraProgress = null;
            function save(time, duration) {
              time = Number(time); duration = Number(duration);
              if (isFinite(time) && time >= 0 && isFinite(duration) && duration > 0) {
                durationMs = Math.floor(duration * 1000);
                window.__cinoraProgress = { p: Math.floor(time * 1000), d: durationMs };
              }
            }
            window.addEventListener('message', function(event) {
              if (!frame || event.source !== frame.contentWindow) return;
              var origin = String(event.origin || '').toLowerCase();
              if (!($allowedOrigins)) return;
              var message = event.data;
              if (typeof message === 'string') {
                try { message = JSON.parse(message); } catch (_) { return; }
              }
              if (!message || typeof message !== 'object') return;
              var data = message.data || message;
              if (message.type === 'player:durationChange') {
                var d = Number(data.duration);
                if (isFinite(d) && d > 0) {
                  durationMs = Math.floor(d * 1000);
                  if (window.__cinoraProgress) window.__cinoraProgress.d = durationMs;
                }
              }
              if (message.type === 'player:playOptionsLoaded' || message.type === 'player:playOptionLoaded') {
                var d = Number(data.duration);
                if (isFinite(d) && d > 0) {
                  durationMs = Math.floor(d * 1000);
                  if (window.__cinoraProgress) window.__cinoraProgress.d = durationMs;
                }
              }
              if (message.type === 'player:currentTime') save(data.time, data.duration || durationMs / 1000);
            });
            if (!$isRutube) {
              function bindVk() {
                if (!frame || !window.VK || !window.VK.VideoPlayer || window.__cinoraVkPlayer) return false;
                try {
                  var player = window.VK.VideoPlayer(frame);
                  window.__cinoraVkPlayer = player;
                  function update(state) {
                    state = state || {};
                    var t = Number(state.time), d = Number(state.duration);
                    if (!(isFinite(t) && t >= 0)) { try { t = Number(player.getCurrentTime()); } catch (_) { t = NaN; } }
                    if (!(isFinite(d) && d > 0)) { try { d = Number(player.getDuration()); } catch (_) { d = NaN; } }
                    save(t, d);
                  }
                  ['inited','timeupdate','paused','started','resumed','ended'].forEach(function(name) {
                    try { player.on(name, update); } catch (_) {}
                  });
                  if (__START_MS__ > 0) {
                    try { player.on('inited', function() { player.seek(__START_MS__ / 1000); }); } catch (_) {}
                  }
                  update({});
                  return true;
                } catch (_) { return false; }
              }
              frame.addEventListener('load', bindVk);
              var attempts = 0;
              var retry = setInterval(function() {
                attempts++;
                if (bindVk() || attempts > 40) clearInterval(retry);
              }, 300);
            }
            setInterval(function() {
              var player = window.__cinoraVkPlayer;
              if (player) {
                try { save(player.getCurrentTime(), player.getDuration()); } catch (_) {}
              }
            }, 2000);
          })();
          </script>
        </body></html>
        """.replace("__START_MS__", startPositionMs.toString())
            .replace("$allowedOrigins", allowedOrigins)
            .replace("$isRutube", isRutube.toString())
    }

    var pageError by remember(embedUrl) { mutableStateOf<String?>(null) }
    var webView by remember { mutableStateOf<android.webkit.WebView?>(null) }
    var fullScreenChromeClient by remember { mutableStateOf<FullscreenVideoChromeClient?>(null) }
    var confirmExit by remember { mutableStateOf(false) }

    fun deliverProgress(result: String?) {
        val values = result?.trim()?.trim('"')?.split('|')
        val position = values?.getOrNull(0)?.toLongOrNull()
        val duration = values?.getOrNull(1)?.toLongOrNull()
        if (position != null && duration != null && position >= 0L && duration > 0L) {
            onProgress(position, duration)
        }
    }

    DisposableEffect(embedUrl) { PlaybackSession.isActive = true; onDispose { PlaybackSession.isActive = false } }

    LaunchedEffect(webView, wrapperHtml) {
        val activeWebView = webView ?: return@LaunchedEffect
        while (true) {
            activeWebView.evaluateJavascript(
                """(function(){
                    var p = window.__cinoraProgress;
                    return p && p.p >= 0 && p.d > 0 ? Math.floor(p.p) + '|' + Math.floor(p.d) : '';
                })()"""
            ) { result -> deliverProgress(result) }
            delay(2_500)
        }
    }

    fun exitWithProgressCheckpoint() {
        val active = webView
        if (active == null) { onExit(); return }
        active.evaluateJavascript(
            """(function(){
                var p = window.__cinoraProgress;
                return p && p.p >= 0 && p.d > 0 ? Math.floor(p.p) + '|' + Math.floor(p.d) : '';
            })()"""
        ) { result ->
            deliverProgress(result)
            onExit()
        }
    }

    BackHandler {
        if (fullScreenChromeClient?.isFullscreen == true) fullScreenChromeClient?.hideFullscreen()
        else confirmExit = true
    }

    DisposableEffect(embedUrl) {
        onDispose {
            fullScreenChromeClient?.dispose()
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
                    android.webkit.CookieManager.getInstance().setAcceptCookie(true)
                    android.webkit.CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)
                    webViewClient = object : android.webkit.WebViewClient() {
                        override fun shouldOverrideUrlLoading(
                            view: android.webkit.WebView,
                            request: android.webkit.WebResourceRequest
                        ): Boolean {
                            if (!request.isForMainFrame) return false
                            val host = request.url.host?.lowercase().orEmpty()
                            val allowed = host == "vk.com" || host.endsWith(".vk.com") ||
                                host == "vkvideo.ru" || host.endsWith(".vkvideo.ru") ||
                                host == "rutube.ru" || host.endsWith(".rutube.ru")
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
                    webChromeClient = hostWindow?.let { FullscreenVideoChromeClient(it) }
                        ?.also { fullScreenChromeClient = it }
                        ?: android.webkit.WebChromeClient()
                    setBackgroundColor(android.graphics.Color.BLACK)
                    loadDataWithBaseURL("https://cinora.local/", wrapperHtml, "text/html", "UTF-8", null)
                }.also { webView = it }
            },
            update = { view ->
                if (view.url == null || view.url == "about:blank") {
                    view.loadDataWithBaseURL("https://cinora.local/", wrapperHtml, "text/html", "UTF-8", null)
                }
            },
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
            OutlinedButton(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(originalUrl))) } }) { Text("Открыть на платформе") }
            OutlinedButton(onClick = { confirmExit = true }) { Text("Закрыть") }
        }
    }

    if (confirmExit) {
        AlertDialog(
            onDismissRequest = { confirmExit = false },
            title = { Text("Завершить просмотр?") },
            text = { Text("Можно свернуть видео в плавающее окно или закрыть плеер.") },
            confirmButton = { Button(onClick = {
                confirmExit = false
                val activity = generateSequence(context) { (it as? android.content.ContextWrapper)?.baseContext }.filterIsInstance<android.app.Activity>().firstOrNull()
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) runCatching {
                    activity?.enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().setAspectRatio(android.util.Rational(16,9)).build())
                }
            }) { Text("Свернуть в окно") } },
            dismissButton = { OutlinedButton(onClick = { confirmExit = false; exitWithProgressCheckpoint() }) { Text("Закрыть плеер") } }
        )
    }
}

'''
player = player[:start] + replacement + player[end:]

if "startPositionMs: Long,\n    onProgress: (Long, Long) -> Unit" not in player:
    raise SystemExit("Embedded player start position parameter missing")
if "window.__cinoraProgress" not in player or "VK.VideoPlayer(frame)" not in player or "player:currentTime" not in player:
    raise SystemExit("Provider playback API bridge validation failed")
if "LaunchedEffect(webView, wrapperHtml)" not in player:
    raise SystemExit("Provider progress polling validation failed")

player_path.write_text(player, encoding="utf-8")
print("VK Video JS API + RUTUBE postMessage progress bridge installed; resume timestamp passed into both players.")
