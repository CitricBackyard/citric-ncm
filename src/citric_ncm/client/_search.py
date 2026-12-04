"""搜索接口。"""

from __future__ import annotations

from typing import Literal, cast, overload

from .._validation import limit as _limit
from .._validation import offset as _offset
from ..types import (
    AlbumSearchResult,
    ArtistSearchResult,
    MVSearchResult,
    PlaylistSearchResult,
    PodcastSearchResult,
    SearchDefaultKeywordResult,
    SearchResult,
    SearchSuggestResult,
    SearchType,
    SongSearchResult,
)
from ._helpers import _SEARCH_SPECS, _dict_entries, _normalise_type
from ._protocol import _ClientProtocol


class _SearchApi:
    @overload
    async def search(
        self: _ClientProtocol,
        keywords: str,
        *,
        type: Literal["song"] = "song",
        limit: int = 30,
        offset: int = 0,
    ) -> SongSearchResult: ...

    @overload
    async def search(
        self: _ClientProtocol,
        keywords: str,
        *,
        type: Literal["album"],
        limit: int = 30,
        offset: int = 0,
    ) -> AlbumSearchResult: ...

    @overload
    async def search(
        self: _ClientProtocol,
        keywords: str,
        *,
        type: Literal["artist"],
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSearchResult: ...

    @overload
    async def search(
        self: _ClientProtocol,
        keywords: str,
        *,
        type: Literal["playlist"],
        limit: int = 30,
        offset: int = 0,
    ) -> PlaylistSearchResult: ...

    @overload
    async def search(
        self: _ClientProtocol,
        keywords: str,
        *,
        type: Literal["mv"],
        limit: int = 30,
        offset: int = 0,
    ) -> MVSearchResult: ...

    @overload
    async def search(
        self: _ClientProtocol,
        keywords: str,
        *,
        type: Literal["podcast"],
        limit: int = 30,
        offset: int = 0,
    ) -> PodcastSearchResult: ...

    async def search(
        self: _ClientProtocol,
        keywords: str,
        *,
        type: SearchType = "song",
        limit: int = 30,
        offset: int = 0,
    ) -> SearchResult:
        """搜索歌曲 / 专辑 / 歌手 / 歌单 / MV / 播客，返回完整条目。"""

        type_key = _normalise_type(type, _SEARCH_SPECS)
        spec = _SEARCH_SPECS[type_key]

        count = _limit(limit)
        start = _offset(offset)
        body = await self.request(
            "/api/cloudsearch/pc",
            {
                "s": keywords,
                "type": spec.type_value,
                "limit": count,
                "offset": start,
                "total": True,
            },
        )

        result = body.get("result") or {}
        items = _dict_entries(result, spec.collection)
        return cast(
            "SearchResult",
            {
                "type": type_key,
                "keywords": keywords,
                "total": result.get(spec.count_field),
                "items": items,
            },
        )

    async def get_search_default_keyword(self: _ClientProtocol) -> SearchDefaultKeywordResult:
        """搜索框的默认词 / 热词，返回 ``refreshTime`` 与 ``keywords``。"""

        body = await self.request("/api/search/default/keyword/get", {})
        data = body.get("data")
        return cast(
            "SearchDefaultKeywordResult",
            data if isinstance(data, dict) else {},
        )

    async def get_search_suggestions(
        self: _ClientProtocol,
        keyword: str,
    ) -> SearchSuggestResult:
        """搜索联想，返回 ``suggests`` / ``recs`` 等原始字段。"""

        body = await self.request(
            "/api/search/pc/suggest/keyword/get",
            {"keyword": keyword},
        )
        data = body.get("data")
        return cast(
            "SearchSuggestResult",
            data if isinstance(data, dict) else {},
        )
