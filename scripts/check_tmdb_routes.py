#!/usr/bin/env python3
"""Verify Android Retrofit routes and the configured CINORA Worker base URL."""
from pathlib import Path
import re
import sys

project = Path(sys.argv[1])
api = project / "app/src/main/java/ru/lumen/tv/data/TmdbApi.kt"
repository = project / "app/src/main/java/ru/lumen/tv/data/AppRepository.kt"
if not api.is_file() or not repository.is_file():
    raise SystemExit("TMDB API or repository source is missing")

api_text = api.read_text(encoding="utf-8")
repository_text = repository.read_text(encoding="utf-8")
routes = re.findall(r'@GET\("([^"]+)"\)', api_text)
base_url = re.search(r'\.baseUrl\("([^"]+)"\)', repository_text)
expected_base = "https://cinora.mkrasnov625.workers.dev/api/v1/tmdb/"
if not base_url or base_url.group(1) != expected_base:
    actual = base_url.group(1) if base_url else "not found"
    raise SystemExit(f"Unexpected TMDB Worker base URL: {actual}")

unsafe = [route for route in routes if route.startswith("/") or (".." in route.split("/") and route != "../catalog/home") or "?" in route or "#" in route]
if unsafe:
    raise SystemExit("Retrofit routes must stay inside the Worker API prefix: " + ", ".join(unsafe))

allowed = [
    re.compile(r"trending/(?:all|movie|tv)/(?:day|week)"),
    re.compile(r"movie/popular"),
    re.compile(r"tv/popular"),
    re.compile(r"discover/(?:movie|tv)"),
    re.compile(r"search/(?:multi|person)"),
    re.compile(r"(?:movie|tv|person)/\{id\}"),
    re.compile(r"tv/\{id\}/season/\{seasonNumber\}"),
    re.compile(r"person/\{id\}/combined_credits"),
    re.compile(r"\.\./catalog/home"),
]
missing = [route for route in routes if not any(pattern.fullmatch(route) for pattern in allowed)]
if missing:
    raise SystemExit("Worker route allowlist does not cover Retrofit endpoints: " + ", ".join(missing))
if not routes:
    raise SystemExit("No Retrofit @GET routes were found")
if api_text.count('@GET("../catalog/home")') > 1:
    raise SystemExit("The Android client must declare the consolidated home route only once")
print(f"TMDB route contract passed: {len(routes)} Retrofit endpoints, safe relative paths, and the expected Worker base URL.")
