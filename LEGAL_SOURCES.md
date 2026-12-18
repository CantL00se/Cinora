# CINORA: legal free-content sources

## Current implementation

- Client surfaces: Web and Android TV app. Both clients use the same licensed Internet Archive search endpoint; Android plays an approved direct MP4/M4V/WebM file in its Media3 player, while Web uses the official Archive embed.
- API: Cloudflare Worker (cloudflare/src/index.js).
- Metadata/catalog: TMDB. TMDB metadata and Watch Providers are discovery information, not video streams or proof of a title's license.
- Database: Cloudflare D1 for accounts. Search metadata is cached at the Cloudflare edge; no personal identifiers or search terms are written to logs.
- Playback: official Internet Archive embed (Web) and canonical archive.org file URL in Android Media3 after the Worker license gate.

## Request flow

1. Web client calls GET /api/v1/public-domain/search?q=....
2. Worker searches Internet Archive Advanced Search.
3. Worker fetches each candidate's item metadata.
4. Candidate is rejected unless mediatype is movies, licenseurl is on the explicit allowlist, and a supported video file is present.
5. Optional year, subject/genre, and minimum-quality metadata filters are applied.
6. The Worker selects a supported MP4/M4V/WebM file from the already license-checked item and returns its canonical archive.org download URL, alongside the official embed URL.
7. Android independently validates HTTPS, archive.org host, /download/ path, and the Creative Commons license URL before offering playback in Media3. Web continues to use the official Archive embed. Both clients expose the item and license pages.

## Endpoints

- GET /api/v1/sources — public source registry; contains no secrets.
- GET /api/v1/public-domain/search?q={title}&year={yyyy}&genre={subject}&quality={any|480|720|1080} — licensed Archive search.
- GET /api/v1/health — Worker health.

Search filters are optional except q. quality is a metadata filter, not a command to force the Archive player to a specific resolution. The embedded Archive player controls actual playback quality.

## Normalized content record

| Field | Meaning |
|---|---|
| id | Stable source-prefixed ID, e.g. ia:{identifier} |
| title, description, year, genres | Archive metadata |
| poster | null until a poster is obtained from a source-approved image endpoint |
| source, source_name, source_url | Source identity and item page |
| license, license_url | Exact license URL from item metadata |
| stream_url | Official Archive embed URL, not a scraped media URL |
| playback_type | official_embed |
| quality, quality_options | Quality labels inferred from file metadata; not guaranteed playback variants |
| language, subtitles | Metadata language and subtitle file references, if present |
| availability | available only when the item and a supported video file are found |

## Source registry

cloudflare/src/source-registry.mjs contains name, type, base_url, api_key_env, license_policy, allowed, enabled, and playback.

- Internet Archive is enabled with a strict license allowlist.
- The Germany free-catalog endpoint `GET /api/v1/sources/free?region=DE` lists official destinations: AKIBA ANIME, Pluto TV, Rakuten TV Free, Plex, Netzkino, ARD Mediathek, ZDF, ARTE, Joyn, and filmfriend. These are destination links, not embedded streams; each provider decides title availability and playback.
- AKIBA ANIME is a free ad-supported linear anime channel, not an on-demand catalog.
- YouTube is present but disabled. It must remain disabled until an official API integration, channel/content rights checks, quota handling, and compliant YouTube embedded playback are implemented.
- TMDB is a metadata/discovery integration, not a playback source.
- Ad-supported providers shown by TMDB are external destinations only; CINORA does not scrape or embed their protected streams.

## License policy

The current allowlist accepts only canonical Internet Archive licenseurl values for:
- Public Domain Mark 1.0;
- CC0 1.0;
- CC BY 3.0 and 4.0;
- CC BY-SA 3.0 and 4.0.

Unknown, missing, non-canonical, BY-NC, BY-ND, and arbitrary free-text rights claims are rejected. This is a conservative metadata gate, not a legal guarantee that the uploader owned the rights. The item page and license must remain visible to users. For disputed or unclear ownership, disable the item/source pending review.

## API keys, rate limits, privacy

- TMDB and any future YouTube API keys stay in Cloudflare Worker secrets; never put them in Web JavaScript, Android resources, or the Git repository.
- Internet Archive search currently requires no CINORA API key. Respect Archive service policies and back off on non-2xx responses.
- Edge cache: successful metadata searches use a short browser/edge cache lifetime. Search cache keys include the filters. Do not cache account data or authentication responses.
- Logs contain event name, source ID, and result count only. Do not log email, account ID, IP address, auth token, or full search query.
- Add a source-specific circuit breaker/rate limiter before enabling additional APIs.

## Disable a source

Set enabled: false and allowed: false in SOURCE_REGISTRY, remove its route/adapter from the aggregator, then deploy. Purge relevant edge cache if previously cached content must disappear immediately. Do not rely only on hiding a UI card.

## Compliance checklist before enabling a source

- Review current provider Terms of Service, API terms, embedding/player policy, attribution requirements, territorial restrictions, and rate limits.
- Verify title-level license/rights, not just that a provider has a free catalog.
- Check whether commercial use, modifications, redistribution, caching, and subtitles are permitted.
- Use only official API/player endpoints. No scraping, torrent indexes, unofficial IPTV, DRM circumvention, or proxying protected streams.
- Keep secrets in Worker secrets and rotate them if exposed.
- Provide source and license links, clear empty/error states, and a source-disable switch.
- Recheck terms periodically; disable the source when terms or rights become unclear.

## Tests

cloudflare/test/source-policy.test.mjs checks the license allowlist and that only reviewed HTTPS source hosts are in the registry. CI runs these tests alongside Worker syntax validation.
