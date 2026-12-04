"""播客 / 电台节目相关类型。"""

from __future__ import annotations

from typing import TypedDict

from .common import Song, User

__all__ = [
    "Podcast",
    "PodcastCategoriesResult",
    "PodcastCategory",
    "PodcastProgram",
    "PodcastProgramsResult",
    "PodcastResult",
    "ProgramResult",
]


class Podcast(TypedDict, total=False):
    """播客电台条目；详情与搜索结果共用同一套字段。"""

    id: int
    name: str
    desc: str | None
    picUrl: str
    picId: int
    programCount: int
    subCount: int
    subscriberCount: int | None
    playCount: int
    shareCount: int
    commentCount: int
    likedCount: int
    categoryId: int
    category: str
    secondCategoryId: int
    secondCategory: str
    dj: User
    creator: User | None
    privacy: bool
    createTime: int
    lastProgramId: int
    lastProgramName: str
    lastProgramCreateTime: int
    finished: bool
    radioFeeType: int
    originalPrice: int
    discountPrice: int | None
    buyed: bool
    subed: bool
    underShelf: bool


class PodcastProgram(TypedDict, total=False):
    """单集节目条目；详情与列表共用。"""

    id: int
    name: str
    desc: str | None
    description: str | None
    coverUrl: str
    duration: int
    listenerCount: int
    createTime: int
    serialNum: int
    programDesc: str | None
    categoryId: int
    categoryName: str
    radio: Podcast
    dj: User
    mainSong: Song
    commentThreadId: str
    shareCount: int
    likedCount: int
    commentCount: int


class PodcastCategory(TypedDict, total=False):
    id: int
    name: str
    picWebUrl: str
    pic96x96Url: str
    picPCWhiteUrl: str
    picPCBlackUrl: str


class PodcastResult(TypedDict, total=False):
    """``client.podcast.get()`` 的返回。"""

    code: int
    djRadio: Podcast
    picId: int | str


class PodcastCategoriesResult(TypedDict, total=False):
    """``client.podcast.categories()`` 的返回。"""

    code: int
    data: list[PodcastCategory]


class PodcastProgramsResult(TypedDict, total=False):
    """``client.podcast.programs()`` 的返回。"""

    code: int
    count: int
    more: bool
    programs: list[PodcastProgram]


class ProgramResult(TypedDict, total=False):
    """``client.podcast.program()`` 的返回。"""

    code: int
    program: PodcastProgram
