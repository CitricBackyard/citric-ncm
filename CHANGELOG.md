# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-05

### Added

- `client.song.chorus`, `client.comments.carousel`, `client.playlist.tags`,
  `client.playlist.stats`, `client.album.stats` and `client.search.charts`,
  with matching TypedDict result types.
- `comments.carousel` now exposes cursor pagination and uses the trimmed
  `CarouselComment` type instead of a full comment.

### Changed

- `client.song.lyrics()` now only calls `/api/song/lyric` and returns
  `Lyrics`; `client.song.word_lyrics()` calls `/api/song/lyric/v1` and returns
  the new `WordLyrics` type. Both return the normalized integer ID.
- Normalized version-suffixed method names: `artist.songs()` now uses the v2
  endpoint, `artist.songs_legacy()` keeps v1, and `toplists.groups()` replaces
  `toplists.v2()`. Corresponding result types dropped their version suffixes.
- `client.search.podcasts()` no longer exposes `limit`/`offset`; the endpoint
  returns a fixed 10-item block.
- `playlist.get()` and `album.get()` map API 404 responses to
  `NcmNotFoundError`; nested `tracks` / `songs` are synchronized with the
  page returned in the result envelope.
- `song.url()` validates `level`; `SongURL` fields now model unavailable
  entries (`None`), and IDs reject float values instead of truncating.
- Result docs/types were tightened for nullable fields, carousel comments,
  chart item types and nested playlist tracks.
- Domain facades are class-level properties, so `NcmClient` introspection and
  generated docs expose `song`, `album`, `artist`, `playlist`, `podcast`,
  `search`, `comments`, `toplists`, `discovery` and `auth`.
- Renamed raw API-facing parameters to semantic names:
  `playlist.high_quality(category=..., last_timestamp=...)` and
  `comments.get(resource_type=...)`.
- Missing `data` blocks in search defaults/suggestions now raise
  `NcmResponseError` instead of silently returning `{}`.
- `AlbumResult` gained `songs_offset` to match playlist pagination metadata.
- Anonymous or expired `auth.refresh()` errors now explain that login is
  required instead of surfacing an opaque 301.

### Removed

- The `word_by_word` flag and the combined `raw_v1`/`yrc` fields on `Lyrics`.
- `artist.songs_v2()`, `toplists.v2()` and the old `ArtistSongsV2Result` /
  `ToplistsV2Result` / `ToplistV2*` type names.

## [0.1.0] - 2026-12-05

### Added

- Async `NcmClient` for the NetEase Cloud Music web API, with the `/weapi/`
  parameter encryption channel, request pacing, separate risk-control
  (`-462`) and transport retry budgets, and a structured `NcmError` hierarchy.
- Domain-namespaced high-level API: `client.song`, `client.album`,
  `client.artist`, `client.playlist`, `client.podcast`, `client.search`,
  `client.comments`, `client.toplists`, `client.discovery` and `client.auth`.
  Methods return the API's full JSON data in stable envelopes instead of
  trimmed projections.
- Search methods for songs, albums, artists, playlists, MVs and podcasts,
  plus search-box defaults and suggestions.
- Song details, lyrics (including word-by-word), playback URLs, playlists,
  albums, artist songs, comments, toplists and recommendations.
- Podcast/radio endpoints: `client.podcast.get`, `client.podcast.categories`,
  `client.podcast.programs` and `client.podcast.program`, plus
  `client.search.podcasts()`. New `Podcast`, `PodcastProgram` and result
  TypedDicts are exported from `citric_ncm.types`.
- `NcmConfig.max_concurrency` controls how many requests may be in flight at
  once (default `1`). Request starts remain spaced by `min_request_interval`.
- `client.auth.refresh()` calls `/api/login/token/refresh`, adds the
  `os=pc` / `appver=2.10.13` defaults when missing, and absorbs the renewed
  `MUSIC_U` / `__csrf` cookies.
- TypedDict definitions for the public response shapes in `citric_ncm.types`,
  plus `Lyrics` and `NeteaseMetadata` dataclasses. Typing is static only; no
  runtime validation dependency is required.
- `decrypt_163_key` for the `163 key(Don't modify):` metadata embedded in
  downloaded music files, including `music:` and `dj:` payloads.
- In-memory cookie handling driven by the caller; no configuration files and
  no writes to the user's home directory.
- Offline test suite plus opt-in live network tests (`CITRIC_NCM_LIVE=1`) that
  cover search types, songs/lyrics/playback URLs, comments, albums/artists/
  playlists, toplists, recommendations and podcasts, and dump raw responses to
  the ignored `samples/` directory. CI stays offline.
- Ruff/ty configuration and CI for Python 3.10 through 3.15.

### Changed

- Cookie state is a `curl_cffi.Cookies` jar backed by
  `http.cookiejar.CookieJar`. `client.cookies` and `cookie_snapshot()` preserve
  domain/path/secure/expiry attributes, and the HTTP session shares the jar;
  flat dicts remain accepted and are scoped to `.music.163.com`.
- `NcmConfig.max_concurrency` is the final field, preserving the earlier
  positional field order; keyword use is unchanged.
- High-level calls use domain namespaces rather than flat `get_*` methods.
  This is breaking relative to earlier pre-release, rev-pinned snapshots.
  `client.request()` remains the transport escape hatch.
- Generic `search(type=...)` was replaced by typed methods such as
  `client.search.songs()` and `client.search.podcasts()`.

### Removed

- Flat high-level methods (`get_song`, `get_playlist`, `get_comments`, etc.)
  and their `type=`-based generic search entry point.
- The generic `SearchResult` union and `SearchType` alias were removed from
  `citric_ncm.types`; callers should type against the per-method result types.
