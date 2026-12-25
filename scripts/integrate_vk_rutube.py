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


fullscreen_client_source = r"""package ru.lumen.tv.player

import android.os.Build
import android.os.Message
import android.view.View
import android.view.ViewGroup
import android.view.Window
import android.view.WindowInsets
import android.view.WindowManager
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.widget.FrameLayout

/**
 * Handles the HTML5 video fullscreen contract for VK Video and RUTUBE WebViews.
 * The provider's custom video surface is attached to the WebView's own window,
 * so it covers the Compose dialog/player chrome instead of staying inside it.
 */
class FullscreenVideoChromeClient(
    private val hostWindow: Window?,
    private val onProgress: (Int) -> Unit = {},
    private val onCreateWindowHandler: ((WebView, Boolean, Boolean, Message) -> Boolean)? = null
) : WebChromeClient() {
    private var customView: View? = null
    private var customViewCallback: CustomViewCallback? = null
    private var previousSystemUiVisibility: Int = 0
    private var hadFullscreenFlag: Boolean = false

    val isFullscreen: Boolean
        get() = customView != null

    override fun onCreateWindow(view: WebView, isDialog: Boolean, isUserGesture: Boolean, resultMsg: Message): Boolean {
        return onCreateWindowHandler?.invoke(view, isDialog, isUserGesture, resultMsg) ?: false
    }

    override fun onProgressChanged(view: WebView?, newProgress: Int) {
        super.onProgressChanged(view, newProgress)
        onProgress(newProgress)
    }

    override fun onShowCustomView(view: View, callback: CustomViewCallback) {
        showCustomView(view, callback)
    }

    @Suppress("DEPRECATION")
    override fun onShowCustomView(
        view: View,
        requestedOrientation: Int,
        callback: CustomViewCallback
    ) {
        showCustomView(view, callback)
    }

    @Suppress("DEPRECATION")
    private fun showCustomView(view: View, callback: CustomViewCallback) {
        val window = hostWindow
        if (window == null || customView != null) {
            callback.onCustomViewHidden()
            return
        }
        val decor = window.decorView as? ViewGroup
        if (decor == null) {
            callback.onCustomViewHidden()
            return
        }

        previousSystemUiVisibility = decor.systemUiVisibility
        hadFullscreenFlag = (window.attributes.flags and WindowManager.LayoutParams.FLAG_FULLSCREEN) != 0
        (view.parent as? ViewGroup)?.removeView(view)
        view.setBackgroundColor(android.graphics.Color.BLACK)
        decor.addView(
            view,
            FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        )
        customView = view
        customViewCallback = callback
        window.addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN)

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.insetsController?.let { controller ->
                controller.systemBarsBehavior =
                    android.view.WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                controller.hide(WindowInsets.Type.systemBars())
            }
        } else {
            decor.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
                View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            )
        }
    }

    @Suppress("DEPRECATION")
    override fun onHideCustomView() {
        val view = customView ?: return
        (view.parent as? ViewGroup)?.removeView(view)
        customView = null

        val callback = customViewCallback
        customViewCallback = null
        callback?.onCustomViewHidden()

        val window = hostWindow ?: return
        val decor = window.decorView
        if (!hadFullscreenFlag) {
            window.clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN)
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.insetsController?.show(WindowInsets.Type.systemBars())
        }
        decor.systemUiVisibility = previousSystemUiVisibility
    }

    fun hideFullscreen() {
        if (customView != null) onHideCustomView()
    }

    fun dispose() {
        hideFullscreen()
    }
}
"""
fullscreen_client_target = project / "app/src/main/java/ru/lumen/tv/player/FullscreenVideoChromeClient.kt"
fullscreen_client_target.parent.mkdir(parents=True, exist_ok=True)
fullscreen_client_target.write_text(fullscreen_client_source, encoding="utf-8")

dialog_source = target.read_text(encoding="utf-8")
if "FullscreenVideoChromeClient" not in dialog_source:
    dialog_source = dialog_source.replace(
        "import androidx.compose.ui.Modifier\n",
        "import androidx.compose.ui.Modifier\n"
        "import androidx.compose.ui.platform.LocalView\n"
        "import androidx.compose.ui.window.DialogWindowProvider\n"
        "import ru.lumen.tv.player.FullscreenVideoChromeClient\n",
        1
    )
    dialog_source = dialog_source.replace(
        "    var error by remember { mutableStateOf<String?>(null) }\n",
        "    var error by remember { mutableStateOf<String?>(null) }\n"
        "    var fullScreenChromeClient by remember { mutableStateOf<FullscreenVideoChromeClient?>(null) }\n",
        1
    )
    dialog_source = dialog_source.replace(
        "    BackHandler {\n        if (web?.canGoBack() == true) web?.goBack() else onDismiss()\n    }\n",
        "    BackHandler {\n"
        "        if (fullScreenChromeClient?.isFullscreen == true) fullScreenChromeClient?.hideFullscreen()\n"
        "        else if (web?.canGoBack() == true) web?.goBack() else onDismiss()\n"
        "    }\n",
        1
    )
    dialog_source = dialog_source.replace(
        "        onDispose {\n            web?.apply { stopLoading(); loadUrl(\"about:blank\"); removeAllViews(); destroy() }\n",
        "        onDispose {\n            fullScreenChromeClient?.dispose()\n"
        "            web?.apply { stopLoading(); loadUrl(\"about:blank\"); removeAllViews(); destroy() }\n",
        1
    )
    dialog_source = dialog_source.replace(
        "    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {\n",
        "    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {\n"
        "        val dialogWindow = (LocalView.current.parent as? DialogWindowProvider)?.window\n",
        1
    )
    dialog_source = dialog_source.replace(
        "                        webChromeClient = object : WebChromeClient() {\n"
        "                            override fun onProgressChanged(v: WebView?, value: Int) { progress = value }\n"
        "                        }\n",
        "                        webChromeClient = FullscreenVideoChromeClient(dialogWindow) { progress = it }\n"
        "                            .also { fullScreenChromeClient = it }\n",
        1
    )
    if "FullscreenVideoChromeClient(" not in dialog_source or "setSupportMultipleWindows(false)" not in dialog_source or "window.open = function(url)" not in dialog_source:
        raise SystemExit("Fullscreen or same-WebView video-navigation handler is missing from the VK/RUTUBE search dialog")
    target.write_text(dialog_source, encoding="utf-8")

player_path = project / "app/src/main/java/ru/lumen/tv/player/PlayerScreen.kt"
player = player_path.read_text(encoding="utf-8")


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

if "FullscreenVideoChromeClient(hostWindow)" not in player:
    context_anchor = "    val context = androidx.compose.ui.platform.LocalContext.current\n"
    if context_anchor not in player:
        raise SystemExit("Official player context anchor was not found")
    host_window = (
        "    val hostWindow = remember(context) {\n"
        "        var candidate: android.content.Context? = context\n"
        "        while (candidate != null && candidate !is android.app.Activity) {\n"
        "            candidate = (candidate as? android.content.ContextWrapper)?.baseContext\n"
        "        }\n"
        "        (candidate as? android.app.Activity)?.window\n"
        "    }\n"
    )
    player = player.replace(context_anchor, context_anchor + host_window, 1)

    web_state_anchor = "    var webView by remember { mutableStateOf<android.webkit.WebView?>(null) }\n"
    player = player.replace(
        web_state_anchor,
        web_state_anchor + "    var fullScreenChromeClient by remember { mutableStateOf<FullscreenVideoChromeClient?>(null) }\n",
        1
    )
    player = player.replace(
        "    BackHandler { onExit() }\n",
        "    BackHandler {\n"
        "        if (fullScreenChromeClient?.isFullscreen == true) fullScreenChromeClient?.hideFullscreen()\n"
        "        else onExit()\n"
        "    }\n",
        1
    )
    player = player.replace(
        "        onDispose {\n            webView?.apply {\n",
        "        onDispose {\n            fullScreenChromeClient?.dispose()\n"
        "            webView?.apply {\n",
        1
    )
    player = player.replace(
        "                    webChromeClient = android.webkit.WebChromeClient()\n",
        "                    webChromeClient = hostWindow?.let { FullscreenVideoChromeClient(it) }\n"
        "                        ?.also { fullScreenChromeClient = it }\n"
        "                        ?: android.webkit.WebChromeClient()\n",
        1
    )

player_path.write_text(player, encoding="utf-8")

if not fullscreen_client_target.is_file():
    raise SystemExit("FullscreenVideoChromeClient.kt was not generated")
if "fullScreenChromeClient?.hideFullscreen()" not in dialog_source or "fullScreenChromeClient?.hideFullscreen()" not in player:
    raise SystemExit("Back-button fullscreen exit handling is missing")


gradle_path = project / "app/build.gradle.kts"
gradle = gradle_path.read_text(encoding="utf-8")
gradle, c = re.subn(r"versionCode\s*=\s*\d+", "versionCode = 11", gradle, count=1)
gradle, n = re.subn(r'versionName\s*=\s*"[^"]+"', 'versionName = "2.0.6"', gradle, count=1)
if c != 1 or n != 1:
    raise SystemExit("Could not set CINORA 2.0.5 version metadata")
gradle_path.write_text(gradle, encoding="utf-8")

for token in ("onSearchVk =", "onSearchRutube =", "onVideoSelected ="):
    if token not in ui:
        raise SystemExit("Integration check failed: " + token)
print("VK Video/RUTUBE search and official-player handoff installed.")

# Build trigger: keep this integration in the Android CI path.

# CI rerun after correcting the Android workflow command.
