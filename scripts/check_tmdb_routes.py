#!/usr/bin/env python3
"""Verify Android Retrofit routes, Worker allowlist, and resolved home URL."""
from pathlib import Path
from urllib.parse import urljoin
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
base_url_match = re.search(r'\.baseUrl\("([^"]+)"\)', repository_text)
expected_base = "https://cinora-api.mkrasnov625.workers.dev/api/v1/tmdb/"
if not base_url_match or base_url_match.group(1) != expected_base:
    actual = base_url_match.group(1) if base_url_match else "not found"
    raise SystemExit(f"Unexpected TMDB Worker base URL: {actual}")

unsafe = [route for route in routes if route.startswith("/") or (".." in route.split("/") and route != "../catalog/home") or "?" in route or "#" in route]
if unsafe:
    raise SystemExit("Retrofit routes must stay inside the Worker API prefix: " + ", ".join(unsafe))

home_routes = [route for route in routes if route == "../catalog/home"]
if len(home_routes) != 1:
    raise SystemExit("Expected exactly one legacy home route for backward-compatible Worker routing")
resolved_home = urljoin(expected_base, home_routes[0])
if resolved_home != "https://cinora-api.mkrasnov625.workers.dev/api/v1/catalog/home":
    raise SystemExit(f"Unexpected resolved home URL: {resolved_home}")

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
print(f"TMDB route contract passed: {len(routes)} Retrofit endpoints; home resolves to {resolved_home}; fallback routes are enabled.")
