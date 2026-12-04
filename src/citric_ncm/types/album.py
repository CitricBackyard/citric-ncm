"""专辑相关类型。"""

from __future__ import annotations

from typing import Any, TypedDict

from .common import Album, Song

__all__ = ["AlbumDynamicResult", "AlbumResult"]


class AlbumResult(TypedDict):
    """``client.album.get()`` 的返回：专辑元数据 + 完整歌曲。"""

    album: Album
    songs: list[Song]
    songs_truncated: bool


class AlbumDynamicResult(TypedDict, total=False):
    """``client.album.dynamic()`` 的返回。"""

    code: int
    onSale: bool
    albumGameInfo: Any
    commentCount: int
    likedCount: int
    shareCount: int
    isSub: bool
    subTime: int
    subCount: int
