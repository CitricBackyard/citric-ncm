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
from typing import Any, cast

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
_SEARCH_TYPES = ("song", "album", "artist", "playlist", "mv")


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
        for type_key in _SEARCH_TYPES:
            result = await cast(Any, client).search("test", type=type_key, limit=1)
            assert result["type"] == type_key
            assert result["items"], f"search({type_key}) returned no items"


async def test_song_endpoints() -> None:
    async with _live_client("song") as client:
        search = await client.search("test", type="song", limit=1)
        assert search["items"]
        song_id = int(search["items"][0]["id"])

        song = await client.song(song_id)
        assert song["id"] == song_id

        lyrics = await client.lyrics(song_id)
        assert lyrics.id == song_id

        url = await client.song_url(song_id)
        assert "url" in url

        comments = await client.comments(song_id, type="song", limit=2)
        assert comments["type"] == "song"
        assert comments["resource_id"] == song_id


async def test_collection_endpoints() -> None:
    async with _live_client("collections") as client:
        album_search = await client.search("test", type="album", limit=1)
        assert album_search["items"]
        album_id = int(album_search["items"][0]["id"])
        album = await client.album(album_id, track_limit=2)
        assert album["album"]["id"] == album_id

        artist_search = await client.search("test", type="artist", limit=1)
        assert artist_search["items"]
        artist_id = int(artist_search["items"][0]["id"])
        artist = await client.artist_songs(artist_id, limit=1)
        assert "songs" in artist

        playlist_search = await client.search("test", type="playlist", limit=1)
        assert playlist_search["items"]
        playlist_id = int(playlist_search["items"][0]["id"])
        playlist = await client.playlist(playlist_id, track_limit=2)
        assert playlist["playlist"]["id"] == playlist_id


async def test_discovery_endpoints() -> None:
    async with _live_client("discovery") as client:
        charts = await client.toplists()
        assert charts["list"]

        recommended = await client.recommended_playlists(limit=2)
        assert isinstance(recommended, list)

        new = await client.new_songs(limit=2)
        assert isinstance(new, list)
