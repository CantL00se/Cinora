const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store"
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
    const [header, payload, signature] = auth.slice(7).split(".");
    if (!header || !payload || !signature) return null;
    const key = await crypto.subtle.importKey(
      "raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]
    );
    const valid = await crypto.subtle.verify(
      "HMAC", key, decodeBase64url(signature), new TextEncoder().encode(`${header}.${payload}`)
    );
    if (!valid) return null;
    const claims = JSON.parse(new TextDecoder().decode(decodeBase64url(payload)));
    if (!claims.sub || !Number.isInteger(claims.exp) || claims.exp <= Math.floor(Date.now() / 1000)) return null;
    return await db.prepare("SELECT id, email FROM users WHERE id = ?")
      .bind(Number(claims.sub)).first();
  } catch {
    return null;
  }
}

async function tmdb(path, params, apiKey) {
  const url = new URL(`https://api.themoviedb.org/3${path}`);
  for (const [key, value] of Object.entries(params)) url.searchParams.set(key, String(value));
  url.searchParams.set("api_key", apiKey);
  const response = await fetch(url, { headers: { accept: "application/json" } });
  if (!response.ok) throw new Error("TMDB request failed");
  return response.json();
}

async function handleApi(request, env) {
  const url = new URL(request.url);
  const path = url.pathname;
  if (request.method === "GET" && path === "/api/v1/health") {
    return json({ status: "ok", service: "cinora-api", platform: "cloudflare" });
  }

  if (request.method === "GET" && path === "/api/v1/public-domain/search") {
    const query = (url.searchParams.get("q") || "").trim();
    if (!query || query.length > 100) return json({ detail: "Введите название длиной до 100 символов" }, 400);
    try {
      const searchUrl = new URL("https://archive.org/advancedsearch.php");
      searchUrl.searchParams.set("q", 'title:("' + query.replace(/[\\"]/g, " ") + '") AND mediatype:movies');
      searchUrl.searchParams.set("fl[]", "identifier");
      searchUrl.searchParams.append("fl[]", "title");
      searchUrl.searchParams.append("fl[]", "year");
      searchUrl.searchParams.set("rows", "8");
      searchUrl.searchParams.set("output", "json");
      const searchResponse = await fetch(searchUrl, { headers: { accept: "application/json" } });
      if (!searchResponse.ok) throw new Error("Archive search failed");
      const searchData = await searchResponse.json();
      const docs = searchData.response && Array.isArray(searchData.response.docs) ? searchData.response.docs : [];
      const checked = await Promise.all(docs.map(async item => {
        if (!item.identifier) return null;
        const metadataResponse = await fetch("https://archive.org/metadata/" + encodeURIComponent(item.identifier), { headers: { accept: "application/json" } });
        if (!metadataResponse.ok) return null;
        const metadataData = await metadataResponse.json();
        const meta = metadataData.metadata || {};
        const license = String(meta.licenseurl || meta.rights || "").toLowerCase();
        const allowed = license.includes("publicdomain") || license.includes("creativecommons.org");
        if (!allowed || meta.mediatype !== "movies") return null;
        return {
          identifier: item.identifier,
          title: item.title || meta.title || item.identifier,
          year: item.year || "",
          license: meta.licenseurl || meta.rights || "",
          embed_url: "https://archive.org/embed/" + encodeURIComponent(item.identifier)
        };
      }));
      return json({ results: checked.filter(Boolean) });
    } catch {
      return json({ detail: "Не удалось проверить архивные фильмы. Попробуйте позже." }, 502);
    }
  }

  if (!env.DB || !env.JWT_SECRET) return json({ detail: "Server is not configured" }, 503);

  if (request.method === "POST" && (path === "/api/v1/auth/register" || path === "/api/v1/auth/login")) {
    let body;
    try { body = await request.json(); } catch { return json({ detail: "Invalid JSON" }, 400); }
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
    const user = await readToken(request, env.JWT_SECRET, env.DB);
    return user ? json(user) : json({ detail: "Требуется вход или срок сессии истёк" }, 401);
  }

  if (path.startsWith("/api/v1/tmdb/")) {
    if (request.method !== "GET") return json({ detail: "Method not allowed" }, 405);
    if (!env.TMDB_API_KEY) return json({ detail: "TMDB_API_KEY не настроен на сервере" }, 503);
    const tmdbPath = path.slice("/api/v1/tmdb".length);
    const allowed =
      /^\/(trending\/(all|movie|tv)\/(day|week)|movie\/(popular|[0-9]+|[0-9]+\/watch\/providers)|tv\/(popular|[0-9]+|[0-9]+\/season\/[0-9]+|[0-9]+\/watch\/providers)|discover\/(movie|tv)|search\/(multi|person)|person\/[0-9]+(\/combined_credits)?)$/.test(tmdbPath);
    if (!allowed) return json({ detail: "TMDB endpoint is not allowed" }, 404);
    const params = Object.fromEntries(url.searchParams.entries());
    try { return json(await tmdb(tmdbPath, params, env.TMDB_API_KEY)); }
    catch { return json({ detail: "Не удалось получить данные каталога" }, 502); }
  }

  if (request.method === "GET" && path === "/api/v1/catalog/trending") {
    if (!env.TMDB_API_KEY) return json({ detail: "TMDB_API_KEY не настроен на сервере" }, 503);
    const kind = url.searchParams.get("kind") || "movie";
    const page = Number(url.searchParams.get("page") || "1");
    if (!["movie", "tv"].includes(kind) || !Number.isInteger(page) || page < 1 || page > 500) {
      return json({ detail: "Некорректные параметры каталога" }, 400);
    }
    try { return json(await tmdb(`/trending/${kind}/week`, { page }, env.TMDB_API_KEY)); }
    catch { return json({ detail: "Не удалось получить каталог TMDB" }, 502); }
  }

  if (request.method === "GET" && path === "/api/v1/catalog/detail") {
    if (!env.TMDB_API_KEY) return json({ detail: "TMDB_API_KEY не настроен на сервере" }, 503);
    const kind = url.searchParams.get("kind") || "movie";
    const id = Number(url.searchParams.get("id"));
    if (!["movie", "tv"].includes(kind) || !Number.isSafeInteger(id) || id < 1) {
      return json({ detail: "Некорректные параметры карточки" }, 400);
    }
    try {
      return json(await tmdb(`/${kind}/${id}`, { language: "ru-RU" }, env.TMDB_API_KEY));
    } catch {
      return json({ detail: "Не удалось загрузить информацию о фильме или сериале" }, 502);
    }
  }

  if (request.method === "GET" && path === "/api/v1/catalog/search") {
    if (!env.TMDB_API_KEY) return json({ detail: "TMDB_API_KEY не настроен на сервере" }, 503);
    const q = (url.searchParams.get("q") || "").trim();
    const kind = url.searchParams.get("kind") || "multi";
    const page = Number(url.searchParams.get("page") || "1");
    if (!q || q.length > 100 || !["movie", "tv", "multi"].includes(kind) ||
        !Number.isInteger(page) || page < 1 || page > 500) {
      return json({ detail: "Некорректный поисковый запрос" }, 400);
    }
    try { return json(await tmdb(`/search/${kind}`, { query: q, page }, env.TMDB_API_KEY)); }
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
