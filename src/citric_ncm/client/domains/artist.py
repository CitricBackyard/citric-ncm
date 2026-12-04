"""歌手接口。"""

from __future__ import annotations

from typing import cast

from ..._validation import limit as _limit
from ..._validation import offset as _offset
from ...types import ArtistSongsLegacyResult, ArtistSongsResult
from .._helpers import _numeric_id
from .._protocol import _ClientProtocol
from .._routes import ARTIST_SONGS, ARTIST_SONGS_LEGACY


class ArtistApi:
    """``client.artist`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def songs(
        self,
        artist_id: int | str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSongsResult:
        """歌手作品，当前主接口 ``/api/v2/artist/songs``。"""

        numeric_id = _numeric_id(artist_id, name="artist_id")
        count = _limit(limit)
        start = _offset(offset)
        body = await self._client.request(
            ARTIST_SONGS,
            {"id": str(numeric_id), "limit": count, "offset": start},
        )
        return cast("ArtistSongsResult", body)

    async def songs_legacy(
        self,
        artist_id: int | str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSongsLegacyResult:
        """旧版歌手作品接口 ``/api/v1/artist/songs``。"""

        numeric_id = _numeric_id(artist_id, name="artist_id")
        count = _limit(limit)
        start = _offset(offset)
        body = await self._client.request(
            ARTIST_SONGS_LEGACY,
            {"id": str(numeric_id), "limit": count, "offset": start},
        )
        return cast("ArtistSongsLegacyResult", body)
