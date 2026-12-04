"""API mixin 需要的客户端能力。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from ..types import Song


class _ClientProtocol(Protocol):
    async def request(self, route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]: ...

    async def _songs_by_id(self, song_ids: list[int]) -> list[Song]: ...
