from pathlib import Path
import sys

root = Path(sys.argv[1])

def patch(path, old, new, label):
    p = root / path
    text = p.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"{label}: expected one source anchor in {path}, found {text.count(old)}")
    p.write_text(text.replace(old, new, 1))

patch("build.gradle.kts",
'''    id("org.jetbrains.kotlin.plugin.compose") version "2.3.21" apply false
''',
'''    id("org.jetbrains.kotlin.plugin.compose") version "2.3.21" apply false
    id("com.google.gms.google-services") version "4.4.2" apply false
''', "Google Services plugin")

patch("app/build.gradle.kts",
'''    id("org.jetbrains.kotlin.plugin.compose")
}''',
'''    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.gms.google-services")
}''', "App Google Services plugin")
def patch_app_version():
    path = root / "app/build.gradle.kts"
    source = path.read_text()
    target = '''        versionCode = 14
        versionName = "2.0.9"'''
    if source.count(target) == 1:
        return
    candidates = [
        '''        versionCode = 12
        versionName = "2.0.7"''',
        '''        versionCode = 13
        versionName = "2.0.8"''',
    ]
    matches = [candidate for candidate in candidates if source.count(candidate) == 1]
    if len(matches) != 1:
        raise SystemExit(
            "App version: expected exactly one supported source version "
            "(2.0.7 or 2.0.8), or the target 2.0.9; "
            f"found {[source.count(candidate) for candidate in candidates]}"
        )
    path.write_text(source.replace(matches[0], target, 1))

patch_app_version()
patch("app/build.gradle.kts",
'''    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")
''',
'''    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")

    implementation(platform("com.google.firebase:firebase-bom:33.7.0"))
    implementation("com.google.firebase:firebase-auth")
    implementation("com.google.android.gms:play-services-auth:21.3.0")
''', "Firebase dependencies")

patch("app/src/main/java/ru/lumen/tv/MainActivity.kt",
'''import androidx.activity.compose.setContent
''',
'''import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.google.android.gms.auth.api.signin.GoogleSignIn
import com.google.android.gms.auth.api.signin.GoogleSignInOptions
import com.google.android.gms.common.api.ApiException
import com.google.firebase.auth.GoogleAuthProvider
import com.google.firebase.auth.FirebaseAuth
''', "MainActivity imports")
patch("app/src/main/java/ru/lumen/tv/MainActivity.kt",
'''import ru.lumen.tv.ui.LumenApp
''',
'''import ru.lumen.tv.ui.LumenApp
import ru.lumen.tv.ui.GoogleUser
''', "GoogleUser import")
patch("app/src/main/java/ru/lumen/tv/MainActivity.kt",
'''class MainActivity : ComponentActivity() {
    private val viewModel: AppViewModel by viewModels()
''',
'''class MainActivity : ComponentActivity() {
    private val viewModel: AppViewModel by viewModels()
    private lateinit var firebaseAuth: FirebaseAuth
    private var googleUser by mutableStateOf<GoogleUser?>(null)
    private var authMessage by mutableStateOf<String?>(null)
    private var authLoading by mutableStateOf(false)

    private val googleSignInLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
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
            authMessage = "Ошибка Google Sign-In (${e.statusCode}). Проверьте SHA-1 и OAuth."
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
''', "MainActivity Google auth implementation")
patch("app/src/main/java/ru/lumen/tv/MainActivity.kt",
'''    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            LumenApp(
                viewModel = viewModel,
                onPickLocalVideo = { pickVideo.launch(arrayOf("video/*")) }
            )
        }
    }
''',
'''    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        firebaseAuth = FirebaseAuth.getInstance()
        googleUser = firebaseAuth.currentUser?.let { GoogleUser(it.displayName, it.email) }
        setContent {
            LumenApp(
                viewModel = viewModel,
                onPickLocalVideo = { pickVideo.launch(arrayOf("video/*")) },
                googleUser = googleUser,
                authMessage = authMessage,
                authLoading = authLoading,
                onGoogleSignIn = ::startGoogleSignIn,
                onGoogleSignOut = ::signOutGoogle
            )
        }
    }
''', "MainActivity Compose bindings")

patch("app/src/main/java/ru/lumen/tv/ui/AppUi.kt",
'''@Composable
fun LumenApp(viewModel: AppViewModel, onPickLocalVideo: () -> Unit) {
''',
'''data class GoogleUser(val displayName: String?, val email: String?)

@Composable
fun LumenApp(
    viewModel: AppViewModel,
    onPickLocalVideo: () -> Unit,
    googleUser: GoogleUser?,
    authMessage: String?,
    authLoading: Boolean,
    onGoogleSignIn: () -> Unit,
    onGoogleSignOut: () -> Unit
) {
''', "LumenApp signature")
patch("app/src/main/java/ru/lumen/tv/ui/AppUi.kt",
'''                            Section.SETTINGS -> SettingsPage(
                                state = state,
                                onQuality = viewModel::setQuality,
                                onAudio = viewModel::setAudioLanguage,
                                onSubtitles = viewModel::setSubtitleLanguage,
                                onClearProgress = viewModel::clearProgress,
                                onClearHistory = viewModel::clearSearchHistory
                            )
''',
'''                            Section.SETTINGS -> SettingsPage(
                                state = state,
                                onQuality = viewModel::setQuality,
                                onAudio = viewModel::setAudioLanguage,
                                onSubtitles = viewModel::setSubtitleLanguage,
                                onClearProgress = viewModel::clearProgress,
                                onClearHistory = viewModel::clearSearchHistory,
                                googleUser = googleUser,
                                authMessage = authMessage,
                                authLoading = authLoading,
                                onGoogleSignIn = onGoogleSignIn,
                                onGoogleSignOut = onGoogleSignOut
                            )
''', "SettingsPage call")
patch("app/src/main/java/ru/lumen/tv/ui/AppUi.kt",
'''    onClearProgress: () -> Unit,
    onClearHistory: () -> Unit
) {
''',
'''    onClearProgress: () -> Unit,
    onClearHistory: () -> Unit,
    googleUser: GoogleUser?,
    authMessage: String?,
    authLoading: Boolean,
    onGoogleSignIn: () -> Unit,
    onGoogleSignOut: () -> Unit
) {
''', "SettingsPage signature")
patch("app/src/main/java/ru/lumen/tv/ui/AppUi.kt",
'''        SettingsGroup("О ПРИЛОЖЕНИИ", "Информация и источники данных", Modifier.fillMaxWidth()) {
''',
'''        SettingsGroup("АККАУНТ", "Вход в CINORA через Google", Modifier.fillMaxWidth()) {
            if (googleUser == null) {
                Text("Войдите через Google. CINORA не запрашивает и не хранит пароль от аккаунта.", color = TextMuted, fontSize = 12.sp)
                Button(onClick = onGoogleSignIn, enabled = !authLoading) {
                    Text(if (authLoading) "Подключение..." else "Продолжить с Google")
                }
            } else {
                Text(googleUser.displayName?.takeIf { it.isNotBlank() } ?: "Аккаунт Google", color = TextMain, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                Text(googleUser.email.orEmpty(), color = TextMuted, fontSize = 13.sp)
                OutlinedButton(onClick = onGoogleSignOut) { Text("Выйти из аккаунта") }
            }
            if (!authMessage.isNullOrBlank()) {
                Text(authMessage, color = if (googleUser != null) Color(0xFF9FE0B2) else Color(0xFFFFB4AB), fontSize = 12.sp)
            }
        }
        SettingsGroup("О ПРИЛОЖЕНИИ", "Информация и источники данных", Modifier.fillMaxWidth()) {
''', "Account UI")

print("Firebase Google Authentication patch applied.")
