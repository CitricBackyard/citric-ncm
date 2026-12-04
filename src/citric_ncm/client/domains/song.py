"""歌曲详情、歌词与播放地址。"""

from __future__ import annotations

import json
from typing import cast

from ...errors import NcmNotFoundError, NcmResponseError
from ...types import Lyrics, Song, SongChorusResult, SongURL, WordLyrics
from .._helpers import _dict_entries, _lyric_text, _numeric_id
from .._protocol import _ClientProtocol
from .._routes import SONG_CHORUS, SONG_DETAIL, SONG_LYRICS, SONG_URL, SONG_WORD_LYRICS

_SONG_LEVELS = frozenset({"standard", "higher", "exhigh", "lossless", "hires", "jyeffect", "sky", "jymaster"})


class SongApi:
    """``client.song`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def get(self, song_id: int | str) -> Song:
        """歌曲详情（完整原始条目）。"""

        numeric_id = _numeric_id(song_id, name="song_id")
        route = SONG_DETAIL
        body = await self._client.request(route, {"c": json.dumps([{"id": numeric_id}])})
        songs = _dict_entries(body, "songs")
        if not songs:
            raise NcmNotFoundError(route, message=f"song {song_id} not found")
        return cast("Song", songs[0])

    async def lyrics(self, song_id: int | str) -> Lyrics:
        """经典 LRC 歌词（``/api/song/lyric``），原样文本，不解析、不截断。"""

        numeric_id = _numeric_id(song_id, name="song_id")
        body = await self._client.request(
            SONG_LYRICS,
            {"id": str(numeric_id), "lv": -1, "kv": -1, "tv": -1, "rv": -1},
        )
        return Lyrics(
            id=numeric_id,
            lrc=_lyric_text(body, "lrc"),
            translation=_lyric_text(body, "tlyric"),
            romaji=_lyric_text(body, "romalrc"),
            raw=body,
        )

    async def word_lyrics(self, song_id: int | str) -> WordLyrics:
        """逐字歌词（``/api/song/lyric/v1``）。

        某些歌曲没有逐字数据，``yrc`` / ``yrc_translation`` 会是 ``None``。
        """

        numeric_id = _numeric_id(song_id, name="song_id")
        body = await self._client.request(
            SONG_WORD_LYRICS,
            {
                "id": str(numeric_id),
                "cp": False,
                "lv": 0,
                "tv": 0,
                "rv": 0,
                "kv": 0,
                "yv": 0,
                "ytv": 0,
                "yrv": 0,
            },
        )
        return WordLyrics(
            id=numeric_id,
            lrc=_lyric_text(body, "lrc"),
            translation=_lyric_text(body, "tlyric"),
            romaji=_lyric_text(body, "romalrc"),
            yrc=_lyric_text(body, "yrc"),
            yrc_translation=_lyric_text(body, "ytlrc"),
            raw=body,
        )

    async def chorus(self, song_id: int | str) -> SongChorusResult:
        """副歌时间段（毫秒），返回 ``chorus`` / ``data`` 两个同源列表。"""

        numeric_id = _numeric_id(song_id, name="song_id")
        body = await self._client.request(
            SONG_CHORUS,
            {"ids": f"[{numeric_id}]"},
        )
        return cast("SongChorusResult", body)

    async def url(
        self,
        song_id: int | str,
        *,
        level: str = "standard",
    ) -> SongURL:
        """播放直链（返回 ``data[0]`` 的完整条目）。

        可用档位：``standard`` / ``higher`` / ``exhigh`` / ``lossless`` / ``hires`` /
        ``jyeffect`` / ``sky`` / ``jymaster``。匿名态或版权限制下，服务端可能降级或
        把 ``url`` / ``code`` 标成不可用；这些字段已在 ``SongURL`` 中允许 ``None``。
        """

        if not isinstance(level, str):
            raise TypeError(f"level must be a string, got {type(level).__name__}")
        normalized_level = level.strip().lower()
        if normalized_level not in _SONG_LEVELS:
            allowed = " / ".join(sorted(_SONG_LEVELS))
            raise ValueError(f"level must be one of {allowed}, got {level!r}")

        numeric_id = _numeric_id(song_id, name="song_id")
        route = SONG_URL
        body = await self._client.request(
            route,
            {"ids": f"[{numeric_id}]", "level": normalized_level, "encodeType": "flac"},
        )
        data = body.get("data")
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            raise NcmResponseError(route, None, "response contains no data entry")
        return cast("SongURL", data[0])
