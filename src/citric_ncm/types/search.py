"""搜索相关类型。"""

from __future__ import annotations

from typing import Literal, TypedDict

from .common import MV, Album, Artist, Playlist, Song

#: ``search(type=...)`` 认的值。
SearchType = Literal["song", "album", "artist", "playlist", "mv"]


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


#: ``search`` 的返回联合。
SearchResult = (
    SongSearchResult | AlbumSearchResult | ArtistSearchResult | PlaylistSearchResult | MVSearchResult
)
