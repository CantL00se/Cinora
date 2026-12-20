#!/usr/bin/env python3
"""Live integration test for every Retrofit route used by the prepared Android app.

This intentionally derives the route list from TmdbApi.kt. If a new @GET route is
added, the test fails until a real sample request and response contract are added.
"""
from pathlib import Path
from urllib.parse import urljoin, urlencode, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json
import re
import sys
import subprocess
import tempfile
import time

project = Path(sys.argv[1])
api_file = project / "app/src/main/java/ru/lumen/tv/data/TmdbApi.kt"
repo_file = project / "app/src/main/java/ru/lumen/tv/data/AppRepository.kt"
if not api_file.is_file() or not repo_file.is_file():
    raise SystemExit("Cannot find prepared TmdbApi.kt/AppRepository.kt")

api_text = api_file.read_text(encoding="utf-8")
repo_text = repo_file.read_text(encoding="utf-8")
base_match = re.search(r'\.baseUrl\("([^"]+)"\)', repo_text)
if not base_match:
    raise SystemExit("Retrofit baseUrl was not found")
base_url = base_match.group(1)
if base_url != "https://cinora-api.mkrasnov625.workers.dev/api/v1/tmdb/":
    raise SystemExit(f"Unexpected Retrofit base URL: {base_url}")

routes = re.findall(r'@GET\("([^"]+)"\)', api_text)
if not routes:
    raise SystemExit("No Retrofit @GET routes found")

# route -> (path substitutions, query parameters, response validator)
def is_results(data):
    return isinstance(data.get("results"), list)

def is_id(expected):
    return lambda data: data.get("id") == expected

def is_home(data):
    # Trending may legitimately be empty for a locale/day; the main movie
    # and series rails must contain actual cards before we call home healthy.
    return (
        isinstance(data.get("trending"), dict) and
        isinstance(data["trending"].get("results"), list) and
        isinstance(data.get("movies"), dict) and
        isinstance(data["movies"].get("results"), list) and
        len(data["movies"]["results"]) > 0 and
        isinstance(data.get("series"), dict) and
        isinstance(data["series"].get("results"), list) and
        len(data["series"]["results"]) > 0
    )

def is_season(data):
    return isinstance(data.get("episodes"), list) and len(data["episodes"]) > 0

def is_credits(data):
    return isinstance(data.get("cast"), list) and isinstance(data.get("crew"), list)

samples = {
    "../catalog/home": ({}, {"language": "ru-RU"}, is_home),
    "trending/all/day": ({}, {"language": "ru-RU"}, is_results),
    "movie/popular": ({}, {"language": "ru-RU", "page": "1"}, is_results),
    "tv/popular": ({}, {"language": "ru-RU", "page": "1"}, is_results),
    "discover/tv": ({}, {"language": "ru-RU", "with_genres": "16", "with_original_language": "ja", "page": "1"}, is_results),
    "discover/movie": ({}, {"language": "ru-RU", "with_genres": "16", "page": "1"}, is_results),
    "search/multi": ({}, {"language": "ru-RU", "query": "matrix", "page": "1"}, is_results),
    "movie/{id}": ({"id": "550"}, {"language": "ru-RU"}, is_id(550)),
    "tv/{id}": ({"id": "1399"}, {"language": "ru-RU"}, is_id(1399)),
    "tv/{id}/season/{seasonNumber}": ({"id": "1399", "seasonNumber": "1"}, {"language": "ru-RU"}, is_season),
    "search/person": ({}, {"language": "ru-RU", "query": "Brad Pitt", "page": "1"}, is_results),
    "person/{id}": ({"id": "287"}, {"language": "ru-RU"}, is_id(287)),
    "person/{id}/combined_credits": ({"id": "287"}, {"language": "ru-RU"}, is_credits),
}

unique_routes = list(dict.fromkeys(routes))
missing = [route for route in unique_routes if route not in samples]
extra = [route for route in samples if route not in unique_routes]
if missing:
    raise SystemExit("New Retrofit routes lack live smoke-test samples: " + ", ".join(missing))
if extra:
    print("NOTE: smoke-test samples not currently declared by Retrofit: " + ", ".join(extra))

def request_json(url):
    last_error = None
    for attempt in range(8):
        with tempfile.TemporaryDirectory(prefix="cinora-api-smoke-") as temp_dir:
            header_file = Path(temp_dir) / "headers.txt"
            body_file = Path(temp_dir) / "body.json"
            command = [
                "curl", "--silent", "--show-error",
                "--connect-timeout", "10", "--max-time", "25",
                "--user-agent", "okhttp/4.12.0",
                "-H", "accept: application/json",
                "--dump-header", str(header_file),
                "--output", str(body_file),
                "--write-out", "%{http_code}",
                url,
            ]
            result = subprocess.run(command, capture_output=True, text=True)
            status = result.stdout.strip()
            raw_headers = header_file.read_text(encoding="utf-8", errors="replace") if header_file.exists() else ""
            raw_body = body_file.read_text(encoding="utf-8", errors="replace") if body_file.exists() else ""
            headers = {}
            for line in raw_headers.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    headers[key.strip().lower()] = value.strip()
            marker = headers.get("x-cinora-worker")
            selected_headers = {
                key: value for key, value in headers.items()
                if key in {"server", "cf-ray", "cf-cache-status", "content-type", "location", "date", "x-cinora-worker"}
            }
            if result.returncode != 0:
                last_error = f"curl exit {result.returncode}: {result.stderr.strip()} headers={json.dumps(selected_headers, ensure_ascii=False)}"
            elif status == "200":
                if not marker:
                    last_error = "HTTP 200 without x-cinora-worker marker; headers=" + json.dumps(selected_headers, ensure_ascii=False)
                else:
                    try:
                        data = json.loads(raw_body)
                    except json.JSONDecodeError as exc:
                        last_error = f"invalid JSON: {exc}; body={raw_body[:500]}"
                    else:
                        if not isinstance(data, dict):
                            last_error = "response is not a JSON object"
                        else:
                            return data
            else:
                last_error = f"HTTP {status}: headers={json.dumps(selected_headers, ensure_ascii=False)} body={raw_body[:1500]}"
                # Retry blank Cloudflare edge 404s, and the explicit startup
                # state while the secondary Worker's TMDB secret is being set.
                edge_404 = status == "404" and not marker
                missing_secret = status == "503" and "TMDB credential is missing" in raw_body
                if not edge_404 and not missing_secret and not status.startswith("5") and status != "429":
                    break
        if attempt < 7:
            time.sleep(min(2.0 + attempt, 6.0))
    raise RuntimeError(last_error or "request failed")

print(f"Testing {len(unique_routes)} unique Retrofit routes against {base_url}")
failed = []
for route in unique_routes:
    substitutions, query, validator = samples[route]
    resolved_route = route
    for key, value in substitutions.items():
        resolved_route = resolved_route.replace("{" + key + "}", value)
    url = urljoin(base_url, resolved_route)
    if query:
        url += ("&" if "?" in url else "?") + urlencode(query)
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "cinora-api.mkrasnov625.workers.dev":
        raise SystemExit(f"Route escaped the expected HTTPS Worker origin: {route} -> {url}")
    try:
        data = request_json(url)
        if not validator(data):
            raise RuntimeError("HTTP 200 but JSON response shape/content is invalid")
        print(f"PASS {route} -> {parsed.path}")
    except Exception as exc:
        failed.append((route, url, str(exc)))
        print(f"FAIL {route} -> {url}: {exc}")

# Check both public home aliases because deployed Android packages may be on
# either side of the Retrofit-relative path migration.
for path in (
    "/api/v1/catalog/home",
    "/api/v1/tmdb/catalog/home",
):
    url = "https://cinora-api.mkrasnov625.workers.dev" + path + "?language=ru-RU"
    try:
        data = request_json(url)
        if not is_home(data):
            raise RuntimeError("home response is missing non-empty trending/movies/series arrays")
        print(f"PASS alias {path}")
    except Exception as exc:
        failed.append((path, url, str(exc)))
        print(f"FAIL alias {path}: {exc}")

if failed:
    print("\nFailed API route checks:")
    for route, url, error in failed:
        print(f"- {route}: {url}: {error}")
    raise SystemExit(1)

print("All Android Retrofit routes and home aliases passed live integration checks.")
