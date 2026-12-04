"""发现页与推荐接口。"""

from __future__ import annotations

from typing import cast

from ..._validation import limit as _limit
from ...types import (
    NewSongEntry,
    Playlist,
    PrivateRadioResult,
    RecentPlaysResult,
)
from .._helpers import _dict_entries
from .._protocol import _ClientProtocol
from .._routes import (
    DISCOVERY_NEW_SONGS,
    DISCOVERY_PRIVATE_RADIO,
    DISCOVERY_RECENT_PLAYS,
    DISCOVERY_RECOMMENDED_PLAYLISTS,
)


class DiscoveryApi:
    """``client.discovery`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def private_radio(self, *, image_fm: bool = True) -> PrivateRadioResult:
        """私人 FM 推荐曲目；登录后内容会随账号变化。"""

        body = await self._client.request(
            DISCOVERY_PRIVATE_RADIO,
            {"imageFm": 1 if image_fm else 0},
        )
        return cast("PrivateRadioResult", body)

    async def recent_plays(self, *, limit: int = 30) -> RecentPlaysResult:
        """最近播放；匿名请求通常只得到空数据，需要登录 cookie。"""

        count = _limit(limit)
        body = await self._client.request(DISCOVERY_RECENT_PLAYS, {"limit": count})
        return cast("RecentPlaysResult", body)

    async def recommended_playlists(self, *, limit: int = 10) -> list[Playlist]:
        """推荐歌单。"""

        count = _limit(limit)
        body = await self._client.request(
            DISCOVERY_RECOMMENDED_PLAYLISTS,
            {"limit": count, "total": True, "n": 1000},
        )
        return [cast("Playlist", entry) for entry in _dict_entries(body, "result")]

    async def new_songs(self, *, limit: int = 10) -> list[NewSongEntry]:
        """推荐新歌。"""

        count = _limit(limit)
        body = await self._client.request(DISCOVERY_NEW_SONGS, {"limit": count})
        return [cast("NewSongEntry", entry) for entry in _dict_entries(body, "result")]
