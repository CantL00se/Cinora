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
if base_url != "https://cinora.mkrasnov625.workers.dev/api/v1/tmdb/":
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
    return all(
        isinstance(data.get(key), dict) and
        isinstance(data[key].get("results"), list) and
        len(data[key]["results"]) > 0
        for key in ("trending", "movies", "series")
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
    for attempt in range(3):
        try:
            request = Request(url, headers={
                "accept": "application/json",
                "user-agent": "okhttp/4.12.0"
            })
            with urlopen(request, timeout=25) as response:
                status = response.status
                worker_marker = response.headers.get("x-cinora-worker")
                response_headers = dict(response.headers.items())
                payload = response.read()
            if status != 200:
                raise RuntimeError(f"HTTP {status}")
            if not worker_marker:
                selected = {k: v for k, v in response_headers.items() if k.lower() in {"server", "cf-ray", "cf-cache-status", "content-type", "location"}}
                raise RuntimeError("response did not come from CINORA Worker; headers=" + json.dumps(selected, ensure_ascii=False))
            data = json.loads(payload.decode("utf-8"))
            if not isinstance(data, dict):
                raise RuntimeError("response is not a JSON object")
            return data
        except HTTPError as exc:
            body = exc.read(1500).decode("utf-8", errors="replace")
            selected = {k: v for k, v in exc.headers.items() if k.lower() in {"server", "cf-ray", "cf-cache-status", "content-type", "location", "date", "x-cinora-worker"}}
            last_error = f"HTTP {exc.code}: headers={json.dumps(selected, ensure_ascii=False)} body={body}"
            if exc.code < 500 and exc.code != 429:
                break
        except (URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            last_error = str(exc)
        if attempt < 2:
            time.sleep(2 * (attempt + 1))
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
    if parsed.scheme != "https" or parsed.netloc != "cinora.mkrasnov625.workers.dev":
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
    url = "https://cinora.mkrasnov625.workers.dev" + path + "?language=ru-RU"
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
