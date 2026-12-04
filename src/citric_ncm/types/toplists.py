"""榜单相关类型。"""

from __future__ import annotations

from typing import TypedDict

from .common import ArtistToplist, Toplist

__all__ = [
    "ToplistGroup",
    "ToplistGroupItem",
    "ToplistGroupRank",
    "ToplistGroupTrack",
    "ToplistsGroupedResult",
    "ToplistsResult",
]


class ToplistsResult(TypedDict, total=False):
    """``client.toplists.get()`` 的返回。"""

    list: list[Toplist]
    artistToplist: ArtistToplist
    code: int


class ToplistGroupTrack(TypedDict, total=False):
    first: str
    second: str


class ToplistGroupRank(TypedDict, total=False):
    trackId: int
    itemId: int | None
    itemName: str | None
    rank: int
    lastRank: int
    songName: str
    artistName: str
    coverImgUrl: str


class ToplistGroupItem(TypedDict, total=False):
    name: str
    nameShowStyle: str
    updateFrequency: str
    coverUrl: str
    targetUrl: str | None
    frontTargetUrl: str | None
    coverImgId: int
    targetType: str
    id: int
    logName: str | None
    tracks: list[ToplistGroupTrack]
    trackRankList: list[ToplistGroupRank]


class ToplistGroup(TypedDict, total=False):
    name: str
    categoryCode: str
    displayType: str
    frontDisplayType: str
    targetUrl: str | None
    list: list[ToplistGroupItem]


class ToplistsGroupedResult(TypedDict, total=False):
    """``client.toplists.grouped()`` 的返回。"""

    code: int
    msg: str
    message: str
    data: list[ToplistGroup]
