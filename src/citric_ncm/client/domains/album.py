"""专辑接口。"""

from __future__ import annotations

from typing import cast

from ..._validation import offset as _offset
from ..._validation import track_limit as _track_limit
from ...errors import NcmNotFoundError
from ...types import Album, AlbumDynamicResult, AlbumResult, Song
from .._helpers import _dict_entries, _numeric_id, _page
from .._protocol import _ClientProtocol


class AlbumApi:
    """``client.album`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def dynamic(self, album_id: int | str) -> AlbumDynamicResult:
        """专辑动态计数（评论、分享、收藏等）。"""

        numeric_id = _numeric_id(album_id, name="album_id")
        body = await self._client.request(
            "/api/album/detail/dynamic",
            {"id": numeric_id},
        )
        return cast("AlbumDynamicResult", body)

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
        route = f"/api/v1/album/{numeric_id}"
        body = await self._client.request(route, {})
        album = body.get("album")
        if not isinstance(album, dict) or not (album.get("id") or album.get("name")):
            raise NcmNotFoundError(route, message=f"album {album_id} not found")

        songs = _dict_entries(body, "songs")
        selected, truncated = _page(songs, limit=limit, offset=offset)
        return {
            "album": cast("Album", album),
            "songs": cast("list[Song]", selected),
            "songs_truncated": truncated,
        }
