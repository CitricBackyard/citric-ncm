"""搜索接口。"""

from __future__ import annotations

from typing import Any, cast

from ..._validation import limit as _limit
from ..._validation import offset as _offset
from ...errors import NcmResponseError
from ...types import (
    AlbumSearchResult,
    ArtistSearchResult,
    MVSearchResult,
    PlaylistSearchResult,
    PodcastSearchResult,
    SearchChartsResult,
    SearchDefaultKeywordResult,
    SearchSuggestResult,
    SongSearchResult,
)
from .._helpers import _SEARCH_SPECS, _dict_entries
from .._protocol import _ClientProtocol
from .._routes import (
    SEARCH_CHARTS,
    SEARCH_CLOUD,
    SEARCH_DEFAULT_KEYWORD,
    SEARCH_SUGGESTIONS,
)


class SearchApi:
    """``client.search`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def _search(
        self,
        keywords: str,
        type_key: str,
        *,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        spec = _SEARCH_SPECS[type_key]
        count = _limit(limit)
        start = _offset(offset)
        body = await self._client.request(
            SEARCH_CLOUD,
            {
                "s": keywords,
                "type": spec.type_value,
                "limit": count,
                "offset": start,
                "total": True,
            },
        )
        result = body.get("result") or {}
        return {
            "type": type_key,
            "keywords": keywords,
            "total": result.get(spec.count_field),
            "items": _dict_entries(result, spec.collection),
        }

    async def songs(
        self,
        keywords: str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> SongSearchResult:
        """搜歌曲。"""

        return cast("SongSearchResult", await self._search(keywords, "song", limit=limit, offset=offset))

    async def albums(
        self,
        keywords: str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> AlbumSearchResult:
        """搜专辑。"""

        return cast("AlbumSearchResult", await self._search(keywords, "album", limit=limit, offset=offset))

    async def artists(
        self,
        keywords: str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSearchResult:
        """搜歌手。"""

        return cast("ArtistSearchResult", await self._search(keywords, "artist", limit=limit, offset=offset))

    async def playlists(
        self,
        keywords: str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> PlaylistSearchResult:
        """搜歌单。"""

        return cast(
            "PlaylistSearchResult",
            await self._search(keywords, "playlist", limit=limit, offset=offset),
        )

    async def mvs(
        self,
        keywords: str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> MVSearchResult:
        """搜 MV。"""

        return cast("MVSearchResult", await self._search(keywords, "mv", limit=limit, offset=offset))

    async def podcasts(self, keywords: str) -> PodcastSearchResult:
        """搜播客 / 电台。

        该搜索类型固定返回 10 条，服务端不接受 offset；因此这里不提供分页参数。
        """

        return cast(
            "PodcastSearchResult",
            await self._search(keywords, "podcast", limit=10, offset=0),
        )

    async def default_keyword(self) -> SearchDefaultKeywordResult:
        """搜索框的默认词 / 热词，返回 ``refreshTime`` 与 ``keywords``。"""

        route = SEARCH_DEFAULT_KEYWORD
        body = await self._client.request(route, {})
        data = body.get("data")
        if not isinstance(data, dict):
            raise NcmResponseError(route, None, "response contains no data block")
        return cast("SearchDefaultKeywordResult", data)

    async def suggestions(self, keyword: str) -> SearchSuggestResult:
        """搜索联想，返回 ``suggests`` / ``recs`` 等原始字段。"""

        route = SEARCH_SUGGESTIONS
        body = await self._client.request(route, {"keyword": keyword})
        data = body.get("data")
        if not isinstance(data, dict):
            raise NcmResponseError(route, None, "response contains no data block")
        return cast("SearchSuggestResult", data)

    async def charts(self) -> SearchChartsResult:
        """搜索页榜单入口与热词。"""

        body = await self._client.request(SEARCH_CHARTS, {})
        return cast("SearchChartsResult", body)
