"""专辑接口。"""

from __future__ import annotations

from typing import cast

from ..._validation import offset as _offset
from ..._validation import track_limit as _track_limit
from ...errors import NcmError, NcmNotFoundError
from ...types import Album, AlbumResult, AlbumStatsResult, Song
from .._helpers import _dict_entries, _numeric_id, _page
from .._protocol import _ClientProtocol
from .._routes import ALBUM_DETAIL, ALBUM_STATS


class AlbumApi:
    """``client.album`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def stats(self, album_id: int | str) -> AlbumStatsResult:
        """专辑动态计数（评论、分享、收藏等）。"""

        numeric_id = _numeric_id(album_id, name="album_id")
        body = await self._client.request(
            ALBUM_STATS,
            {"id": numeric_id},
        )
        return cast("AlbumStatsResult", body)

    async def get(
        self,
        album_id: int | str,
        *,
        track_limit: int | None = None,
        track_offset: int = 0,
    ) -> AlbumResult:
        """专辑详情与完整歌曲。``track_limit`` / ``track_offset`` 语义同歌单。"""

        numeric_id = _numeric_id(album_id, name="album_id")
        limit = _track_limit(track_limit)
        offset = _offset(track_offset, name="track_offset")
        route = ALBUM_DETAIL.format(album_id=numeric_id)
        try:
            body = await self._client.request(route, {})
        except NcmError as exc:
            if exc.code == 404:
                raise NcmNotFoundError(route, code=exc.code, message=exc.message) from exc
            raise
        album = body.get("album")
        if not isinstance(album, dict) or not (album.get("id") or album.get("name")):
            raise NcmNotFoundError(route, message=f"album {album_id} not found")

        songs = _dict_entries(body, "songs")
        selected, truncated = _page(songs, limit=limit, offset=offset)
        album["songs"] = selected
        return {
            "album": cast("Album", album),
            "songs": cast("list[Song]", selected),
            "songs_offset": offset,
            "songs_truncated": truncated,
        }
