"""歌手相关类型。"""

from __future__ import annotations

from typing import TypedDict

from .common import Song

__all__ = ["ArtistSongsLegacyResult", "ArtistSongsResult"]


class ArtistSongsResult(TypedDict, total=False):
    """``client.artist.songs()``（v2 接口）的返回。"""

    songs: list[Song]
    total: int
    more: bool
    code: int


class ArtistSongsLegacyResult(TypedDict, total=False):
    """``client.artist.songs_legacy()``（v1 接口）的返回。"""

    songs: list[Song]
    total: int
    more: bool
    code: int
