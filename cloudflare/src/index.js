import { SOURCE_REGISTRY, FREE_SOURCES, isAllowedArchiveLicense } from "./source-registry.mjs";

const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
  "x-cinora-worker": "cinora-api-2026-12-20"
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: JSON_HEADERS });
}

function base64url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

function decodeBase64url(value) {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const binary = atob(normalized + "=".repeat((4 - normalized.length % 4) % 4));
  return Uint8Array.from(binary, c => c.charCodeAt(0));
}

function randomBytes(length) {
  const bytes = new Uint8Array(length);
  crypto.getRandomValues(bytes);
  return bytes;
}

async function passwordHash(password, salt = randomBytes(16)) {
  const material = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]
  );
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", hash: "SHA-256", salt, iterations: 100000 }, material, 256
  );
  return `pbkdf2_sha256$100000$${base64url(salt)}$${base64url(new Uint8Array(bits))}`;
}

async function verifyPassword(password, stored) {
  try {
    const [algorithm, rounds, saltText, expected] = stored.split("$");
    if (algorithm !== "pbkdf2_sha256" || rounds !== "100000") return false;
    const actual = await passwordHash(password, decodeBase64url(saltText));
    const actualBytes = decodeBase64url(actual.split("$")[3]);
    const expectedBytes = decodeBase64url(expected);
    if (actualBytes.length !== expectedBytes.length) return false;
    let diff = 0;
    for (let i = 0; i < actualBytes.length; i++) diff |= actualBytes[i] ^ expectedBytes[i];
    return diff === 0;
  } catch {
    return false;
  }
}

async function signToken(userId, secret) {
  const header = base64url(new TextEncoder().encode(JSON.stringify({ alg: "HS256", typ: "JWT" })));
  const now = Math.floor(Date.now() / 1000);
  const payload = base64url(new TextEncoder().encode(JSON.stringify({
    sub: String(userId), iat: now, exp: now + 7 * 24 * 60 * 60
  })));
  const data = `${header}.${payload}`;
  const key = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]
  );
  const signature = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(data));
  return `${data}.${base64url(new Uint8Array(signature))}`;
}

async function readToken(request, secret, db) {
  const auth = request.headers.get("authorization") || "";
  if (!auth.startsWith("Bearer ")) return null;
  try {
    const parts = auth.slice(7).split(".");
    if (parts.length !== 3) return null;
    const [header, payload, signature] = parts;
    if (!header || !payload || !signature) return null;
    const headerData = JSON.parse(new TextDecoder().decode(decodeBase64url(header)));
    if (headerData.alg !== "HS256" || headerData.typ !== "JWT") return null;
    const key = await crypto.subtle.importKey(
      "raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]
    );
    const valid = await crypto.subtle.verify(
      "HMAC", key, decodeBase64url(signature), new TextEncoder().encode(`${header}.${payload}`)
    );
    if (!valid) return null;
    const claims = JSON.parse(new TextDecoder().decode(decodeBase64url(payload)));
    const userId = Number(claims.sub);
    if (!Number.isSafeInteger(userId) || userId < 1 ||
        !Number.isInteger(claims.exp) || claims.exp <= Math.floor(Date.now() / 1000)) return null;
    return await db.prepare("SELECT id, email FROM users WHERE id = ?")
      .bind(userId).first();
  } catch {
    return null;
  }
}

async function tmdb(path, params, credential) {
  const url = new URL(`https://api.themoviedb.org/3${path}`);
  for (const [key, value] of Object.entries(params)) url.searchParams.set(key, String(value));
  const headers = { accept: "application/json" };
  // Accept both TMDB v3 API keys and v4 Read Access Tokens.
  if (/^eyJ[A-Za-z0-9_-]+\./.test(credential)) headers.authorization = `Bearer ${credential}`;
  else url.searchParams.set("api_key", credential);
  const response = await fetch(url, { headers });
  if (!response.ok) {
    const error = new Error("TMDB request failed");
    error.status = response.status;
    throw error;
  }
  return response.json();
}

async function readJsonBody(request, maxBytes = 8192) {
  const contentType = request.headers.get("content-type") || "";
  if (!/^application\\/json(?:\\s*;|\\s*$)/i.test(contentType)) {
    return { error: "Content-Type должен быть application/json", status: 415 };
  }
  const declaredLength = Number(request.headers.get("content-length") || 0);
  if (declaredLength > maxBytes) {
    return { error: "Размер запроса превышает допустимый лимит", status: 413 };
  }
  if (!request.body) return { error: "Пустое тело запроса", status: 400 };
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel();
        return { error: "Размер запроса превышает допустимый лимит", status: 413 };
      }
      chunks.push(value);
    }
  } catch {
    return { error: "Не удалось прочитать запрос", status: 400 };
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  try {
    return { value: JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)) };
  } catch {
    return { error: "Некорректный JSON", status: 400 };
  }
}

async function rateLimitAuth(request, env, action) {
  const ip = request.headers.get("cf-connecting-ip");
  if (!ip || !env.DB || !env.JWT_SECRET || new TextEncoder().encode(env.JWT_SECRET).length < 32) {
    return { allowed: false, unavailable: true };
  }
  const limits = action === "register"
    ? { max: 5, windowSeconds: 3600 }
    : { max: 10, windowSeconds: 900 };
  const keyMaterial = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(env.JWT_SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]
  );
  const digest = await crypto.subtle.sign(
    "HMAC", keyMaterial, new TextEncoder().encode("cinora-auth:" + action + ":" + ip)
  );
  const bucketKey = base64url(new Uint8Array(digest));
  const now = Math.floor(Date.now() / 1000);
  // Keep the table bounded: one row per client/action, with stale buckets pruned.
  await env.DB.prepare("DELETE FROM auth_rate_limits WHERE window_started_at < ?")
    .bind(now - 7 * 24 * 60 * 60).run();
  await env.DB.prepare(
    "INSERT INTO auth_rate_limits (bucket_key, window_started_at, attempts) VALUES (?, ?, 1) " +
    "ON CONFLICT(bucket_key) DO UPDATE SET " +
    "attempts = CASE WHEN window_started_at <= ? THEN 1 ELSE attempts + 1 END, " +
    "window_started_at = CASE WHEN window_started_at <= ? THEN ? ELSE window_started_at END"
  ).bind(bucketKey, now, now - limits.windowSeconds, now - limits.windowSeconds, now).run();
  const bucket = await env.DB.prepare(
    "SELECT attempts, window_started_at FROM auth_rate_limits WHERE bucket_key = ?"
  ).bind(bucketKey).first();
  const allowed = Number(bucket?.attempts || 0) <= limits.max;
  const retryAfter = Math.max(1, Number(bucket?.window_started_at || now) + limits.windowSeconds - now);
  return { allowed, retryAfter };
}

async function handleApi(request, env) {
  const url = new URL(request.url);
  let path;
  try {
    // Normalize percent-encoded segments and trailing slashes before routing.
    path = decodeURIComponent(url.pathname).replace(/\/+$/, "") || "/";
  } catch {
    return json({ detail: "Invalid request path" }, 400);
  }
  if (request.method === "GET" && path === "/api/v1/health") {
    return json({ status: "ok", service: "cinora-api", platform: "cloudflare" });
  }

  if (request.method === "GET" && path === "/api/v1/sources/free") {
    const region = (url.searchParams.get("region") || "DE").trim().toUpperCase();
    if (region !== "DE") return json({ region, sources: [], notice: "Для этого региона каталог пока не настроен." });
    return json({
      region,
      sources: FREE_SOURCES,
      notice: "Это каталоги официальных бесплатных разделов. Наличие конкретного фильма или серии проверяйте на площадке."
    });
  }

  if (request.method === "GET" && path === "/api/v1/sources") {
    return json({
      sources: SOURCE_REGISTRY.map(({ id, name, type, base_url, license_policy, allowed, enabled, playback }) =>
        ({ id, name, type, base_url, license_policy, allowed, enabled, playback }))
    });
  }

  if (request.method === "GET" && path === "/api/v1/commons/search") {
    const query = (url.searchParams.get("q") || "").trim();
    if (!query || query.length > 100) return json({ detail: "Введите название длиной до 100 символов" }, 400);
    const safeQuery = [...query.normalize("NFKC")].filter(character => {
      const code = character.codePointAt(0);
      return (code >= 48 && code <= 57) || (code >= 65 && code <= 90) ||
        (code >= 97 && code <= 122) || (code >= 192 && code <= 591) ||
        (code >= 1024 && code <= 1327) || character === " " ||
        character === "'" || character === "-";
    }).join("").replace(/\s+/g, " ").trim();
    if (!safeQuery) return json({ results: [], source: "wikimedia_commons" });
    const cacheKey = new Request(url.toString(), { method: "GET" });
    const cached = await caches.default.match(cacheKey);
    if (cached) return cached;
    try {
      const apiUrl = new URL("https://commons.wikimedia.org/w/api.php");
      apiUrl.searchParams.set("action", "query");
      apiUrl.searchParams.set("generator", "search");
      apiUrl.searchParams.set("gsrsearch", safeQuery + " filemime:video");
      apiUrl.searchParams.set("gsrnamespace", "6");
      apiUrl.searchParams.set("gsrlimit", "30");
      apiUrl.searchParams.set("prop", "imageinfo");
      apiUrl.searchParams.set("iiprop", "url|extmetadata");
      apiUrl.searchParams.set("format", "json");
      apiUrl.searchParams.set("formatversion", "2");
      const response = await fetch(apiUrl, {
        headers: { accept: "application/json", "user-agent": "CINORA/2.0 (legal media discovery)" }
      });
      if (!response.ok) throw new Error("Commons API failed");
      const data = await response.json();
      const pages = Array.isArray(data.query?.pages) ? data.query.pages : [];
      const results = pages.map(page => {
        const info = Array.isArray(page.imageinfo) ? page.imageinfo[0] : null;
        const mediaUrl = info?.url || "";
        let media;
        try { media = new URL(mediaUrl); } catch { return null; }
        if (media.protocol !== "https:" || media.hostname !== "upload.wikimedia.org" ||
            !media.pathname.startsWith("/wikipedia/commons/") ||
            !/\.(mp4|m4v|webm|ogv)$/i.test(media.pathname)) return null;
        const meta = info.extmetadata || {};
        const licenseUrl = String(meta.LicenseUrl?.value || "");
        if (!isAllowedArchiveLicense(licenseUrl)) return null;
        const title = String(page.title || "").replace(/^File:/, "");
        const description = String(meta.ImageDescription?.value || "")
          .replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim().slice(0, 1000);
        const year = String(meta.DateTimeOriginal?.value || meta.DateTime?.value || "").slice(0, 4);
        return {
          id: "commons:" + String(page.pageid),
          title: title.slice(0, 240),
          description,
          year,
          license_url: licenseUrl,
          source: "wikimedia_commons",
          source_name: "Wikimedia Commons",
          source_url: String(info.descriptionurl || ("https://commons.wikimedia.org/wiki/" + encodeURIComponent(page.title))),
          direct_url: media.href,
          stream_url: media.href,
          playback_type: "direct_file",
          availability: "available"
        };
      }).filter(Boolean).slice(0, 12);
      const result = json({
        results,
        source: "wikimedia_commons",
        notice: "Показаны только видеофайлы с проверяемой лицензией Public Domain или разрешённой Creative Commons."
      });
      await caches.default.put(cacheKey, result.clone());
      return result;
    } catch {
      return json({ detail: "Не удалось выполнить поиск Wikimedia Commons. Попробуйте позже." }, 502);
    }
  }

  if (request.method === "GET" && path === "/api/v1/public-domain/search") {
    const query = (url.searchParams.get("q") || "").trim();
    const genre = (url.searchParams.get("genre") || "").trim().toLowerCase();
    const year = (url.searchParams.get("year") || "").trim();
    const quality = (url.searchParams.get("quality") || "any").trim();
    if (!query || query.length > 100) return json({ detail: "Введите название длиной до 100 символов" }, 400);
    if (genre.length > 60 || (year && (year.length !== 4 || Number(year) < 1880 || Number(year) > 2100)) ||
        !["any", "480", "720", "1080"].includes(quality)) {
      return json({ detail: "Некорректные фильтры поиска" }, 400);
    }

    const cacheKey = new Request(url.toString(), { method: "GET" });
    const cached = await caches.default.match(cacheKey);
    if (cached) return cached;

    try {
      const safeQuery = [...query.normalize("NFKC")].filter(character => {
        const code = character.codePointAt(0);
        return (code >= 48 && code <= 57) || (code >= 65 && code <= 90) ||
          (code >= 97 && code <= 122) || (code >= 192 && code <= 591) ||
          (code >= 1024 && code <= 1327) || character === " " ||
          character === "'" || character === "-";
      }).join("").replace(/\s+/g, " ").trim();
      if (!safeQuery) return json({ results: [], source: "internet_archive" });
      const searchUrl = new URL("https://archive.org/advancedsearch.php");
      searchUrl.searchParams.set("q", 'title:("' + safeQuery + '") AND mediatype:movies');
      searchUrl.searchParams.set("fl[]", "identifier");
      searchUrl.searchParams.append("fl[]", "title");
      searchUrl.searchParams.append("fl[]", "year");
      searchUrl.searchParams.set("rows", "20");
      searchUrl.searchParams.set("output", "json");
      const searchResponse = await fetch(searchUrl, { headers: { accept: "application/json" } });
      if (!searchResponse.ok) throw new Error("Archive search failed");
      const searchData = await searchResponse.json();
      const docs = searchData.response && Array.isArray(searchData.response.docs) ? searchData.response.docs : [];
      const checked = await Promise.all(docs.slice(0, 20).map(async item => {
        if (!item.identifier || !/^[a-zA-Z0-9._-]{1,120}$/.test(item.identifier)) return null;
        const metadataResponse = await fetch("https://archive.org/metadata/" + encodeURIComponent(item.identifier), {
          headers: { accept: "application/json" }
        });
        if (!metadataResponse.ok) return null;
        const metadataData = await metadataResponse.json();
        const meta = metadataData.metadata || {};
        if (meta.mediatype !== "movies" || !isAllowedArchiveLicense(meta.licenseurl)) return null;

        const files = Array.isArray(metadataData.files) ? metadataData.files : [];
        const videoFiles = files.filter(file => {
          const name = String(file.name || "").toLowerCase();
          const format = String(file.format || "").toLowerCase();
          const extension = name.includes(".") ? name.split(".").pop() : "";
          return ["mp4", "m4v", "webm", "ogv"].includes(extension) ||
            ["mpeg4", "h.264", "h264", "webm", "ogg video"].includes(format);
        });
        if (!videoFiles.length) return null;

        const qualityOptions = [...new Set(videoFiles.map(file => {
          const text = String(file.name || "") + " " + String(file.format || "");
          const match = text.match(/(2160|1440|1080|720|480|360)/i);
          return match ? Number(match[1]) : 0;
        }).filter(Boolean))].sort((a, b) => b - a);
        if (quality !== "any" && !qualityOptions.some(value => value >= Number(quality))) return null;

        const subjects = Array.isArray(meta.subject) ? meta.subject : (meta.subject ? [meta.subject] : []);
        const genres = subjects.map(value => String(value).trim()).filter(Boolean).slice(0, 20);
        if (genre && !genres.some(value => value.toLowerCase().includes(genre))) return null;
        const itemYear = String(item.year || meta.year || "").slice(0, 4);
        if (year && itemYear !== year) return null;
        const subtitleFiles = files.filter(file => {
          const name = String(file.name || "").toLowerCase();
          return name.endsWith(".srt") || name.endsWith(".vtt") || name.endsWith(".webvtt");
        }).slice(0, 5);
        const language = Array.isArray(meta.language) ? meta.language : (meta.language ? [meta.language] : []);
        const licenseUrl = String(meta.licenseurl);
        const sourceUrl = "https://archive.org/details/" + encodeURIComponent(item.identifier);
        const embedUrl = "https://archive.org/embed/" + encodeURIComponent(item.identifier);
        // Prefer a browser/device-friendly MP4 derivative; never proxy or rewrite the media.
        const playableFile = videoFiles
          .filter(file => /\.(mp4|m4v|webm)$/i.test(String(file.name || "")))
          .sort((a, b) => {
            const score = file => {
              const name = String(file.name || "").toLowerCase();
              const derivative = file.source === "derivative" ? 100 : 0;
              const mp4 = /\.(mp4|m4v)$/i.test(name) ? 30 : 0;
              const web = /512kb|256kb|h\.264|h264|720p|480p/.test(name) ? 20 : 0;
              const size = Number(file.size || 0);
              return derivative + mp4 + web - Math.min(size / 1000000000, 10);
            };
            return score(b) - score(a);
          })[0];
        const directUrl = playableFile
          ? "https://archive.org/download/" + encodeURIComponent(item.identifier) + "/" +
            String(playableFile.name).split("/").map(encodeURIComponent).join("/")
          : null;

        return {
          id: "ia:" + item.identifier,
          title: String(item.title || meta.title || item.identifier).slice(0, 240),
          description: String(meta.description || "").replace(/<[^>]*>/g, " ").slice(0, 1200),
          year: itemYear,
          genres,
          poster: null,
          source: "internet_archive",
          source_name: "Internet Archive",
          source_url: sourceUrl,
          license: licenseUrl,
          license_url: licenseUrl,
          stream_url: embedUrl,
          direct_url: directUrl,
          playback_type: directUrl ? "direct_file" : "official_embed",
          quality: qualityOptions.length ? qualityOptions.map(value => value + "p") : ["source player"],
          quality_options: qualityOptions,
          language: language.map(value => String(value).slice(0, 40)),
          subtitles: subtitleFiles.map(file => ({
            name: String(file.name).slice(0, 120),
            url: "https://archive.org/download/" + encodeURIComponent(item.identifier) + "/" +
              String(file.name).split("/").map(encodeURIComponent).join("/")
          })),
          availability: "available"
        };
      }));
      const results = checked.filter(Boolean).slice(0, 10);
      console.info(JSON.stringify({
        event: "licensed_source_search",
        source: "internet_archive",
        result_count: results.length,
        filtered: true
      }));
      const response = new Response(JSON.stringify({
        results,
        source: "internet_archive",
        notice: "Права подтверждаются по метаданным источника и требуют проверки на его странице."
      }), {
        status: 200,
        headers: {
          "content-type": "application/json; charset=utf-8",
          "cache-control": "public, max-age=300, s-maxage=1800"
        }
      });
      await caches.default.put(cacheKey, response.clone());
      return response;
    } catch {
      console.warn(JSON.stringify({ event: "licensed_source_search_failed", source: "internet_archive" }));
      return json({ detail: "Не удалось проверить архивные фильмы. Попробуйте позже." }, 502);
    }
  }

  if (request.method === "POST" && (path === "/api/v1/auth/register" || path === "/api/v1/auth/login")) {
    if (!env.DB || !env.JWT_SECRET || new TextEncoder().encode(env.JWT_SECRET).length < 32) {
      return json({ detail: "Auth service is not configured securely" }, 503);
    }
    const parsedBody = await readJsonBody(request);
    if (parsedBody.error) return json({ detail: parsedBody.error }, parsedBody.status);
    const body = parsedBody.value;
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return json({ detail: "Некорректный формат запроса" }, 400);
    }
    const action = path.endsWith("/register") ? "register" : "login";
    const limit = await rateLimitAuth(request, env, action);
    if (limit.unavailable) return json({ detail: "Сервис авторизации временно недоступен" }, 503);
    if (!limit.allowed) {
      return new Response(JSON.stringify({ detail: "Слишком много попыток. Попробуйте позже." }), {
        status: 429,
        headers: {
          ...JSON_HEADERS,
          "retry-after": String(limit.retryAfter)
        }
      });
    }
    const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
    const password = typeof body.password === "string" ? body.password : "";
    if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      return json({ detail: "Введите корректную электронную почту" }, 400);
    }
    if (path.endsWith("/register")) {
      if (password.length < 10 || password.length > 128) {
        return json({ detail: "Пароль должен содержать от 10 до 128 символов" }, 400);
      }
      const existing = await env.DB.prepare("SELECT id FROM users WHERE email = ?").bind(email).first();
      if (existing) return json({ detail: "Этот email уже зарегистрирован" }, 409);
      const hash = await passwordHash(password);
      try {
        const result = await env.DB.prepare(
          "INSERT INTO users (email, password_hash) VALUES (?, ?)"
        ).bind(email, hash).run();
        const userId = result.meta.last_row_id;
        return json({
          access_token: await signToken(userId, env.JWT_SECRET),
          token_type: "bearer",
          user: { id: userId, email }
        }, 201);
      } catch {
        return json({ detail: "Не удалось создать аккаунт. Попробуйте ещё раз." }, 409);
      }
    }
    const user = await env.DB.prepare(
      "SELECT id, email, password_hash FROM users WHERE email = ?"
    ).bind(email).first();
    if (!user || !(await verifyPassword(password, user.password_hash))) {
      return json({ detail: "Неверная почта или пароль" }, 401);
    }
    return json({
      access_token: await signToken(user.id, env.JWT_SECRET),
      token_type: "bearer",
      user: { id: user.id, email: user.email }
    });
  }

  if (request.method === "GET" && path === "/api/v1/me") {
    if (!env.DB || !env.JWT_SECRET || new TextEncoder().encode(env.JWT_SECRET).length < 32) {
      return json({ detail: "Auth service is not configured securely" }, 503);
    }
    const user = await readToken(request, env.JWT_SECRET, env.DB);
    return user ? json(user) : json({ detail: "Требуется вход или срок сессии истёк" }, 401);
  }

  if (path === "/api/v1/catalog/home" || path === "/api/v1/tmdb/catalog/home") {
    if (request.method !== "GET") return json({ detail: "Method not allowed", expected: "GET", worker: "cinora-home-route-2026-12-20" }, 405);
    const credential = env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY;
    if (!credential) return json({ detail: "TMDB credential is missing in this Worker deployment" }, 503);
    const params = { language: url.searchParams.get("language") || "ru-RU", page: 1 };
    try {
      const [trending, movies, series] = await Promise.all([
        tmdb("/trending/all/day", { language: params.language }, credential)
          .catch(() => tmdb("/trending/movie/day", { language: params.language }, credential)),
        tmdb("/movie/popular", params, credential),
        tmdb("/tv/popular", params, credential)
      ]);
      return json({ trending, movies, series });
    } catch (error) {
      return json({
        detail: "Не удалось загрузить главную подборку",
        upstream_status: Number.isInteger(error && error.status) ? error.status : null
      }, 502);
    }
  }

  if (path.startsWith("/api/v1/tmdb/")) {
    if (request.method !== "GET") return json({ detail: "Method not allowed" }, 405);
    if (!(env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY)) return json({ detail: "TMDB credential is missing in this Worker deployment", configured: { accessToken: Boolean(env.TMDB_ACCESS_TOKEN), apiKey: Boolean(env.TMDB_API_KEY) } }, 503);
    // Normalize the suffix before checking the allowlist. Keep the public API
    // prefix separate so nested paths cannot accidentally bypass validation.
    let tmdbPath;
    try {
      // Canonicalize repeated/trailing slashes and decode each path segment.
      const rawSuffix = path.slice("/api/v1/tmdb".length);
      const segments = rawSuffix.split("/").filter(Boolean).map(part => decodeURIComponent(part));
      tmdbPath = "/" + segments.join("/");
    } catch {
      return json({ detail: "Invalid TMDB path", received_path: path, worker_version: "cinora-route-fix-2026-12-20" }, 400);
    }

    // Explicit route contract shared with the Android Retrofit interface.
    // Keep exact known routes in addition to the parameterized patterns.
    const exactRoutes = new Set([
      "/trending/all/day",
      "/trending/all/week",
      "/trending/movie/day",
      "/trending/movie/week",
      "/trending/tv/day",
      "/trending/tv/week",
      "/movie/popular",
      "/tv/popular",
      "/discover/movie",
      "/discover/tv",
      "/search/multi",
      "/search/person"
    ]);
    const parameterizedRoutes = [
      /^\/(?:movie|tv|person)\/[0-9]+$/,
      /^\/tv\/[0-9]+\/season\/[0-9]+$/,
      /^\/person\/[0-9]+\/combined_credits$/,
      /^\/(?:movie|tv)\/[0-9]+\/watch\/providers$/
    ];
    const allowed = exactRoutes.has(tmdbPath) ||
      parameterizedRoutes.some(pattern => pattern.test(tmdbPath));
    if (!allowed) {
      return json({ detail: "TMDB endpoint is not allowed", path: tmdbPath, received_path: path, worker_version: "cinora-route-fix-2026-12-20" }, 404);
    }
    const params = Object.fromEntries(url.searchParams.entries());
    const credential = env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY;
    try {
      return json(await tmdb(tmdbPath, params, credential));
    } catch (error) {
      // Keep the home catalog available if a TMDB route temporarily answers 404.
      // These alternatives use stable TMDB endpoints and preserve the list response shape.
      if (error && error.status === 404) {
        let fallbackPath = null;
        const fallbackParams = { ...params };
        if (tmdbPath === "/trending/all/day") {
          fallbackPath = "/trending/movie/day";
        } else if (tmdbPath === "/tv/popular") {
          fallbackPath = "/discover/tv";
          fallbackParams.sort_by = "popularity.desc";
        } else if (tmdbPath === "/discover/movie") {
          fallbackPath = "/movie/popular";
        }
        if (fallbackPath) {
          try {
            const data = await tmdb(fallbackPath, fallbackParams, credential);
            return json({ ...data, fallback: true, requested_endpoint: tmdbPath });
          } catch {
            // Fall through to the regular API error below.
          }
        }
      }
      return json({
        detail: "Не удалось получить данные каталога",
        upstream_status: Number.isInteger(error && error.status) ? error.status : null
      }, 502);
    }
  }

  if (request.method === "GET" && path === "/api/v1/catalog/trending") {
    if (!(env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY)) return json({ detail: "TMDB credential is missing in this Worker deployment", configured: { accessToken: Boolean(env.TMDB_ACCESS_TOKEN), apiKey: Boolean(env.TMDB_API_KEY) } }, 503);
    const kind = url.searchParams.get("kind") || "movie";
    const page = Number(url.searchParams.get("page") || "1");
    if (!["movie", "tv"].includes(kind) || !Number.isInteger(page) || page < 1 || page > 500) {
      return json({ detail: "Некорректные параметры каталога" }, 400);
    }
    try { return json(await tmdb(`/trending/${kind}/week`, { page }, (env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY))); }
    catch { return json({ detail: "Не удалось получить каталог TMDB" }, 502); }
  }

  if (request.method === "GET" && path === "/api/v1/catalog/detail") {
    if (!(env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY)) return json({ detail: "TMDB credential is missing in this Worker deployment", configured: { accessToken: Boolean(env.TMDB_ACCESS_TOKEN), apiKey: Boolean(env.TMDB_API_KEY) } }, 503);
    const kind = url.searchParams.get("kind") || "movie";
    const id = Number(url.searchParams.get("id"));
    if (!["movie", "tv"].includes(kind) || !Number.isSafeInteger(id) || id < 1) {
      return json({ detail: "Некорректные параметры карточки" }, 400);
    }
    try {
      return json(await tmdb(`/${kind}/${id}`, { language: "ru-RU" }, (env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY)));
    } catch {
      return json({ detail: "Не удалось загрузить информацию о фильме или сериале" }, 502);
    }
  }

  if (request.method === "GET" && path === "/api/v1/catalog/search") {
    if (!(env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY)) return json({ detail: "TMDB credential is missing in this Worker deployment", configured: { accessToken: Boolean(env.TMDB_ACCESS_TOKEN), apiKey: Boolean(env.TMDB_API_KEY) } }, 503);
    const q = (url.searchParams.get("q") || "").trim();
    const kind = url.searchParams.get("kind") || "multi";
    const page = Number(url.searchParams.get("page") || "1");
    if (!q || q.length > 100 || !["movie", "tv", "multi"].includes(kind) ||
        !Number.isInteger(page) || page < 1 || page > 500) {
      return json({ detail: "Некорректный поисковый запрос" }, 400);
    }
    try { return json(await tmdb(`/search/${kind}`, { query: q, page }, (env.TMDB_ACCESS_TOKEN || env.TMDB_API_KEY))); }
    catch { return json({ detail: "Не удалось выполнить поиск TMDB" }, 502); }
  }

  return json({ detail: "Not found" }, 404);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/api/")) {
      try { return await handleApi(request, env); }
      catch { return json({ detail: "Внутренняя ошибка сервера" }, 500); }
    }
    return env.ASSETS.fetch(request);
  }
};
