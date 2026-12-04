"""歌单相关类型。"""

from __future__ import annotations

from typing import Any, TypedDict

from .common import Playlist, Song

__all__ = [
    "HighQualityPlaylistsResult",
    "PlaylistCategoriesResult",
    "PlaylistDynamicResult",
    "PlaylistResult",
    "PlaylistTag",
    "PlaylistTagsResult",
]


class PlaylistTag(TypedDict, total=False):
    id: int
    name: str
    type: int
    usedCount: int
    hot: bool
    category: int
    position: int
    createTime: int
    playlistTag: dict[str, Any]
    activity: bool


class PlaylistTagsResult(TypedDict, total=False):
    """``client.playlist.tags()`` 的返回。"""

    code: int
    tags: list[PlaylistTag]
    categories: dict[str, str]


class PlaylistDynamicResult(TypedDict, total=False):
    """``client.playlist.dynamic()`` 的返回。"""

    code: int
    commentCount: int
    shareCount: int
    playCount: int
    bookedCount: int
    subscribed: bool
    remarkName: str | None
    followed: bool
    gradeStatus: str | None
    remixVideo: Any


class PlaylistResult(TypedDict):
    """``client.playlist.get()`` 的返回：歌单元数据 + 按歌单顺序排列的完整歌曲。"""

    playlist: Playlist
    tracks: list[Song]
    track_offset: int
    tracks_truncated: bool


class PlaylistCategoriesResult(TypedDict, total=False):
    """``client.playlist.categories()`` 的返回。"""

    code: int
    banners: list[dict[str, Any]]
    playlists: list[Playlist]
    playlistIds: list[int]
    highQuality: dict[str, Any]
    algMap: dict[str, Any]


class HighQualityPlaylistsResult(TypedDict, total=False):
    """``client.playlist.high_quality()`` 的返回。"""

    code: int
    playlists: list[Playlist]
    more: bool
    lasttime: int
    total: int
