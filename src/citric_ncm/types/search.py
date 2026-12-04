"""搜索相关类型。"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from .common import MV, Album, Artist, Playlist, Song
from .podcast import Podcast

#: ``search(type=...)`` 认的值。
SearchType = Literal["song", "album", "artist", "playlist", "mv", "podcast"]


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
    """``get_search_default_keyword()`` 的返回。"""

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
    """``get_search_suggestions()`` 的返回。"""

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


#: ``search`` 的返回联合。
SearchResult = (
    SongSearchResult
    | AlbumSearchResult
    | ArtistSearchResult
    | PlaylistSearchResult
    | MVSearchResult
    | PodcastSearchResult
)
