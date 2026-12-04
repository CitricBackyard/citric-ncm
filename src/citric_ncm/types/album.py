"""专辑相关类型。"""

from __future__ import annotations

from typing import TypedDict

from .common import Album, Song

__all__ = ["AlbumResult"]


class AlbumResult(TypedDict):
    """``client.album.get()`` 的返回：专辑元数据 + 完整歌曲。"""

    album: Album
    songs: list[Song]
    songs_truncated: bool
