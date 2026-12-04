"""榜单相关类型。"""

from __future__ import annotations

from typing import TypedDict

from .common import ArtistToplist, Toplist

__all__ = [
    "ToplistGroup",
    "ToplistGroupItem",
    "ToplistGroupRank",
    "ToplistGroupTrack",
    "ToplistsGroupsResult",
    "ToplistsResult",
]


class ToplistsResult(TypedDict, total=False):
    """``client.toplists.get()`` 的返回。"""

    list: list[Toplist]
    artistToplist: ArtistToplist
    code: int


class ToplistGroupTrack(TypedDict, total=False):
    first: str
    second: str | None


class ToplistGroupRank(TypedDict, total=False):
    trackId: int
    itemId: int | str | None
    itemName: str | None
    rank: int
    lastRank: int
    songName: str
    artistName: str | None
    coverImgUrl: str


class ToplistGroupItem(TypedDict, total=False):
    name: str
    nameShowStyle: str
    updateFrequency: str
    coverUrl: str | None
    targetUrl: str | None
    frontTargetUrl: str | None
    coverImgId: int
    targetType: str
    id: int
    logName: str | None
    tracks: list[ToplistGroupTrack] | None
    trackRankList: list[ToplistGroupRank] | None


class ToplistGroup(TypedDict, total=False):
    name: str
    categoryCode: str
    displayType: str
    frontDisplayType: str
    targetUrl: str | None
    list: list[ToplistGroupItem]


class ToplistsGroupsResult(TypedDict, total=False):
    """``client.toplists.groups()`` 的返回。"""

    code: int
    msg: str
    message: str
    data: list[ToplistGroup]
