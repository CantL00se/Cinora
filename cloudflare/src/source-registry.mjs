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
