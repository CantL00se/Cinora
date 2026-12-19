#!/usr/bin/env python3
"""Route Android catalog requests through the configured CINORA Worker."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
repo = root / "app/src/main/java/ru/lumen/tv/data/AppRepository.kt"
text = repo.read_text(encoding="utf-8")

text = text.replace("import ru.lumen.tv.BuildConfig\n", "")
text = text.replace("import okhttp3.Interceptor\n", "")

pattern = re.compile(r"""    private val api: TmdbApi by lazy \{
.*?
    \}

    private fun requireTmdbToken\(\) \{
.*?
    \}
""", re.S)
replacement = """    private val api: TmdbApi by lazy {
        val client = OkHttpClient.Builder()
            .addInterceptor { chain ->
                val request = chain.request().newBuilder()
                    .header("accept", "application/json")
                    .build()
                chain.proceed(request)
            }
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(25, TimeUnit.SECONDS)
            .callTimeout(30, TimeUnit.SECONDS)
            .build()
        Retrofit.Builder()
            .baseUrl("https://cinora.mkrasnov625.workers.dev/api/v1/tmdb/")
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(TmdbApi::class.java)
    }
"""
text, count = pattern.subn(replacement, text, count=1)
if count != 1:
    raise SystemExit("Could not locate the TMDB client/token block in AppRepository.kt")

text = text.replace("        requireTmdbToken()\n", "")
if "requireTmdbToken" in text or "BuildConfig.TMDB_ACCESS_TOKEN" in text:
    raise SystemExit("Local TMDB token dependency remains after patch")

repo.write_text(text, encoding="utf-8")
print("Android catalog now uses the CINORA Worker TMDB proxy.")
