"""榜单相关类型。"""

from __future__ import annotations

from typing import TypedDict

from .common import ArtistToplist, Toplist

__all__ = [
    "ToplistV2Group",
    "ToplistV2Item",
    "ToplistV2Rank",
    "ToplistV2Track",
    "ToplistsResult",
    "ToplistsV2Result",
]


class ToplistsResult(TypedDict, total=False):
    """``client.toplists.get()`` 的返回。"""

    list: list[Toplist]
    artistToplist: ArtistToplist
    code: int


class ToplistV2Track(TypedDict, total=False):
    first: str
    second: str


class ToplistV2Rank(TypedDict, total=False):
    trackId: int
    itemId: int | None
    itemName: str | None
    rank: int
    lastRank: int
    songName: str
    artistName: str
    coverImgUrl: str


class ToplistV2Item(TypedDict, total=False):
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
    tracks: list[ToplistV2Track]
    trackRankList: list[ToplistV2Rank]


class ToplistV2Group(TypedDict, total=False):
    name: str
    categoryCode: str
    displayType: str
    frontDisplayType: str
    targetUrl: str | None
    list: list[ToplistV2Item]


class ToplistsV2Result(TypedDict, total=False):
    """``client.toplists.v2()`` 的返回。"""

    code: int
    msg: str
    message: str
    data: list[ToplistV2Group]
