"""歌曲与歌词相关类型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TypedDict

__all__ = ["ChorusSegment", "Lyrics", "SongChorusResult", "WordLyrics"]


class ChorusSegment(TypedDict, total=False):
    id: int
    startTime: int
    endTime: int
    ugcLocked: int


class SongChorusResult(TypedDict, total=False):
    """``client.song.chorus()`` 的返回。"""

    code: int
    chorus: list[ChorusSegment]
    data: list[ChorusSegment]


@dataclass(frozen=True, slots=True)
class Lyrics:
    """经典 LRC 歌词：``/api/song/lyric`` 的返回。

    原样文本，不解析、不截断。``raw`` 保留接口原始响应。
    """

    id: int | str
    lrc: str | None
    translation: str | None
    romaji: str | None
    raw: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class WordLyrics:
    """逐字歌词：``/api/song/lyric/v1`` 的返回。

    ``yrc`` / ``yrc_translation`` 是逐字文本；某些歌曲没有逐字数据，字段会是
    ``None``。``raw`` 保留 v1 接口的原始响应。
    """

    id: int | str
    lrc: str | None
    translation: str | None
    romaji: str | None
    yrc: str | None
    yrc_translation: str | None
    raw: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)
