"""真实请求的 opt-in 联测。

默认跳过，CI 保持离线。手动运行：

    CITRIC_NCM_LIVE=1 uv run pytest
    CITRIC_NCM_LIVE=1 uv run pytest tests/test_live.py --no-cov

原始响应会写到仓库根目录的 ``samples/live-<UTC>/<test>/``，该目录已 gitignore。
只记录响应 body、路由、URL 和 code，不记录请求体或 cookie。

这些用例匿名请求真实接口，可能被 ``-462`` 风控挡住；失败时先换出口或稍后再试。
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from citric_ncm import NcmClient

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.environ.get("CITRIC_NCM_LIVE") != "1",
        reason="set CITRIC_NCM_LIVE=1 to run real network tests",
    ),
]

_REPO_ROOT = Path(__file__).resolve().parents[1]
_RUN_ID = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
_SAMPLES_ROOT = _REPO_ROOT / "samples" / f"live-{_RUN_ID}"
_SEARCH_TYPES = {
    "songs": "song",
    "albums": "album",
    "artists": "artist",
    "playlists": "playlist",
    "mvs": "mv",
}
LIVE_PODCAST_KEYWORD = "播客"

LIVE_KEYWORD = "3R2"
LIVE_SONG_ID = 413740522
LIVE_WORD_SONG_ID = 1947584923
LIVE_ALBUM_ID = 34700355
LIVE_ARTIST_ID = 813403


def _slug(route: str) -> str:
    slug = re.sub(r"[^0-9A-Za-z]+", "-", route.strip("/")).strip("-")
    return slug or "root"


class _SampleClient(NcmClient):
    """记录每次请求的原始响应，供 live 测试结束后落盘。"""

    def __init__(self) -> None:
        super().__init__()
        self.samples: list[tuple[str, str, dict[str, Any]]] = []

    async def _post_once(self, url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = await super()._post_once(url, route, payload)
        self.samples.append((route, url, body))
        return body

    def dump_samples(self, directory: Path) -> None:
        if not self.samples:
            return
        try:
            directory.mkdir(parents=True, exist_ok=True)
            responses: list[dict[str, Any]] = []
            for index, (route, url, body) in enumerate(self.samples, 1):
                filename = f"{index:02d}-{_slug(route)}.json"
                with (directory / filename).open("w", encoding="utf-8", newline="\n") as fp:
                    json.dump(body, fp, ensure_ascii=False, indent=2)
                    fp.write("\n")
                responses.append(
                    {
                        "sequence": index,
                        "route": route,
                        "url": url,
                        "code": body.get("code"),
                        "file": filename,
                    }
                )

            manifest = {
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "responses": responses,
            }
            with (directory / "manifest.json").open("w", encoding="utf-8", newline="\n") as fp:
                json.dump(manifest, fp, ensure_ascii=False, indent=2)
                fp.write("\n")
        except OSError as exc:
            print(
                f"warning: failed to write live samples to {directory}: {exc}",
                file=sys.stderr,
            )


@asynccontextmanager
async def _live_client(name: str) -> AsyncGenerator[_SampleClient, None]:
    client = _SampleClient()
    try:
        async with client:
            yield client
    finally:
        client.dump_samples(_SAMPLES_ROOT / name)


async def test_search_types() -> None:
    async with _live_client("search-types") as client:
        for method_name, expected_type in _SEARCH_TYPES.items():
            result = await getattr(client.search, method_name)(LIVE_KEYWORD, limit=1)
            assert result["type"] == expected_type
            assert result["items"], f"search.{method_name} returned no items"


async def test_song_endpoints() -> None:
    async with _live_client("song") as client:
        song = await client.song.get(LIVE_SONG_ID)
        assert song["id"] == LIVE_SONG_ID

        lyrics = await client.song.lyrics(LIVE_SONG_ID)
        assert lyrics.id == LIVE_SONG_ID
        assert lyrics.lrc, "expected the reference track to have lyrics"

        word_lyrics = await client.song.word_lyrics(LIVE_SONG_ID)
        assert word_lyrics.id == LIVE_SONG_ID
        assert word_lyrics.raw

        word_track = await client.song.word_lyrics(LIVE_WORD_SONG_ID)
        assert word_track.id == LIVE_WORD_SONG_ID
        assert word_track.yrc, "expected this reference track to have word-level lyrics"

        url = await client.song.url(LIVE_SONG_ID)
        assert url["url"], "expected the reference track to be playable anonymously"

        chorus = await client.song.chorus(LIVE_SONG_ID)
        assert chorus["chorus"]

        comments = await client.comments.get(LIVE_SONG_ID, resource_type="song", limit=2)
        assert comments["type"] == "song"
        assert comments["resource_id"] == LIVE_SONG_ID

        carousel = await client.comments.carousel(LIVE_SONG_ID)
        assert carousel["data"]["comments"]
        assert "commentId" in carousel["data"]["comments"][0]


async def test_collection_endpoints() -> None:
    async with _live_client("collections") as client:
        album = await client.album.get(LIVE_ALBUM_ID, track_limit=2)
        assert album["album"]["id"] == LIVE_ALBUM_ID
        album_dynamic = await client.album.stats(LIVE_ALBUM_ID)
        assert album_dynamic["code"] == 200

        artist = await client.artist.songs(LIVE_ARTIST_ID, limit=1)
        assert artist["songs"]

        playlist_search = await client.search.playlists(LIVE_KEYWORD, limit=1)
        assert playlist_search["items"]
        playlist_id = int(playlist_search["items"][0]["id"])
        playlist = await client.playlist.get(playlist_id, track_limit=2)
        assert playlist["playlist"]["id"] == playlist_id
        playlist_dynamic = await client.playlist.stats(playlist_id)
        assert playlist_dynamic["code"] == 200


async def test_discovery_endpoints() -> None:
    async with _live_client("discovery") as client:
        charts = await client.toplists.get()
        assert charts["list"]

        recommended = await client.discovery.recommended_playlists(limit=2)
        assert isinstance(recommended, list)

        new = await client.discovery.new_songs(limit=2)
        assert isinstance(new, list)


async def test_new_content_endpoints() -> None:
    async with _live_client("new-content") as client:
        default = await client.search.default_keyword()
        assert default["keywords"]

        suggestions = await client.search.suggestions("test")
        assert suggestions["suggests"]

        charts = await client.search.charts()
        assert charts["data"]

        tags = await client.playlist.tags()
        assert tags["tags"]

        artist = await client.artist.songs(LIVE_ARTIST_ID, limit=1)
        assert artist["songs"]

        artist_legacy = await client.artist.songs_legacy(LIVE_ARTIST_ID, limit=1)
        assert artist_legacy["songs"]

        charts = await client.toplists.groups()
        assert charts["data"]

        categories = await client.playlist.categories()
        assert categories["playlists"]

        highquality = await client.playlist.high_quality(limit=1)
        assert highquality["playlists"]

        radio = await client.discovery.private_radio()
        assert isinstance(radio["data"], list)

        recent = await client.discovery.recent_plays(limit=1)
        assert "data" in recent


async def test_podcast_endpoints() -> None:
    async with _live_client("podcast") as client:
        found = await client.search.podcasts(LIVE_PODCAST_KEYWORD)
        assert found["items"]
        podcast_id = int(found["items"][0]["id"])

        detail = await client.podcast.get(podcast_id)
        assert detail["djRadio"]["id"] == podcast_id

        categories = await client.podcast.categories()
        assert categories["data"]

        programs = await client.podcast.programs(podcast_id, limit=1)
        assert programs["programs"]
        program_id = int(programs["programs"][0]["id"])

        program = await client.podcast.program(program_id)
        assert program["program"]["id"] == program_id
