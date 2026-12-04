"""歌手相关类型。"""

from __future__ import annotations

from typing import TypedDict

from .common import Song

__all__ = ["ArtistSongsResult", "ArtistSongsV2Result"]


class ArtistSongsResult(TypedDict, total=False):
    """``client.artist.songs()`` 的返回。"""

    songs: list[Song]
    total: int
    more: bool
    code: int


class ArtistSongsV2Result(TypedDict, total=False):
    """``client.artist.songs_v2()`` 的返回。"""

    songs: list[Song]
    total: int
    more: bool
    code: int
