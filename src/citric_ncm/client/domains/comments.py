"""评论接口。"""

from __future__ import annotations

from typing import cast

from ..._validation import limit as _limit
from ..._validation import offset as _offset
from ...types import CommentCarouselResult, CommentsResult, CommentType
from .._helpers import _COMMENT_TYPES, _dict_entries, _normalise_type, _numeric_id
from .._protocol import _ClientProtocol
from .._routes import COMMENTS_CAROUSEL, COMMENTS_HOT, COMMENTS_LATEST


class CommentsApi:
    """``client.comments`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def carousel(
        self,
        song_id: int | str,
        *,
        cursor: int = 1,
    ) -> CommentCarouselResult:
        """歌曲上下文的热门评论轮播；``cursor`` 用于翻页。

        返回的评论可能来自其他歌曲，``songId`` 只是轮播的上下文种子。
        条目是裁剪过的 ``CarouselComment``，不是完整 ``Comment``。
        """

        numeric_id = _numeric_id(song_id, name="song_id")
        start = _offset(cursor, name="cursor")
        body = await self._client.request(
            COMMENTS_CAROUSEL,
            {"songId": numeric_id, "cursor": start},
        )
        return cast("CommentCarouselResult", body)

    async def get(
        self,
        resource_id: int | str,
        *,
        resource_type: CommentType = "song",
        limit: int = 20,
        offset: int = 0,
    ) -> CommentsResult:
        """评论：热评与按时间倒序的最新评论。"""

        type_key = _normalise_type(resource_type, _COMMENT_TYPES, name="resource_type")
        template = _COMMENT_TYPES[type_key]

        numeric_id = _numeric_id(resource_id, name="resource_id")
        rid = template.format(id=numeric_id)
        count = _limit(limit)
        start = _offset(offset)

        hot_body = await self._client.request(
            COMMENTS_HOT.format(rid=rid),
            {"rid": numeric_id, "limit": count, "offset": start},
        )
        latest_body = await self._client.request(
            COMMENTS_LATEST.format(rid=rid),
            {"rid": numeric_id, "limit": count, "offset": start},
        )
        hot = _dict_entries(hot_body, "hotComments")
        latest = _dict_entries(latest_body, "comments")
        total = latest_body.get("total")
        if total is None:
            total = hot_body.get("total")
        return cast(
            "CommentsResult",
            {
                "type": type_key,
                "resource_id": resource_id,
                "total": total,
                "offset": start,
                "more": latest_body.get("more"),
                "hot": hot,
                "latest": latest,
            },
        )
