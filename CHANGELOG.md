# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-04

### Added

- Async `NcmClient` for the NetEase Cloud Music web API, with the `/weapi/`
  parameter encryption channel.
- Request pacing, separate risk-control (`-462`) and transport retry budgets,
  and a structured `NcmError` hierarchy.
- In-memory cookie handling driven by the caller; no configuration files and
  no writes to the user's home directory.
- `tools` helpers for search, song detail, lyrics (including word-by-word),
  playback URLs, playlists, albums, artist songs, comments, toplists and
  recommendations.
- Compact result projections that understand both the new and old field names
  used by different routes.
- Type annotations (`py.typed`), offline test suite, Ruff/ty configuration and
  CI for Python 3.10 through 3.15.
