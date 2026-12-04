# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Breaking: high-level calls moved from flat `get_*` methods to domain
  namespaces on `NcmClient`: `client.song`, `client.album`, `client.artist`,
  `client.playlist`, `client.podcast`, `client.search`, `client.comments`,
  `client.toplists` and `client.discovery`. `client.request()` remains the
  transport escape hatch.
- Breaking: `search(type=...)` was replaced by typed methods such as
  `client.search.songs()` and `client.search.podcasts()`.

### Removed

- Flat high-level methods (`get_song`, `get_playlist`, `get_comments`, etc.)
  and their `type=`-based generic search entry point.

### Added

- `NcmConfig.max_concurrency` controls how many requests may be in flight at
  once (default `1`). Request starts remain spaced by `min_request_interval`.
- Podcast/radio endpoints: `client.podcast.get`,
  `client.podcast.categories`, `client.podcast.programs` and
  `client.podcast.program`, plus `client.search.podcasts()`. New `Podcast`,
  `PodcastProgram` and result TypedDicts are exported from `citric_ncm.types`.

## [0.1.0] - 2026-12-04

### Added

- Async `NcmClient` for the NetEase Cloud Music web API, with the `/weapi/`
  parameter encryption channel, request pacing, separate risk-control
  (`-462`) and transport retry budgets, and a structured `NcmError` hierarchy.
- High-level client methods for search, song details, lyrics (including
  word-by-word), playback URLs, playlists, albums, artist songs, comments,
  toplists and recommendations. They return the API's full JSON data in stable
  envelopes instead of trimmed projections. Method names use a verb-first
  convention: `search` plus `get_*`.
- Newer public endpoints: `get_search_default_keyword` for search-box defaults,
  `get_artist_songs_v2` for `/api/v2/artist/songs`, and `get_toplists_v2` for the
  grouped `/api/toplist/detail/v2` payload.
- Discovery additions: `get_search_suggestions`, `get_playlist_categories`,
  `get_highquality_playlists`, `get_private_radio` and `get_recent_plays`.
- TypedDict definitions for the public response shapes in `citric_ncm.types`,
  plus `Lyrics` and `NeteaseMetadata` dataclasses. Typing is static only; no
  runtime validation dependency is required.
- `decrypt_163_key` for the `163 key(Don't modify):` metadata embedded in
  downloaded music files, including `music:` and `dj:` payloads.
- In-memory cookie handling driven by the caller; no configuration files and
  no writes to the user's home directory.
- Offline test suite plus opt-in live network tests (`CITRIC_NCM_LIVE=1`) that
  cover search types, songs/lyrics/playback URLs, comments, albums/artists/
  playlists, toplists and recommendations, and dump raw responses to the
  ignored `samples/` directory. CI stays offline.
- Ruff/ty configuration and CI for Python 3.10 through 3.15.
