"""搜索相关类型。"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from .common import MV, Album, Artist, Playlist, Song
from .podcast import Podcast


class SearchStyleKeyword(TypedDict, total=False):
    keyWord: str | None
    descWord: str | None


class SearchKeyword(TypedDict, total=False):
    showKeyword: str
    styleKeyword: SearchStyleKeyword | None
    realkeyword: str
    searchType: int
    action: int
    alg: str
    gap: int
    source: str | None
    bizQueryInfo: str


class SearchDefaultKeywordResult(TypedDict, total=False):
    """``client.search.default_keyword()`` 的返回。"""

    refreshTime: int
    keywords: list[SearchKeyword]


class SearchSuggestItem(TypedDict, total=False):
    keyword: str
    highLightInfo: str
    iconUrl: str
    tagUrl: str | None
    tag: str | None
    skinType: str | None
    resourceType: str | None
    resourceId: str
    resourceName: str | None
    showText: str | None
    alg: str
    bizQueryInfo: str
    logInfo: dict[str, Any]
    relatedResource: dict[str, Any] | None


class SearchSuggestResult(TypedDict, total=False):
    """``client.search.suggestions()`` 的返回。"""

    recTitle: str | None
    suggests: list[SearchSuggestItem]
    recs: list[SearchSuggestItem]
    demote: bool | None


class SongSearchResult(TypedDict):
    type: Literal["song"]
    keywords: str
    total: int | None
    items: list[Song]


class AlbumSearchResult(TypedDict):
    type: Literal["album"]
    keywords: str
    total: int | None
    items: list[Album]


class ArtistSearchResult(TypedDict):
    type: Literal["artist"]
    keywords: str
    total: int | None
    items: list[Artist]


class PlaylistSearchResult(TypedDict):
    type: Literal["playlist"]
    keywords: str
    total: int | None
    items: list[Playlist]


class MVSearchResult(TypedDict):
    type: Literal["mv"]
    keywords: str
    total: int | None
    items: list[MV]


class PodcastSearchResult(TypedDict):
    type: Literal["podcast"]
    keywords: str
    total: int | None
    items: list[Podcast]


class SearchChartItem(TypedDict, total=False):
    itemType: str | None
    searchWord: str
    toUserWord: str
    score: int
    content: str
    rank: int
    tabId: str
    iconType: int
    iconUrl: str | None
    logInfo: dict[str, Any]


class SearchChartData(TypedDict, total=False):
    tabInfo: dict[str, Any]
    itemInfo: dict[str, Any]
    items: dict[str, list[SearchChartItem]]


class SearchChartsResult(TypedDict, total=False):
    """``client.search.charts()`` 的返回。"""

    code: int
    data: SearchChartData
    message: str
    trp: Any
