# CINORA server MVP

This is an initial public-platform scaffold. It provides a FastAPI service, PostgreSQL-backed accounts, TMDB catalog proxy, and a responsive web shell.

## Requirements
- Ubuntu 24.04 VPS
- Docker Engine + Docker Compose plugin
- Inbound TCP 80 (HTTPS should be enabled before public launch)

## Configure
1. Copy `.env.example` to `.env`.
2. Replace POSTGRES_PASSWORD and JWT_SECRET with unique random values.
3. Put the TMDB API key in the server-side TMDB_API_KEY value. Never commit the real .env.
4. Start with `docker compose up -d --build`.
5. Check `http://YOUR_VPS_IP/health` and open `http://YOUR_VPS_IP`.

## Current scope
- Public account registration and login (7-day bearer tokens).
- TMDB trending and search proxy.
- Responsive web shell.
- PostgreSQL persistence.

## Not production-ready yet
Before inviting the public: add email verification, password reset, rate limiting, abuse reporting, admin roles, secure HTTPS configuration, automated backups, monitoring, and privacy/terms pages. Configure a real domain and TLS certificate. Do not expose PostgreSQL or Redis ports publicly.

Video playback, licensed media ingestion, Jellyfin integration, watch-party WebSockets, and the Android TV API client are later milestones. Only ingest and distribute video for which you have the necessary rights. The TMDB API key is a server-side secret; TMDB metadata does not grant streaming rights.
