"""歌曲与歌词相关类型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = ["Lyrics"]


@dataclass(frozen=True, slots=True)
class Lyrics:
    """歌词：原样 LRC 文本，不解析、不截断。

    ``yrc`` / ``yrc_translation`` 只有 ``word_by_word=True`` 时才有值。
    ``raw`` / ``raw_v1`` 保留接口的原始响应，需要其它字段时直接用它们。
    """

    id: int | str
    lrc: str | None
    translation: str | None
    romaji: str | None
    yrc: str | None = None
    yrc_translation: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)
    raw_v1: dict[str, Any] | None = field(default=None, repr=False, compare=False)
