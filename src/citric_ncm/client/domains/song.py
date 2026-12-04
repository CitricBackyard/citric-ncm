"""歌曲详情、歌词与播放地址。"""

from __future__ import annotations

import json
from typing import Any, cast

from ...errors import NcmNotFoundError, NcmResponseError
from ...types import Lyrics, Song, SongURL
from .._helpers import _dict_entries, _lyric_text, _numeric_id
from .._protocol import _ClientProtocol


class SongApi:
    """``client.song`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def get(self, song_id: int | str) -> Song:
        """歌曲详情（完整原始条目）。"""

        numeric_id = _numeric_id(song_id, name="song_id")
        route = "/api/v3/song/detail"
        body = await self._client.request(route, {"c": json.dumps([{"id": numeric_id}])})
        songs = _dict_entries(body, "songs")
        if not songs:
            raise NcmNotFoundError(route, message=f"song {song_id} not found")
        return cast("Song", songs[0])

    async def lyrics(
        self,
        song_id: int | str,
        *,
        word_by_word: bool = False,
    ) -> Lyrics:
        """原样 LRC 文本，不解析、不截断。

        ``word_by_word=True`` 时多打一次 ``/api/song/lyric/v1``，额外返回逐字歌词
        ``yrc`` 与 ``yrc_translation``。``lrc`` 仍取老接口。
        """

        numeric_id = _numeric_id(song_id, name="song_id")
        body = await self._client.request(
            "/api/song/lyric",
            {"id": str(numeric_id), "lv": -1, "kv": -1, "tv": -1, "rv": -1},
        )
        yrc = None
        yrc_translation = None
        v1: dict[str, Any] | None = None
        if word_by_word:
            v1 = await self._client.request(
                "/api/song/lyric/v1",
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
            yrc = _lyric_text(v1, "yrc")
            yrc_translation = _lyric_text(v1, "ytlrc")

        return Lyrics(
            id=song_id,
            lrc=_lyric_text(body, "lrc"),
            translation=_lyric_text(body, "tlyric"),
            romaji=_lyric_text(body, "romalrc"),
            yrc=yrc,
            yrc_translation=yrc_translation,
            raw=body,
            raw_v1=v1,
        )

    async def url(
        self,
        song_id: int | str,
        *,
        level: str = "standard",
    ) -> SongURL:
        """播放直链（返回 ``data[0]`` 的完整条目）。

        能拿到哪一档取决于账号与歌曲的 ``fee``。``fee`` 非 0 的歌在匿名态下
        ``url`` 是 ``None``，这是接口的正常行为。
        """

        numeric_id = _numeric_id(song_id, name="song_id")
        route = "/api/song/enhance/player/url/v1"
        body = await self._client.request(
            route,
            {"ids": f"[{numeric_id}]", "level": level, "encodeType": "flac"},
        )
        data = body.get("data")
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            raise NcmResponseError(route, None, "response contains no data entry")
        return cast("SongURL", data[0])
