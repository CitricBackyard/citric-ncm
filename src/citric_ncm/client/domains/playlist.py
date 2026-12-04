"""歌单接口。"""

from __future__ import annotations

import json
from typing import cast

from ..._validation import limit as _limit
from ..._validation import offset as _offset
from ..._validation import track_limit as _track_limit
from ...errors import NcmError, NcmNotFoundError
from ...types import (
    HighQualityPlaylistsResult,
    Playlist,
    PlaylistCategoriesResult,
    PlaylistResult,
    PlaylistStatsResult,
    PlaylistTagsResult,
    Song,
)
from .._helpers import _SONG_BATCH, _dict_entries, _numeric_id, _page
from .._protocol import _ClientProtocol
from .._routes import (
    PLAYLIST_CATEGORIES,
    PLAYLIST_DETAIL,
    PLAYLIST_HIGH_QUALITY,
    PLAYLIST_STATS,
    PLAYLIST_TAGS,
    SONG_DETAIL,
)


class PlaylistApi:
    """``client.playlist`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def get(
        self,
        playlist_id: int | str,
        *,
        track_limit: int | None = None,
        track_offset: int = 0,
    ) -> PlaylistResult:
        """歌单详情与完整曲目。

        ``track_limit=None`` 取从 ``track_offset`` 开始的全部曲目；``0`` 只取歌单元数据；
        正数是上限。曲目按歌单顺序返回。
        """

        numeric_id = _numeric_id(playlist_id, name="playlist_id")
        limit = _track_limit(track_limit)
        offset = _offset(track_offset, name="track_offset")
        route = PLAYLIST_DETAIL
        try:
            body = await self._client.request(route, {"id": str(numeric_id), "n": 100000, "s": 8})
        except NcmError as exc:
            if exc.code == 404:
                raise NcmNotFoundError(route, code=exc.code, message=exc.message) from exc
            raise
        playlist = body.get("playlist")
        if not isinstance(playlist, dict) or not (playlist.get("id") or playlist.get("name")):
            raise NcmNotFoundError(route, message=f"playlist {playlist_id} not found")

        track_ids: list[int] = []
        for entry in _dict_entries(playlist, "trackIds"):
            raw_id = entry.get("id")
            if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                track_ids.append(raw_id)
        picked, truncated = _page(track_ids, limit=limit, offset=offset)
        tracks = await self._songs_by_id(picked)
        playlist["tracks"] = tracks
        return {
            "playlist": cast("Playlist", playlist),
            "tracks": tracks,
            "track_offset": offset,
            "tracks_truncated": truncated,
        }

    async def _songs_by_id(self, song_ids: list[int]) -> list[Song]:
        """按 id 批量取歌曲，按传入顺序返回；缺失的 id 跳过。"""

        if not song_ids:
            return []
        by_id: dict[int, Song] = {}
        for start in range(0, len(song_ids), _SONG_BATCH):
            chunk = song_ids[start : start + _SONG_BATCH]
            body = await self._client.request(
                SONG_DETAIL,
                {"c": json.dumps([{"id": song_id} for song_id in chunk])},
            )
            for entry in _dict_entries(body, "songs"):
                raw_id = entry.get("id")
                if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                    by_id[raw_id] = cast("Song", entry)
        return [by_id[song_id] for song_id in song_ids if song_id in by_id]

    async def tags(self) -> PlaylistTagsResult:
        """歌单标签与分类。"""

        body = await self._client.request(PLAYLIST_TAGS, {})
        return cast("PlaylistTagsResult", body)

    async def stats(self, playlist_id: int | str) -> PlaylistStatsResult:
        """歌单动态计数（评论、播放、收藏等）。"""

        numeric_id = _numeric_id(playlist_id, name="playlist_id")
        body = await self._client.request(
            PLAYLIST_STATS,
            {"id": numeric_id},
        )
        return cast("PlaylistStatsResult", body)

    async def categories(self) -> PlaylistCategoriesResult:
        """歌单分类页：分类横幅、推荐歌单、歌单 id 与精品歌单入口。"""

        body = await self._client.request(PLAYLIST_CATEGORIES, {})
        return cast("PlaylistCategoriesResult", body)

    async def high_quality(
        self,
        *,
        category: str = "全部",
        limit: int = 30,
        last_timestamp: int = 0,
    ) -> HighQualityPlaylistsResult:
        """精品歌单，``last_timestamp`` 用于向后翻页。"""

        count = _limit(limit)
        stamp = _offset(last_timestamp, name="last_timestamp")
        body = await self._client.request(
            PLAYLIST_HIGH_QUALITY,
            {"cat": category, "limit": count, "lasttime": stamp},
        )
        return cast("HighQualityPlaylistsResult", body)
