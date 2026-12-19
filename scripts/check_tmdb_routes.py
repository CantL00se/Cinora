#!/usr/bin/env python3
"""Verify every Retrofit endpoint is covered by the CINORA Worker allowlist."""
from pathlib import Path
import re
import sys

project = Path(sys.argv[1])
api = project / "app/src/main/java/ru/lumen/tv/data/TmdbApi.kt"
if not api.is_file():
    raise SystemExit(f"TMDB API interface not found: {api}")

routes = re.findall(r'@GET\("([^"]+)"\)', api.read_text(encoding="utf-8"))
allowed = [
    re.compile(r"trending/(?:all|movie|tv)/(?:day|week)"),
    re.compile(r"movie/popular"),
    re.compile(r"tv/popular"),
    re.compile(r"discover/(?:movie|tv)"),
    re.compile(r"search/(?:multi|person)"),
    re.compile(r"(?:movie|tv|person)/\{id\}"),
    re.compile(r"tv/\{id\}/season/\{seasonNumber\}"),
    re.compile(r"person/\{id\}/combined_credits"),
]
missing = [route for route in routes if not any(pattern.fullmatch(route) for pattern in allowed)]
if missing:
    raise SystemExit("Worker route allowlist does not cover Retrofit endpoints: " + ", ".join(missing))
if not routes:
    raise SystemExit("No Retrofit @GET routes were found")
print(f"TMDB route contract passed: {len(routes)} Retrofit endpoints are covered by the Worker allowlist.")
