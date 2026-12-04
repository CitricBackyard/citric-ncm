"""歌单相关类型。"""

from __future__ import annotations

from typing import Any, TypedDict

from .common import Playlist, Song

__all__ = [
    "HighQualityPlaylistsResult",
    "PlaylistCategoriesResult",
    "PlaylistResult",
]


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
