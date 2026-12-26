from pathlib import Path
import sys
r=Path(sys.argv[1])
def edit(path, old, new, label):
 p=r/path; s=p.read_text(encoding="utf-8")
 if old in s: s=s.replace(old,new,1)
 elif new not in s: raise SystemExit(label+" anchor missing")
 p.write_text(s,encoding="utf-8")

# Room history table with an explicit 1 -> 2 migration.
f="app/src/main/java/ru/lumen/tv/data/AppDatabase.kt"; s=(r/f).read_text()
if "data class HistoryEntity(" not in s:
 a='@Entity(tableName = "local_media")\ndata class LocalMediaEntity('
 h='''@Entity(tableName = "watch_history")
data class HistoryEntity(
    @PrimaryKey val id: String, val title: String, val mediaType: String,
    val posterPath: String?, val sourceUri: String, val positionMs: Long,
    val durationMs: Long, val watchedAt: Long
)

'''
 if s.count(a)!=1: raise SystemExit("History entity anchor missing")
 s=s.replace(a,h+a,1)
if "fun observeHistory()" not in s:
 a='''    @Query("SELECT * FROM local_media ORDER BY addedAt DESC")
    fun observeLocalMedia(): Flow<List<LocalMediaEntity>>'''
 h='''    @Query("SELECT * FROM watch_history ORDER BY watchedAt DESC LIMIT 100")
    fun observeHistory(): Flow<List<HistoryEntity>>
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun saveHistory(item: HistoryEntity)
    @Query("DELETE FROM watch_history")
    suspend fun clearWatchHistory()

'''
 if s.count(a)!=1: raise SystemExit("History DAO anchor missing")
 s=s.replace(a,h+a,1)
s=s.replace('''entities = [SavedItemEntity::class, ProgressEntity::class, LocalMediaEntity::class],
    version = 1,''','''entities = [SavedItemEntity::class, ProgressEntity::class, LocalMediaEntity::class, HistoryEntity::class],
    version = 2,''',1)
if "MIGRATION_1_2" not in s:
 a='''    companion object {
        @Volatile private var instance: AppDatabase? = null'''
 h='''    companion object {
        private val MIGRATION_1_2 = object : androidx.room.migration.Migration(1, 2) {
            override fun migrate(database: androidx.sqlite.db.SupportSQLiteDatabase) {
                database.execSQL("""CREATE TABLE IF NOT EXISTS watch_history (
                    id TEXT NOT NULL PRIMARY KEY, title TEXT NOT NULL, mediaType TEXT NOT NULL,
                    posterPath TEXT, sourceUri TEXT NOT NULL, positionMs INTEGER NOT NULL,
                    durationMs INTEGER NOT NULL, watchedAt INTEGER NOT NULL
                )""")
            }
        }
        @Volatile private var instance: AppDatabase? = null'''
 if s.count(a)!=1: raise SystemExit("Room migration anchor missing")
 s=s.replace(a,h,1)
s=s.replace('''                "lumen_tv.db"
            ).build().also { instance = it }''','''                "lumen_tv.db"
            ).addMigrations(MIGRATION_1_2).build().also { instance = it }''',1)
if "fun HistoryEntity.toCatalogItem()" not in s:
 s+='''
fun HistoryEntity.toCatalogItem() = CatalogItem(id=id, mediaType=mediaType, title=title, posterPath=posterPath, sourceUri=sourceUri)
fun HistoryEntity.toProgressEntity() = ProgressEntity(id, title, mediaType, posterPath, sourceUri, positionMs, durationMs, watchedAt)
'''
(r/f).write_text(s)

# Every playback checkpoint also updates history; completed items leave Continue Watching but stay in History.
f="app/src/main/java/ru/lumen/tv/data/AppRepository.kt"; s=(r/f).read_text()
old='''    suspend fun saveProgress(item: CatalogItem, uri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        if (positionMs >= durationMs - 20_000L) {
            dao.removeProgress(item.id)
            return
        }
        dao.saveProgress(
            ProgressEntity(
                id = item.id,
                title = item.title,
                mediaType = item.mediaType,
                posterPath = item.posterPath,
                sourceUri = uri,
                positionMs = positionMs,
                durationMs = durationMs,
                updatedAt = System.currentTimeMillis()
            )
        )
    }'''
new='''    suspend fun saveProgress(item: CatalogItem, uri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        val now = System.currentTimeMillis()
        dao.saveHistory(HistoryEntity(item.id, item.title, item.mediaType, item.posterPath, uri,
            positionMs.coerceAtMost(durationMs), durationMs, now))
        if (positionMs >= durationMs - 20_000L) {
            dao.removeProgress(item.id)
            return
        }
        dao.saveProgress(ProgressEntity(item.id, item.title, item.mediaType, item.posterPath, uri,
            positionMs, durationMs, now))
    }'''
if old not in s and "dao.saveHistory(" not in s: raise SystemExit("Repository progress anchor missing")
if old in s: s=s.replace(old,new,1)
(r/f).write_text(s)

# Single conflated writer: newer checkpoints replace queued ones, but never cancel a Room write in progress.
f="app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"; s=(r/f).read_text()
if "import kotlinx.coroutines.channels.Channel" not in s: s=s.replace("import kotlinx.coroutines.Job\n","import kotlinx.coroutines.Job\nimport kotlinx.coroutines.channels.Channel\n",1)
if "import ru.lumen.tv.data.HistoryEntity" not in s: s=s.replace("import ru.lumen.tv.data.ProgressEntity\n","import ru.lumen.tv.data.ProgressEntity\nimport ru.lumen.tv.data.HistoryEntity\n",1)
if "val history: List<HistoryEntity>" not in s: s=s.replace("    val progress: List<ProgressEntity> = emptyList(),\n","    val progress: List<ProgressEntity> = emptyList(),\n    val history: List<HistoryEntity> = emptyList(),\n",1)
if "private data class ProgressCheckpoint(" not in s:
 s=s.replace("class AppViewModel(application: Application) : AndroidViewModel(application) {","""private data class ProgressCheckpoint(val item: CatalogItem, val uri: String, val position: Long, val duration: Long)

class AppViewModel(application: Application) : AndroidViewModel(application) {""",1)
if "private val progressCheckpoints =" not in s:
 s=s.replace("    private var progressSaveJob: Job? = null\n","    private val progressCheckpoints = Channel<ProgressCheckpoint>(Channel.CONFLATED)\n",1)
if "repository.dao.observeHistory()" not in s:
 a='''        viewModelScope.launch {
            repository.dao.observeProgress().collectLatest { rows ->
                _state.update { it.copy(progress = rows) }
            }
        }'''
 h=a+'''
        viewModelScope.launch {
            repository.dao.observeHistory().collectLatest { rows -> _state.update { it.copy(history = rows) } }
        }
        viewModelScope.launch(Dispatchers.IO) {
            for (checkpoint in progressCheckpoints) {
                repository.saveProgress(checkpoint.item, checkpoint.uri, checkpoint.position, checkpoint.duration)
            }
        }'''
 if s.count(a)!=1: raise SystemExit("ViewModel observer anchor missing")
 s=s.replace(a,h,1)
old='''    fun saveProgress(item: CatalogItem, sourceUri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        progressSaveJob?.cancel()
        progressSaveJob = viewModelScope.launch(Dispatchers.IO) {
            repository.saveProgress(item, sourceUri, positionMs, durationMs)
        }
    }'''
new='''    fun saveProgress(item: CatalogItem, sourceUri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        progressCheckpoints.trySend(ProgressCheckpoint(item, sourceUri, positionMs, durationMs))
    }

    fun clearWatchHistory() {
        viewModelScope.launch(Dispatchers.IO) { repository.dao.clearWatchHistory() }
    }'''
if old in s: s=s.replace(old,new,1)
elif "progressCheckpoints.trySend(" not in s: raise SystemExit("ViewModel save anchor missing")
(r/f).write_text(s)

# Material 3 expressive-inspired system: richer tonal palette, expressive rounded shapes, ambient gradients and glow.
f="app/src/main/java/ru/lumen/tv/ui/AppUi.kt"; s=(r/f).read_text()
for imp,anchor in [
 ("import androidx.compose.material3.Shapes\n","import androidx.compose.material3.Slider\n"),
 ("import androidx.compose.ui.draw.drawBehind\n","import androidx.compose.ui.draw.scale\n"),
 ("import androidx.compose.ui.geometry.Offset\n","import androidx.compose.ui.graphics.Brush\n"),
 ("import ru.lumen.tv.data.HistoryEntity\n","import ru.lumen.tv.data.ProgressEntity\n"),
 ("import ru.lumen.tv.data.toProgressEntity\n","import ru.lumen.tv.data.toCatalogItem\n")]:
 if imp.strip() not in s:
  if anchor not in s: raise SystemExit("UI import anchor missing: "+anchor)
  s=s.replace(anchor,anchor+imp,1)
if "private fun Modifier.cinoraGlow" not in s:
 a="private val TextMuted = Color(0xFF9A9CAD)\n"
 h='''private val TextMuted = Color(0xFFB7B6C8)
private val GlowViolet = Color(0xFF9B78FF)
private val GlowCyan = Color(0xFF56DDF5)
private fun Modifier.cinoraGlow(color: Color = GlowViolet): Modifier = drawBehind {
    drawRect(Brush.radialGradient(listOf(color.copy(alpha=.22f), color.copy(alpha=.07f), Color.Transparent),
        center=Offset(size.width*.5f,size.height*.48f), radius=size.maxDimension*.92f))
}
'''
 if s.count(a)!=1: raise SystemExit("Theme color anchor missing")
 s=s.replace(a,h,1)
s=s.replace('''    LIBRARY("Медиатека"), FAVORITES("Избранное"), SEARCH("Поиск"), SETTINGS("Настройки")''','''    LIBRARY("Медиатека"), FAVORITES("Избранное"), HISTORY("История"), SEARCH("Поиск"), SETTINGS("Настройки")''',1)
old='''        colorScheme = darkColorScheme(
            primary = Accent,
            onPrimary = Color.White,
            secondary = Color(0xFF58D9F5),
            background = Background,
            surface = Panel,
            onSurface = TextMain
        )
    ) {
        Box(Modifier.fillMaxSize().background(Background)) {'''
new='''        colorScheme = darkColorScheme(
            primary = Color(0xFFB69CFF), onPrimary = Color(0xFF211044),
            primaryContainer = Color(0xFF39265F), onPrimaryContainer = Color(0xFFE9DDFF),
            secondary = GlowCyan, onSecondary = Color(0xFF002F38),
            secondaryContainer = Color(0xFF12434D), tertiary = Color(0xFFFFB4A8),
            onTertiary = Color(0xFF5C160D), background = Background, surface = Panel,
            surfaceVariant = Color(0xFF252638), onSurface = TextMain,
            onSurfaceVariant = Color(0xFFC5C2D7)
        ),
        shapes = Shapes(
            extraSmall = RoundedCornerShape(10.dp), small = RoundedCornerShape(16.dp),
            medium = RoundedCornerShape(22.dp), large = RoundedCornerShape(30.dp),
            extraLarge = RoundedCornerShape(38.dp)
        )
    ) {
        Box(Modifier.fillMaxSize().background(Brush.radialGradient(
            colors=listOf(Color(0xFF21183A),Color(0xFF11131F),Background),
            center=Offset(.82f,.08f),radius=1500f
        ))) {'''
if old in s: s=s.replace(old,new,1)
elif "shapes = Shapes(" not in s: raise SystemExit("Material theme anchor missing")
if "Section.HISTORY -> HistoryPage(" not in s:
 a='''                            Section.FAVORITES -> SavedPage(
                                title = "Избранное",'''
 h='''                            Section.HISTORY -> HistoryPage(
                                history = state.history,
                                onResume = { entry ->
                                    val position = if (entry.durationMs > 0L && entry.positionMs >= entry.durationMs - 20_000L) 0L else entry.positionMs
                                    val request = PlaybackRequest(entry.toCatalogItem(), entry.sourceUri, position)
                                    if (position > 0L) resumePrompt = request else playback = request
                                },
                                onClear = viewModel::clearWatchHistory
                            )
                            Section.FAVORITES -> SavedPage(
                                title = "Избранное",'''
 if s.count(a)!=1: raise SystemExit("History section anchor missing")
 s=s.replace(a,h,1)
if "private fun HistoryPage(" not in s:
 a="@Composable\nprivate fun CatalogPage("
 h='''@Composable
private fun HistoryPage(history: List<HistoryEntity>, onResume: (HistoryEntity) -> Unit, onClear: () -> Unit) {
    Column(Modifier.fillMaxSize().padding(horizontal=responsivePagePadding(),vertical=18.dp),
        verticalArrangement=Arrangement.spacedBy(14.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment=Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("История просмотров", color=TextMain, fontSize=27.sp, fontWeight=FontWeight.Bold)
                Text("Последние 100 просмотренных видео", color=TextMuted, fontSize=12.sp)
            }
            if (history.isNotEmpty()) OutlinedButton(onClick=onClear) { Text("Очистить") }
        }
        if (history.isEmpty()) Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center) {
            Text("Здесь появятся просмотренные фильмы и серии",color=TextMuted)
        } else LazyColumn(verticalArrangement=Arrangement.spacedBy(12.dp)) {
            items(history,key={it.id}) { entry ->
                ProgressCard(progress=entry.toProgressEntity(),onClick={onResume(entry)})
            }
        }
    }
}

'''
 if s.count(a)!=1: raise SystemExit("History page anchor missing")
 s=s.replace(a,h+a,1)
s=s.replace('''.background(if (focused) Color(0xFF26223A) else Panel, RoundedCornerShape(15.dp))
            .border(''','''.background(if (focused) Color(0xFF26223A) else Panel, RoundedCornerShape(15.dp))
            .cinoraGlow(if (focused) GlowCyan else GlowViolet)
            .border(''',1)
s=s.replace('''.background(Panel, RoundedCornerShape(22.dp))
            .border(if (focused) 3.dp''','''.background(Panel, RoundedCornerShape(22.dp))
            .cinoraGlow(if (focused) GlowCyan else GlowViolet)
            .border(if (focused) 3.dp''',1)
old='''                TextButton(
                    onClick = { onSelect(item) },
                    modifier = Modifier.scale(navScale).onFocusChanged { focused = it.isFocused }
                        .background(
                            if (highlighted) Color(0xFF29243D) else Color.Transparent,
                            RoundedCornerShape(11.dp)
                        )
                        .border(
                            width = if (focused) 2.dp else 1.dp,
                            color = if (focused) Color(0xFFC7B6FF) else if (active) Color(0x665F45A8) else Color.Transparent,
                            shape = RoundedCornerShape(11.dp)
                        ),
                    colors = ButtonDefaults.textButtonColors(contentColor = if (highlighted) Color.White else TextMuted),
                    contentPadding = PaddingValues(horizontal = if (LocalConfiguration.current.screenWidthDp < 600) 8.dp else 12.dp, vertical = 7.dp)
                ) {
                    Text(item.label, fontSize = if (LocalConfiguration.current.screenWidthDp < 600) 11.sp else 13.sp, fontWeight = if (highlighted) FontWeight.Bold else FontWeight.Medium)
                }'''
new='''                androidx.compose.material3.FilledTonalButton(
                    onClick = { onSelect(item) },
                    modifier = Modifier.scale(navScale).onFocusChanged { focused = it.isFocused }
                        .border(if (focused) 2.dp else 1.dp,
                            if (focused) Color(0xFFD8CCFF) else if (active) Color(0x887D61D6) else Color(0x332D3040),
                            RoundedCornerShape(18.dp)),
                    shape = RoundedCornerShape(18.dp),
                    colors = ButtonDefaults.filledTonalButtonColors(
                        containerColor = if (active) Color(0xFF493477) else Color(0xFF1B1E2B),
                        contentColor = if (active) Color.White else TextMuted
                    ),
                    contentPadding = PaddingValues(horizontal=if (LocalConfiguration.current.screenWidthDp<600) 9.dp else 13.dp,vertical=7.dp)
                ) {
                    Text(item.label,fontSize=if (LocalConfiguration.current.screenWidthDp<600) 11.sp else 13.sp,
                        fontWeight=if (highlighted) FontWeight.Bold else FontWeight.Medium)
                }'''
if old in s: s=s.replace(old,new,1)
elif "FilledTonalButton(" not in s: raise SystemExit("Nav button anchor missing")
(r/f).write_text(s)

# Improve Google error reporting: parse the returned Intent even on RESULT_CANCELED.
f="app/src/main/java/ru/lumen/tv/MainActivity.kt"; s=(r/f).read_text()
if "import com.google.android.gms.auth.api.signin.GoogleSignInStatusCodes" not in s:
 s=s.replace("import com.google.android.gms.common.api.ApiException\n","import com.google.android.gms.common.api.ApiException\nimport com.google.android.gms.auth.api.signin.GoogleSignInStatusCodes\n",1)
old='''        if (result.resultCode != android.app.Activity.RESULT_OK) {
            authLoading = false
            authMessage = "Вход через Google отменён. Попробуйте ещё раз."
            return@registerForActivityResult
        }
        try {
            val account = GoogleSignIn.getSignedInAccountFromIntent(result.data).getResult(ApiException::class.java)'''
new='''        try {
            val accountTask = GoogleSignIn.getSignedInAccountFromIntent(result.data)
            val account = accountTask.getResult(ApiException::class.java)'''
if old in s: s=s.replace(old,new,1)
elif "val accountTask = GoogleSignIn.getSignedInAccountFromIntent" not in s: raise SystemExit("Google result handler anchor missing")
s=s.replace('''            authMessage = "Ошибка Google Sign-In (${e.statusCode}). Проверьте SHA-1 и OAuth."''','''            val status = GoogleSignInStatusCodes.getStatusCodeString(e.statusCode)
            authMessage = "Google Sign-In: ${e.statusCode} ($status). Проверьте SHA-1 и OAuth в Firebase."''',1)
(r/f).write_text(s)

# App version.
f="app/build.gradle.kts"; s=(r/f).read_text()
if 'versionName = "2.1.0"' not in s:
 old='''        versionCode = 14
        versionName = "2.0.9"'''
 if s.count(old)!=1: raise SystemExit("Version bump anchor missing")
 s=s.replace(old,'''        versionCode = 15
        versionName = "2.1.0"''',1)
(r/f).write_text(s)
print("CINORA 2.1.0 patches applied.")
