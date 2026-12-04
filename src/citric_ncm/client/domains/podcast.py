"""播客电台与节目接口。"""

from __future__ import annotations

from typing import cast

from ..._validation import limit as _limit
from ..._validation import offset as _offset
from ...types import (
    PodcastCategoriesResult,
    PodcastProgramsResult,
    PodcastResult,
    ProgramResult,
)
from .._helpers import _numeric_id
from .._protocol import _ClientProtocol
from .._routes import (
    PODCAST_CATEGORIES,
    PODCAST_DETAIL,
    PODCAST_PROGRAM,
    PODCAST_PROGRAMS,
)


class PodcastApi:
    """``client.podcast`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def get(self, podcast_id: int | str) -> PodcastResult:
        """播客电台详情；参数用 ``id``，不是 ``radioId``。"""

        numeric_id = _numeric_id(podcast_id, name="podcast_id")
        body = await self._client.request(PODCAST_DETAIL, {"id": numeric_id})
        return cast("PodcastResult", body)

    async def categories(self) -> PodcastCategoriesResult:
        """播客分类列表；不含热门的分类。"""

        body = await self._client.request(PODCAST_CATEGORIES, {})
        return cast("PodcastCategoriesResult", body)

    async def programs(
        self,
        podcast_id: int | str,
        *,
        limit: int = 30,
        offset: int = 0,
        asc: bool = False,
    ) -> PodcastProgramsResult:
        """按电台取节目列表，返回 ``count`` / ``more`` / ``programs``。

        ``asc=True`` 按创建时间正序；默认倒序。
        """

        numeric_id = _numeric_id(podcast_id, name="podcast_id")
        if not isinstance(asc, bool):
            raise TypeError(f"asc must be a bool, got {type(asc).__name__}")
        body = await self._client.request(
            PODCAST_PROGRAMS,
            {
                "radioId": numeric_id,
                "limit": _limit(limit),
                "offset": _offset(offset),
                "asc": asc,
            },
        )
        return cast("PodcastProgramsResult", body)

    async def program(self, program_id: int | str) -> ProgramResult:
        """单集节目详情，返回 ``program``。"""

        numeric_id = _numeric_id(program_id, name="program_id")
        body = await self._client.request(PODCAST_PROGRAM, {"id": numeric_id})
        return cast("ProgramResult", body)
