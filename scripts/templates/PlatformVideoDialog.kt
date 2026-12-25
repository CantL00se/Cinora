package ru.lumen.tv.ui

import android.net.Uri
import android.webkit.CookieManager
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.window.DialogWindowProvider
import ru.lumen.tv.player.FullscreenVideoChromeClient
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

@Composable
fun PlatformVideoDialog(
    provider: String,
    query: String,
    onDismiss: () -> Unit,
    onVideoSelected: (String) -> Unit
) {
    val vk = provider == "VK Видео"
    val searchUrl = if (vk) "https://vk.com/video?q=" + Uri.encode(query)
        else "https://rutube.ru/search/?query=" + Uri.encode(query)
    var web by remember { mutableStateOf<WebView?>(null) }
    var progress by remember { mutableIntStateOf(0) }
    var error by remember { mutableStateOf<String?>(null) }
    var fullScreenChromeClient by remember { mutableStateOf<FullscreenVideoChromeClient?>(null) }

    BackHandler {
        if (fullScreenChromeClient?.isFullscreen == true) fullScreenChromeClient?.hideFullscreen()
        else if (web?.canGoBack() == true) web?.goBack() else onDismiss()
    }
    DisposableEffect(Unit) {
        onDispose {
            fullScreenChromeClient?.dispose()
            web?.apply { stopLoading(); loadUrl("about:blank"); removeAllViews(); destroy() }
            web = null
        }
    }
    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        val dialogWindow = (LocalView.current.parent as? DialogWindowProvider)?.window
        Surface(Modifier.fillMaxSize(.98f), shape = RoundedCornerShape(16.dp), color = Color(0xFF10121A)) {
            Column(Modifier.fillMaxSize().padding(10.dp)) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween) {
                    Column(Modifier.weight(1f)) {
                        Text(provider, color = Color.White, fontSize = 18.sp)
                        Text("Выбери видео: $query", color = Color(0xFFB7B8C6), fontSize = 12.sp)
                    }
                    TextButton(onClick = onDismiss) { Text("Закрыть") }
                }
                if (progress in 1..99) LinearProgressIndicator(
                    progress = { progress / 100f }, modifier = Modifier.fillMaxWidth(),
                    color = Color(0xFF9A7BFF), trackColor = Color(0xFF292B39)
                )
                error?.let { Text(it, color = Color(0xFFFFB4AB), fontSize = 12.sp) }
                Text("Нажми на найденный ролик — CINORA откроет официальный встроенный плеер.",
                    color = Color(0xFFB7B8C6), fontSize = 12.sp)
                AndroidView(modifier = Modifier.fillMaxWidth().weight(1f), factory = { context ->
                    WebView(context).apply {
                        web = this
                        settings.javaScriptEnabled = true
                        settings.domStorageEnabled = true
                        settings.mediaPlaybackRequiresUserGesture = true
                        settings.setSupportMultipleWindows(true)
                        settings.javaScriptCanOpenWindowsAutomatically = true
                        settings.loadsImagesAutomatically = true
                        settings.allowFileAccess = false
                        settings.allowContentAccess = false
                        CookieManager.getInstance().setAcceptCookie(true)
                        CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)
                        webViewClient = object : WebViewClient() {
                            override fun onPageStarted(v: WebView?, url: String?, icon: android.graphics.Bitmap?) {
                                progress = 1; error = null
                                val selected = url?.let { if (vk) parseVk(it) else parseRutube(it) }
                                if (selected != null) onVideoSelected(selected)
                            }
                            override fun onPageFinished(v: WebView?, url: String?) { progress = 100 }
                            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
                                if (!r.isForMainFrame) return false
                                val url = r.url.toString()
                                val selected = if (vk) parseVk(url) else parseRutube(url)
                                if (selected != null) { onVideoSelected(selected); return true }
                                val h = r.url.host?.lowercase().orEmpty()
                                val allowed = if (vk) h == "vk.com" || h.endsWith(".vk.com") ||
                                    h == "vkvideo.ru" || h.endsWith(".vkvideo.ru")
                                else h == "rutube.ru" || h.endsWith(".rutube.ru")
                                return r.url.scheme != "https" || !allowed
                            }
                            override fun onReceivedError(v: WebView?, r: WebResourceRequest?, e: android.webkit.WebResourceError?) {
                                if (r?.isForMainFrame == true) error = "Не удалось загрузить поиск. Проверь подключение."
                            }
                        }
                        webChromeClient = FullscreenVideoChromeClient(
                            hostWindow = dialogWindow,
                            onProgress = { progress = it },
                            onCreateWindowHandler = { view, isDialog, isUserGesture, resultMsg ->
                                val popup = WebView(view.context)
                                popup.settings.javaScriptEnabled = true
                                popup.settings.domStorageEnabled = true
                                popup.webViewClient = object : WebViewClient() {
                                    override fun shouldOverrideUrlLoading(v: WebView, request: WebResourceRequest): Boolean {
                                        val target = request.url.toString()
                                        val selected = if (vk) parseVk(target) else parseRutube(target)
                                        if (selected != null) { onVideoSelected(selected); return true }
                                        return false
                                    }
                                    override fun onPageStarted(v: WebView?, url: String?, icon: android.graphics.Bitmap?) {
                                        val selected = url?.let { if (vk) parseVk(it) else parseRutube(it) }
                                        if (selected != null) onVideoSelected(selected)
                                    }
                                }
                                val transport = resultMsg.obj as? WebView.WebViewTransport
                                if (transport == null) {
                                    popup.destroy()
                                    false
                                } else {
                                    transport.webView = popup
                                    resultMsg.sendToTarget()
                                    true
                                }
                            }
                        ).also { fullScreenChromeClient = it }
                        loadUrl(searchUrl)
                        requestFocus()
                    }
                }, update = {})
            }
        }
    }
}

private fun parseRutube(raw: String): String? {
    val u = runCatching { Uri.parse(raw) }.getOrNull() ?: return null
    val h = u.host?.lowercase().orEmpty()
    if (u.scheme != "https" || (h != "rutube.ru" && !h.endsWith(".rutube.ru"))) return null
    val p = u.path.orEmpty().split('/').filter(String::isNotBlank)
    val id = when {
        p.size >= 2 && p[0] == "video" -> p[1]
        p.size >= 3 && p[0] == "play" && p[1] == "embed" -> p[2]
        else -> return null
    }
    return if (id.matches(Regex("[A-Za-z0-9_-]{8,64}"))) "https://rutube.ru/video/$id/" else null
}

private fun parseVk(raw: String): String? {
    val u = runCatching { Uri.parse(raw) }.getOrNull() ?: return null
    val h = u.host?.lowercase().orEmpty()
    if (u.scheme != "https" || (h != "vk.com" && !h.endsWith(".vk.com") &&
        h != "vkvideo.ru" && !h.endsWith(".vkvideo.ru"))) return null
    if (u.path == "/video_ext.php") {
        val oid = u.getQueryParameter("oid") ?: return null
        val id = u.getQueryParameter("id") ?: return null
        if (!oid.matches(Regex("-?[0-9]{1,15}")) || !id.matches(Regex("[0-9]{1,20}"))) return null
        return Uri.Builder().scheme("https").authority("vk.com").path("/video_ext.php")
            .appendQueryParameter("oid", oid).appendQueryParameter("id", id)
            .apply { u.getQueryParameter("hash")?.let { appendQueryParameter("hash", it) } }.build().toString()
    }
    val m = Regex("/video(-?[0-9]+)_([0-9]+)").find(u.path.orEmpty())
        ?: u.getQueryParameter("z")?.let { Regex("video(-?[0-9]+)_([0-9]+)").find(it) }
        ?: return null
    return Uri.Builder().scheme("https").authority("vk.com")
        .path("/video${m.groupValues[1]}_${m.groupValues[2]}")
        .apply { u.getQueryParameter("hash")?.let { appendQueryParameter("hash", it) } }.build().toString()
}
