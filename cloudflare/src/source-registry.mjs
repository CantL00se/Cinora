export const FREE_SOURCES = Object.freeze([
  { id: "akiba_anime", name: "AKIBA ANIME", category: "anime", access: "Бесплатный линейный канал с рекламой; не видео по запросу", url: "https://akiba-anime.de/empfang/", requires_account: false },
  { id: "pluto_tv", name: "Pluto TV", category: "films_series", access: "Бесплатно с рекламой; фильмы, сериалы и телеканалы", url: "https://pluto.tv/de", requires_account: false },
  { id: "rakuten_tv", name: "Rakuten TV Free", category: "films_series", access: "Бесплатный раздел с рекламой; часть каталога платная", url: "https://www.rakuten.tv/de", requires_account: false },
  { id: "plex", name: "Plex", category: "films_series", access: "Бесплатные фильмы и сериалы с рекламой", url: "https://watch.plex.tv/", requires_account: false },
  { id: "netzkino", name: "Netzkino", category: "films", access: "Бесплатные фильмы с рекламой", url: "https://www.netzkino.de/", requires_account: false },
  { id: "ard", name: "ARD Mediathek", category: "films_series", access: "Бесплатные фильмы и сериалы; каталог меняется", url: "https://www.ardmediathek.de/", requires_account: false },
  { id: "zdf", name: "ZDF", category: "films_series", access: "Бесплатные фильмы и сериалы; каталог меняется", url: "https://www.zdf.de/", requires_account: false },
  { id: "arte", name: "ARTE", category: "films_series", access: "Бесплатные фильмы, сериалы и документальные проекты", url: "https://www.arte.tv/de/", requires_account: false },
  { id: "joyn", name: "Joyn", category: "films_series", access: "Есть бесплатный раздел с рекламой; часть каталога платная", url: "https://www.joyn.de/", requires_account: false },
  { id: "filmfriend", name: "filmfriend", category: "films_series", access: "Бесплатно при наличии читательского билета участвующей библиотеки", url: "https://www.filmfriend.de/", requires_account: true },
  { id: "wikiflix", name: "WikiFlix", category: "films", access: "Общественное достояние; классические фильмы", url: "https://www.wikiflix.org/", requires_account: false },
  { id: "popcorntimes", name: "Popcorntimes", category: "films", access: "Бесплатные лицензированные фильмы с рекламой", url: "https://www.popcorntimes.tv/", requires_account: false },
  { id: "dailyme", name: "dailyme TV", category: "films_series", access: "Бесплатные фильмы, сериалы и телеканалы", url: "https://www.dailyme.de/", requires_account: false },
  { id: "zattoo_akiba", name: "Zattoo — AKIBA ANIME", category: "anime", access: "Бесплатный линейный аниме-канал; доступность зависит от тарифа и региона", url: "https://zattoo.com/", requires_account: true },
  { id: "crunchyroll_youtube", name: "Crunchyroll Deutschland — YouTube", category: "anime", access: "Официальные бесплатные эпизоды и клипы; не весь каталог", url: "https://www.youtube.com/@crunchyrolldeutschland", requires_account: false }
]);

export const SOURCE_REGISTRY = Object.freeze([
  {
    id: "internet_archive",
    name: "Internet Archive",
    type: "archive_api",
    base_url: "https://archive.org",
    api_key_env: null,
    license_policy: "strict_allowlist_public_domain_or_cc_by_or_cc_by_sa",
    allowed: true,
    enabled: true,
    playback: "official_embed"
  },
  {
    id: "youtube",
    name: "YouTube",
    type: "official_api",
    base_url: "https://www.youtube.com",
    api_key_env: "YOUTUBE_DATA_API_KEY",
    license_policy: "official_channel_and_video_rights_required",
    allowed: false,
    enabled: false,
    playback: "youtube_iframe_api_not_configured"
  }
]);

const ALLOWED_ARCHIVE_LICENSE_PATHS = new Set([
  "/publicdomain/mark/1.0",
  "/publicdomain/zero/1.0",
  "/licenses/by/4.0",
  "/licenses/by-sa/4.0",
  "/licenses/by/3.0",
  "/licenses/by-sa/3.0"
]);

export function isAllowedArchiveLicense(value) {
  if (typeof value !== "string") return false;
  try {
    const parsed = new URL(value.trim());
    if (!["http:", "https:"].includes(parsed.protocol) || parsed.hostname !== "creativecommons.org") return false;
    let path = parsed.pathname;
    while (path.endsWith("/")) path = path.slice(0, -1);
    return ALLOWED_ARCHIVE_LICENSE_PATHS.has(path);
  } catch {
    return false;
  }
}
