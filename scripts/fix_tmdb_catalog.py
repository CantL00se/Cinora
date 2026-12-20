#!/usr/bin/env python3
"""Route Android catalog requests through the configured CINORA Worker."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
repo = root / "app/src/main/java/ru/lumen/tv/data/AppRepository.kt"
text = repo.read_text(encoding="utf-8")

start = text.find("    private val api: TmdbApi by lazy {")
end = text.find("    suspend fun trending()", start)
if start < 0 or end < 0:
    raise SystemExit("Could not locate the TMDB client block in AppRepository.kt")

replacement = """    private val api: TmdbApi by lazy {
        val client = OkHttpClient.Builder()
            .addInterceptor { chain ->
                val request = chain.request().newBuilder()
                    .header("accept", "application/json")
                    .build()
                val response = chain.proceed(request)
                if (!response.isSuccessful) {
                    val status = response.code
                    val responseBody = runCatching {
                        response.peekBody(2048).string()
                    }.getOrDefault("")
                    response.close()
                    val safeBody = responseBody.replace("\\n", " ").replace("\\r", " ").take(1500)
                    throw IOException("HTTP $status at ${request.url} :: $safeBody")
                }
                response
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
text = text[:start] + replacement + text[end:]
text = text.replace("import ru.lumen.tv.BuildConfig\n", "")
text = text.replace("import java.util.UUID\n", "import java.io.IOException\nimport java.util.UUID\n", 1)
text = text.replace("import okhttp3.Interceptor\n", "")
text = text.replace("        requireTmdbToken()\n", "")
if "requireTmdbToken" in text or "BuildConfig.TMDB_ACCESS_TOKEN" in text:
    raise SystemExit("Local TMDB token dependency remains after patch")
repo.write_text(text, encoding="utf-8")
print("Android catalog now uses the CINORA Worker TMDB proxy.")
