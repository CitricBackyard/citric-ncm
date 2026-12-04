"""领域 facade 需要的客户端能力。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol


class _ClientProtocol(Protocol):
    cookies: dict[str, str]

    async def request(self, route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]: ...
