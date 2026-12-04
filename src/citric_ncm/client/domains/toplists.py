"""榜单接口。"""

from __future__ import annotations

from typing import cast

from ...types import ToplistsResult, ToplistsV2Result
from .._protocol import _ClientProtocol


class ToplistsApi:
    """``client.toplists`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def get(self) -> ToplistsResult:
        """所有排行榜（接口原始响应）。"""

        body = await self._client.request("/api/toplist", {})
        return cast("ToplistsResult", body)

    async def v2(self) -> ToplistsV2Result:
        """新版榜单聚合（``/api/toplist/detail/v2``），按分组返回榜单和前三首。"""

        body = await self._client.request("/api/toplist/detail/v2", {})
        return cast("ToplistsV2Result", body)
