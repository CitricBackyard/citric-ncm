# Citric NCM

An async Python client for the NetEase Cloud Music web API. It implements the
`/weapi/` parameter encryption in pure Python, returns full JSON responses with
TypedDict annotations, and keeps cookies in memory without reading or writing
config files or the user's home directory.

- Python 3.10+
- Runtime dependencies: `cryptography` and `curl-cffi`
- Songs, playlists, albums, artists, comments, charts, podcasts and programs
- Request pacing with configurable concurrency, `-462` risk-control backoff,
  and transport retries
- Attribute-preserving in-memory cookie jar, plus explicit `MUSIC_U` refresh
- Decryption of `163 key(Don't modify):` metadata embedded in music files

## Installation

```bash
uv add "git+https://github.com/CitricBackyard/citric-ncm.git"
# or
pip install "git+https://github.com/CitricBackyard/citric-ncm.git"
```

## Quick start

```python
import asyncio

from citric_ncm import NcmClient


async def main() -> None:
    async with NcmClient() as client:
        result = await client.search.songs("Beyond", limit=3)
        print(result["total"], [song["name"] for song in result["items"]])

        song = await client.song.get(1416256780)
        print(song["name"], [artist["name"] for artist in song["ar"]])

        lyrics = await client.song.lyrics(1416256780)
        print((lyrics.lrc or "")[:80])

        playlist = await client.playlist.get(8462972221, track_limit=5)
        print(playlist["playlist"]["name"], len(playlist["tracks"]))


asyncio.run(main())
```

For a complete raw API response, call
`await client.request("/api/...", data)` directly.

## Documentation

- [Guide](docs/guide.md): methods, configuration, errors, cookies and caveats
- [Protocol](docs/protocol.md): `/weapi/`, routes, fields and retries
- [163key](docs/163key.md): file-tag metadata decryption
- [Development](docs/development.md): local checks and builds

These documents are currently written in Chinese.

## License

MIT. See [LICENSE](LICENSE).
