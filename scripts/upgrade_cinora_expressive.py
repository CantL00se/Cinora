from pathlib import Path
import sys

root = Path(sys.argv[1])

def read(rel):
    p = root / rel
    if not p.exists():
        raise SystemExit("Missing " + rel)
    return p.read_text(encoding="utf-8")

def write(rel, value):
    (root / rel).write_text(value, encoding="utf-8")

def replace(source, old, new, label):
    n = source.count(old)
    if n == 0 and new in source:
        return source
    if n != 1:
        raise SystemExit(label + ": expected one anchor, found " + str(n))
    return source.replace(old, new, 1)

# Google Credential Manager -> Firebase Auth.
p = "app/src/main/java/ru/lumen/tv/MainActivity.kt"
s = read(p)
for line in [
    "import com.google.android.gms.auth.api.signin.GoogleSignIn\n",
    "import com.google.android.gms.auth.api.signin.GoogleSignInOptions\n",
    "import com.google.android.gms.common.api.ApiException\n",
]:
    s = s.replace(line, "")
s = s.replace("import androidx.compose.runtime.setValue\n", """import androidx.compose.runtime.setValue
import androidx.credentials.ClearCredentialStateRequest
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialException
import com.google.android.libraries.identity.googleid.GetGoogleIdOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch
""")
old = '''    private val googleSignInLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode != android.app.Activity.RESULT_OK) {
            authLoading = false
            authMessage = "Вход через Google отменён. Попробуйте ещё раз."
            return@registerForActivityResult
        }
        try {
            val account = GoogleSignIn.getSignedInAccountFromIntent(result.data).getResult(ApiException::class.java)
            val idToken = account.idToken
            if (idToken.isNullOrBlank()) {
                authLoading = false
                authMessage = "Google не вернул токен. Проверьте Web OAuth-клиент Firebase."
                return@registerForActivityResult
            }
            val credential = GoogleAuthProvider.getCredential(idToken, null)
            firebaseAuth.signInWithCredential(credential).addOnCompleteListener(this) { task ->
                authLoading = false
                if (task.isSuccessful) {
                    googleUser = firebaseAuth.currentUser?.let { GoogleUser(it.displayName, it.email) }
                    authMessage = if (googleUser != null) "Вход выполнен." else "Вход выполнен, профиль не загрузился."
                } else {
                    authMessage = task.exception?.localizedMessage ?: "Не удалось войти через Google."
                }
            }
        } catch (e: ApiException) {
            authLoading = false
            authMessage = "Ошибка Google Sign-In (\${e.statusCode}). Проверьте SHA-1 и OAuth."
        } catch (e: Exception) {
            authLoading = false
            authMessage = e.localizedMessage ?: "Не удалось выполнить вход."
        }
    }

    private fun startGoogleSignIn() {
        authMessage = null
        authLoading = true
        try {
            val options = GoogleSignInOptions.Builder(GoogleSignInOptions.DEFAULT_SIGN_IN)
                .requestIdToken(getString(R.string.default_web_client_id))
                .requestEmail()
                .build()
            googleSignInLauncher.launch(GoogleSignIn.getClient(this, options).signInIntent)
        } catch (e: Exception) {
            authLoading = false
            authMessage = e.localizedMessage ?: "Не удалось открыть вход Google."
        }
    }

    private fun signOutGoogle() {
        firebaseAuth.signOut()
        GoogleSignIn.getClient(this, GoogleSignInOptions.DEFAULT_SIGN_IN).signOut()
        googleUser = null
        authMessage = "Вы вышли из аккаунта."
    }
'''
new = '''    private val credentialManager: CredentialManager by lazy { CredentialManager.create(applicationContext) }

    private fun startGoogleSignIn() {
        if (authLoading) return
        authMessage = null
        authLoading = true
        lifecycleScope.launch {
            try {
                val webClientId = getString(R.string.default_web_client_id)
                if (webClientId.isBlank()) {
                    authLoading = false
                    authMessage = "Не найден Web OAuth Client ID. Обновите google-services.json из Firebase."
                    return@launch
                }
                val option = GetGoogleIdOption.Builder()
                    .setServerClientId(webClientId)
                    .setFilterByAuthorizedAccounts(false)
                    .setAutoSelectEnabled(false)
                    .build()
                val request = GetCredentialRequest.Builder().addCredentialOption(option).build()
                val result = credentialManager.getCredential(this@MainActivity, request)
                val credential = result.credential
                if (credential !is CustomCredential || credential.type != GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL) {
                    authLoading = false
                    authMessage = "Google вернул неподдерживаемые учётные данные. Повторите вход."
                    return@launch
                }
                val token = GoogleIdTokenCredential.createFrom(credential.data).idToken
                if (token.isBlank()) {
                    authLoading = false
                    authMessage = "Google не выдал ID token. Проверьте Android OAuth и SHA-1 в Firebase."
                    return@launch
                }
                firebaseAuth.signInWithCredential(GoogleAuthProvider.getCredential(token, null))
                    .addOnCompleteListener(this@MainActivity) { task ->
                        authLoading = false
                        if (task.isSuccessful) {
                            googleUser = firebaseAuth.currentUser?.let { GoogleUser(it.displayName, it.email) }
                            authMessage = if (googleUser != null) "Вход выполнен." else "Вход выполнен, профиль не загрузился."
                        } else {
                            authMessage = "Firebase Auth: " + (task.exception?.localizedMessage ?: "не удалось подтвердить Google-аккаунт.")
                        }
                    }
            } catch (e: GetCredentialException) {
                authLoading = false
                authMessage = when (e) {
                    is androidx.credentials.exceptions.GetCredentialCancellationException -> "Вход отменён. Выберите аккаунт Google и повторите попытку."
                    is androidx.credentials.exceptions.NoCredentialException -> "На устройстве не найден доступный Google-аккаунт. Проверьте аккаунт в Android."
                    else -> "Credential Manager: " + (e.localizedMessage ?: e.javaClass.simpleName) + ". Проверьте Google Play Services и OAuth."
                }
            } catch (e: Exception) {
                authLoading = false
                authMessage = e.localizedMessage ?: "Не удалось выполнить вход через Google."
            }
        }
    }

    private fun signOutGoogle() {
        firebaseAuth.signOut()
        googleUser = null
        authMessage = "Вы вышли из аккаунта."
        lifecycleScope.launch {
            runCatching { credentialManager.clearCredentialState(ClearCredentialStateRequest()) }
        }
    }
'''
s = replace(s, old, new, "Google Credential Manager")
if "GoogleSignIn." in s or "GoogleSignInOptions" in s:
    raise SystemExit("Old Google Sign-In API still present")
write(p, s)

# Room history table, migration v1 -> v2 and entity mapping.
p = "app/src/main/java/ru/lumen/tv/data/AppDatabase.kt"
s = read(p)
s = s.replace("import androidx.room.RoomDatabase\n", "import androidx.room.RoomDatabase\nimport androidx.room.migration.Migration\nimport androidx.sqlite.db.SupportSQLiteDatabase\n")
anchor = '''@Dao
interface AppDao {
'''
entity = '''@Entity(tableName = "watch_history")
data class WatchHistoryEntity(
    @PrimaryKey val id: String,
    val title: String,
    val mediaType: String,
    val posterPath: String?,
    val sourceUri: String,
    val positionMs: Long,
    val durationMs: Long,
    val updatedAt: Long,
    val playCount: Int
)

'''
s = replace(s, anchor, entity + anchor, "Watch history entity")
anchor = '''    @Query("DELETE FROM playback_progress")
    suspend fun clearProgress()

'''
addition = '''    @Query("SELECT * FROM watch_history ORDER BY updatedAt DESC LIMIT 200")
    fun observeWatchHistory(): Flow<List<WatchHistoryEntity>>

    @Query("SELECT * FROM watch_history WHERE id = :id LIMIT 1")
    suspend fun findWatchHistory(id: String): WatchHistoryEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun saveWatchHistory(item: WatchHistoryEntity)

    @Query("DELETE FROM watch_history WHERE id = :id")
    suspend fun removeWatchHistory(id: String)

    @Query("DELETE FROM watch_history")
    suspend fun clearWatchHistory()

'''
s = replace(s, anchor, anchor + addition, "Watch history DAO")
s = replace(s,
'''    entities = [SavedItemEntity::class, ProgressEntity::class, LocalMediaEntity::class],
    version = 1,
''',
'''    entities = [SavedItemEntity::class, ProgressEntity::class, LocalMediaEntity::class, WatchHistoryEntity::class],
    version = 2,
''', "Room schema version")
old = '''    companion object {
        @Volatile private var instance: AppDatabase? = null
        fun get(context: Context): AppDatabase = instance ?: synchronized(this) {
            instance ?: Room.databaseBuilder(
                context.applicationContext,
                AppDatabase::class.java,
                "lumen_tv.db"
            ).build().also { instance = it }
        }
    }
'''
new = '''    companion object {
        private val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(database: SupportSQLiteDatabase) {
                database.execSQL(
                    """CREATE TABLE IF NOT EXISTS watch_history (
                        id TEXT NOT NULL PRIMARY KEY,
                        title TEXT NOT NULL,
                        mediaType TEXT NOT NULL,
                        posterPath TEXT,
                        sourceUri TEXT NOT NULL,
                        positionMs INTEGER NOT NULL,
                        durationMs INTEGER NOT NULL,
                        updatedAt INTEGER NOT NULL,
                        playCount INTEGER NOT NULL
                    )""".trimIndent()
                )
            }
        }
        @Volatile private var instance: AppDatabase? = null
        fun get(context: Context): AppDatabase = instance ?: synchronized(this) {
            instance ?: Room.databaseBuilder(
                context.applicationContext,
                AppDatabase::class.java,
                "lumen_tv.db"
            ).addMigrations(MIGRATION_1_2).build().also { instance = it }
        }
    }
'''
s = replace(s, old, new, "Room migration")
anchor = '''fun ProgressEntity.toCatalogItem() = CatalogItem(
    id = id,
    mediaType = mediaType,
    title = title,
    posterPath = posterPath,
    sourceUri = sourceUri
)
'''
s = replace(s, anchor, anchor + '''
fun WatchHistoryEntity.toCatalogItem() = CatalogItem(
    id = id,
    mediaType = mediaType,
    title = title,
    posterPath = posterPath,
    sourceUri = sourceUri
)
''', "History CatalogItem mapping")
write(p, s)

# Preserve watch history independently from the resumable progress list.
p = "app/src/main/java/ru/lumen/tv/data/AppRepository.kt"
s = read(p)
old = '''    suspend fun saveProgress(item: CatalogItem, uri: String, positionMs: Long, durationMs: Long) {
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
    }
'''
new = '''    suspend fun markWatchStarted(item: CatalogItem, uri: String) {
        val previous = dao.findWatchHistory(item.id)
        dao.saveWatchHistory(
            WatchHistoryEntity(
                id = item.id, title = item.title, mediaType = item.mediaType,
                posterPath = item.posterPath, sourceUri = uri,
                positionMs = if (previous != null && previous.durationMs > 0L && previous.positionMs >= previous.durationMs - 20_000L) 0L else previous?.positionMs ?: 0L,
                durationMs = previous?.durationMs ?: 0L,
                updatedAt = System.currentTimeMillis(),
                playCount = (previous?.playCount ?: 0) + 1
            )
        )
    }

    suspend fun saveProgress(item: CatalogItem, uri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        val safePosition = positionMs.coerceAtMost(durationMs)
        val now = System.currentTimeMillis()
        val previous = dao.findWatchHistory(item.id)
        dao.saveWatchHistory(
            WatchHistoryEntity(
                id = item.id, title = item.title, mediaType = item.mediaType,
                posterPath = item.posterPath, sourceUri = uri,
                positionMs = safePosition, durationMs = durationMs,
                updatedAt = now, playCount = (previous?.playCount ?: 1).coerceAtLeast(1)
            )
        )
        if (safePosition >= durationMs - 20_000L) dao.removeProgress(item.id)
        else dao.saveProgress(
            ProgressEntity(
                id = item.id, title = item.title, mediaType = item.mediaType,
                posterPath = item.posterPath, sourceUri = uri,
                positionMs = safePosition, durationMs = durationMs, updatedAt = now
            )
        )
    }
'''
s = replace(s, old, new, "Progress and watch history persistence")
write(p, s)

# Serialize writes instead of cancelling the previous checkpoint.
p = "app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"
s = read(p)
s = s.replace("import kotlinx.coroutines.launch\n", "import kotlinx.coroutines.launch\nimport kotlinx.coroutines.sync.Mutex\nimport kotlinx.coroutines.sync.withLock\n")
s = s.replace("import ru.lumen.tv.data.ProgressEntity\n", "import ru.lumen.tv.data.ProgressEntity\nimport ru.lumen.tv.data.WatchHistoryEntity\n")
s = s.replace("    val progress: List<ProgressEntity> = emptyList(),\n", "    val progress: List<ProgressEntity> = emptyList(),\n    val watchHistory: List<WatchHistoryEntity> = emptyList(),\n")
s = s.replace("    private var progressSaveJob: Job? = null\n", "    private val progressWriteMutex = Mutex()\n")
anchor = '''        viewModelScope.launch {
            repository.dao.observeProgress().collectLatest { rows ->
                _state.update { it.copy(progress = rows) }
            }
        }
'''
s = replace(s, anchor, anchor + '''        viewModelScope.launch {
            repository.dao.observeWatchHistory().collectLatest { rows ->
                _state.update { it.copy(watchHistory = rows) }
            }
        }
''', "Watch history collector")
old = '''    fun saveProgress(item: CatalogItem, sourceUri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        progressSaveJob?.cancel()
        progressSaveJob = viewModelScope.launch(Dispatchers.IO) {
            repository.saveProgress(item, sourceUri, positionMs, durationMs)
        }
    }
'''
new = '''    fun recordWatchStarted(item: CatalogItem, sourceUri: String) {
        viewModelScope.launch(Dispatchers.IO) {
            progressWriteMutex.withLock { repository.markWatchStarted(item, sourceUri) }
        }
    }

    fun saveProgress(item: CatalogItem, sourceUri: String, positionMs: Long, durationMs: Long) {
        if (durationMs <= 0L || positionMs < 0L) return
        viewModelScope.launch(Dispatchers.IO) {
            progressWriteMutex.withLock { repository.saveProgress(item, sourceUri, positionMs, durationMs) }
        }
    }
'''
s = replace(s, old, new, "Serialized progress checkpoints")
anchor = '''    fun clearSearchHistory() { viewModelScope.launch { repository.settings.clearSearchHistory() } }
    fun clearProgress() { viewModelScope.launch { repository.dao.clearProgress() } }
'''
s = replace(s, anchor, anchor + '''    fun clearWatchHistory() { viewModelScope.launch(Dispatchers.IO) { repository.dao.clearWatchHistory() } }
    fun removeWatchHistory(id: String) { viewModelScope.launch(Dispatchers.IO) { repository.dao.removeWatchHistory(id) } }
''', "Watch history cleanup")
write(p, s)

# Material 3 Expressive theme, colorful glowing navigation and Watch History screen.
p = "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
s = read(p)
s = s.replace("import androidx.compose.material3.MaterialTheme\n", """import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MaterialExpressiveTheme
import androidx.compose.material3.MotionScheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.FilledTonalButton
""")
s = s.replace("import androidx.compose.ui.draw.scale\n", "import androidx.compose.ui.draw.scale\nimport androidx.compose.ui.draw.shadow\n")
s = s.replace("import ru.lumen.tv.data.ProgressEntity\n", "import ru.lumen.tv.data.ProgressEntity\nimport ru.lumen.tv.data.WatchHistoryEntity\n")
s = replace(s,
'''    LIBRARY("Медиатека"), FAVORITES("Избранное"), SEARCH("Поиск"), SETTINGS("Настройки")
''',
'''    LIBRARY("Медиатека"), FAVORITES("Избранное"), HISTORY("История"), SEARCH("Поиск"), SETTINGS("Настройки")
''', "History section")
s = replace(s, '''            if (activePlayback != null) {
                PlayerScreen(
''', '''            if (activePlayback != null) {
                LaunchedEffect(activePlayback.item.id, activePlayback.sourceUri) {
                    viewModel.recordWatchStarted(activePlayback.item, activePlayback.sourceUri)
                }
                PlayerScreen(
''', "Record history when player opens")
s = replace(s, '''                            Section.FAVORITES -> SavedPage(
''', '''                            Section.HISTORY -> HistoryPage(
                                history = state.watchHistory,
                                onOpen = { entry ->
                                    val item = entry.toCatalogItem()
                                    val canResume = entry.positionMs > 0L && entry.durationMs > 0L && entry.positionMs < entry.durationMs - 20_000L
                                    val request = PlaybackRequest(item, entry.sourceUri, if (canResume) entry.positionMs else 0L)
                                    if (canResume) resumePrompt = request else playback = request
                                },
                                onRemove = viewModel::removeWatchHistory,
                                onClear = viewModel::clearWatchHistory
                            )
                            Section.FAVORITES -> SavedPage(
''', "History route")
s = replace(s, '''                                onClearHistory = viewModel::clearSearchHistory,
                                googleUser = googleUser,
''', '''                                onClearHistory = viewModel::clearSearchHistory,
                                onClearWatchHistory = viewModel::clearWatchHistory,
                                googleUser = googleUser,
''', "History Settings binding")
s = replace(s, '''    onClearProgress: () -> Unit,
    onClearHistory: () -> Unit,
    googleUser: GoogleUser?,
''', '''    onClearProgress: () -> Unit,
    onClearHistory: () -> Unit,
    onClearWatchHistory: () -> Unit,
    googleUser: GoogleUser?,
''', "History settings parameter")
s = replace(s, '''                SettingsAction("История поиска", "Удалить недавние поисковые запросы", "Очистить", onClearHistory)
''', '''                SettingsAction("История поиска", "Удалить недавние поисковые запросы", "Очистить", onClearHistory)
                SettingsDivider()
                SettingsAction("История просмотра", "Удалить просмотренные видео и серии", "Очистить", onClearWatchHistory)
''', "History settings action")

old = '''    MaterialTheme(
        colorScheme = darkColorScheme(
            primary = Accent,
            onPrimary = Color.White,
            secondary = Color(0xFF58D9F5),
            background = Background,
            surface = Panel,
            onSurface = TextMain
        )
    ) {
'''
new = '''    MaterialExpressiveTheme(
        colorScheme = darkColorScheme(
            primary = Color(0xFFB9A1FF), onPrimary = Color(0xFF25104D),
            primaryContainer = Color(0xFF4D2B8D), onPrimaryContainer = Color(0xFFF1E9FF),
            secondary = Color(0xFF69DDE7), onSecondary = Color(0xFF00363B),
            secondaryContainer = Color(0xFF16494E), onSecondaryContainer = Color(0xFFB3F4F7),
            tertiary = Color(0xFFFFB77A), onTertiary = Color(0xFF482900),
            tertiaryContainer = Color(0xFF684018), onTertiaryContainer = Color(0xFFFFDDBF),
            background = Background, onBackground = TextMain, surface = Panel, onSurface = TextMain,
            surfaceVariant = PanelLight, onSurfaceVariant = TextMuted,
            outline = Color(0xFF79718F), outlineVariant = Color(0xFF37334A)
        ),
        motionScheme = MotionScheme.expressive(),
        shapes = Shapes(
            small = RoundedCornerShape(14.dp), medium = RoundedCornerShape(21.dp),
            large = RoundedCornerShape(28.dp), extraLarge = RoundedCornerShape(36.dp)
        )
    ) {
'''
s = replace(s, old, new, "Material 3 Expressive theme")

old = '''                TextButton(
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
'''
new = '''                FilledTonalButton(
                    onClick = { onSelect(item) },
                    modifier = Modifier.scale(navScale).shadow(
                        elevation = if (highlighted) 11.dp else 1.dp,
                        shape = RoundedCornerShape(30.dp), clip = false,
                        ambientColor = Color(0xFF916DFF).copy(alpha = if (highlighted) 0.32f else 0.07f),
                        spotColor = Color(0xFF916DFF).copy(alpha = if (highlighted) 0.26f else 0.05f)
                    ).onFocusChanged { focused = it.isFocused },
                    shape = RoundedCornerShape(30.dp),
                    colors = ButtonDefaults.filledTonalButtonColors(
                        containerColor = if (active) Color(0xFF50348A) else Color(0xFF1E2030),
                        contentColor = if (highlighted) Color.White else Color(0xFFB8B8C9)
                    ),
                    contentPadding = PaddingValues(horizontal = if (LocalConfiguration.current.screenWidthDp < 600) 10.dp else 14.dp, vertical = 8.dp)
                ) {
'''
s = replace(s, old, new, "Expressive glowing navigation")

historyPage = '''
@Composable
private fun HistoryPage(
    history: List<WatchHistoryEntity>,
    onOpen: (WatchHistoryEntity) -> Unit,
    onRemove: (String) -> Unit,
    onClear: () -> Unit
) {
    Column(Modifier.fillMaxSize().padding(horizontal = responsivePagePadding(), vertical = 18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Column {
                Text("История просмотра", color = TextMain, fontSize = 27.sp, fontWeight = FontWeight.Bold)
                Text("Фильмы, сериалы и последние позиции", color = TextMuted, fontSize = 12.sp)
            }
            if (history.isNotEmpty()) OutlinedButton(onClick = onClear, shape = RoundedCornerShape(28.dp)) { Text("Очистить") }
        }
        if (history.isEmpty()) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text("Начните просмотр — история появится автоматически.", color = TextMuted)
            }
        } else {
            LazyColumn(Modifier.weight(1f).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp), contentPadding = PaddingValues(bottom = 20.dp)) {
                items(history, key = { it.id }) { entry ->
                    val fraction = if (entry.durationMs > 0L) (entry.positionMs.toFloat() / entry.durationMs).coerceIn(0f, 1f) else 0f
                    Card(
                        onClick = { onOpen(entry) },
                        modifier = Modifier.fillMaxWidth().shadow(9.dp, RoundedCornerShape(22.dp), clip = false, ambientColor = Color(0xFF7956D8).copy(alpha = 0.12f), spotColor = Color(0xFF7956D8).copy(alpha = 0.10f)),
                        shape = RoundedCornerShape(22.dp),
                        colors = CardDefaults.cardColors(containerColor = Color(0xFF171927))
                    ) {
                        Row(Modifier.fillMaxWidth().padding(11.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                            AsyncImage(
                                model = optimizedImageRequest(entry.posterPath?.let { "https://image.tmdb.org/t/p/w185" + it }, 112, 168),
                                contentDescription = entry.title,
                                modifier = Modifier.size(56.dp, 84.dp).background(PanelLight, RoundedCornerShape(12.dp)),
                                contentScale = ContentScale.Crop
                            )
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                Text(entry.title, color = TextMain, fontWeight = FontWeight.SemiBold, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                Text(if (entry.mediaType == "tv") "Сериал" else "Фильм / видео", color = Color(0xFFBBA6FF), fontSize = 11.sp)
                                if (entry.durationMs > 0L) {
                                    LinearProgressIndicator(progress = { fraction }, modifier = Modifier.fillMaxWidth().height(4.dp), color = Color(0xFF9B79FF), trackColor = Color(0xFF353348))
                                    Text(formatTime(entry.positionMs) + " / " + formatTime(entry.durationMs) + " · " + entry.playCount + " запусков", color = TextMuted, fontSize = 10.sp)
                                } else Text("Открывали " + entry.playCount + " раз", color = TextMuted, fontSize = 11.sp)
                            }
                            OutlinedButton(onClick = { onRemove(entry.id) }, shape = RoundedCornerShape(24.dp), contentPadding = PaddingValues(horizontal = 9.dp, vertical = 6.dp)) {
                                Text("Убрать", fontSize = 11.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

'''
s = replace(s, '''@Composable
private fun SavedPage(
''', historyPage + '''@Composable
private fun SavedPage(
''', "History screen")
s = s.replace(
'''    Column(modifier.background(Brush.linearGradient(listOf(Color(0xFF191B29), Color(0xFF11131D))), RoundedCornerShape(19.dp))
        .border(1.dp, Color(0xFF2B2D40), RoundedCornerShape(19.dp)).padding(20.dp),
''',
'''    Column(modifier.shadow(16.dp, RoundedCornerShape(24.dp), clip = false, ambientColor = Color(0xFF7657D7).copy(alpha = 0.16f), spotColor = Color(0xFF7657D7).copy(alpha = 0.12f))
        .background(Brush.linearGradient(listOf(Color(0xFF201D35), Color(0xFF11131D))), RoundedCornerShape(24.dp))
        .border(1.dp, Color(0xFF40345E), RoundedCornerShape(24.dp)).padding(20.dp),
''', 1)
s = s.replace('Text("Версия 2.1.0 · Android / Android TV"', 'Text("Версия 2.2.0 · Android / Android TV"', 1)
s = s.replace('Text("2.1.0", color = Color(0xFFD3C7FF)', 'Text("2.2.0", color = Color(0xFFD3C7FF)', 1)
for needle, label in [
    ("Section.HISTORY -> HistoryPage(", "History route"),
    ("history = state.watchHistory", "History binding"),
    ("MaterialExpressiveTheme(", "Expressive theme"),
]:
    if needle not in s:
        raise SystemExit(label + " validation failed")
write(p, s)

# Dependencies and version.
p = "app/build.gradle.kts"
s = read(p)
s = replace(s, '    implementation("androidx.compose.material3:material3")',
'''    implementation("androidx.compose.material3:material3:1.5.0-beta02")''', "Material3 Expressive dependency")
s = s.replace('    implementation("com.google.android.gms:play-services-auth:21.3.0")\n', '''    implementation("androidx.credentials:credentials:1.6.0")
    implementation("androidx.credentials:credentials-play-services-auth:1.6.0")
    implementation("com.google.android.libraries.identity.googleid:googleid:1.1.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.11.0")
''', 1)
s = replace(s, '        versionCode = 15\n        versionName = "2.1.0"', '        versionCode = 16\n        versionName = "2.2.0"', "Version bump")
write(p, s)

print("CINORA 2.2.0 Expressive design, Credential Manager, Room history and progress checkpoints applied.")
