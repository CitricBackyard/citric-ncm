"""榜单接口。"""

from __future__ import annotations

from typing import cast

from ...types import ToplistsGroupsResult, ToplistsResult
from .._protocol import _ClientProtocol
from .._routes import TOPLISTS, TOPLISTS_GROUPS


class ToplistsApi:
    """``client.toplists`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def get(self) -> ToplistsResult:
        """所有排行榜（接口原始响应）。"""

        body = await self._client.request(TOPLISTS, {})
        return cast("ToplistsResult", body)

    async def groups(self) -> ToplistsGroupsResult:
        """按分类分组的榜单聚合，含榜单曲目与排名。"""

        body = await self._client.request(TOPLISTS_GROUPS, {})
        return cast("ToplistsGroupsResult", body)
