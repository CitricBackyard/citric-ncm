"""榜单接口。"""

from __future__ import annotations

from typing import cast

from ...types import ToplistsGroupedResult, ToplistsResult
from .._protocol import _ClientProtocol


class ToplistsApi:
    """``client.toplists`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def get(self) -> ToplistsResult:
        """所有排行榜（接口原始响应）。"""

        body = await self._client.request("/api/toplist", {})
        return cast("ToplistsResult", body)

    async def grouped(self) -> ToplistsGroupedResult:
        """按分类分组的榜单聚合，含每榜前三首。"""

        body = await self._client.request("/api/toplist/detail/v2", {})
        return cast("ToplistsGroupedResult", body)
