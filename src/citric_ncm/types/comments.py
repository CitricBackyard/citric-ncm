"""评论相关类型。"""

from __future__ import annotations

from typing import Literal, TypedDict

from .common import Comment

#: ``client.comments.get(type=...)`` 认的值。
CommentType = Literal["song", "album", "playlist", "mv", "program"]

__all__ = ["CommentCarouselData", "CommentCarouselResult", "CommentType", "CommentsResult"]


class CommentCarouselData(TypedDict, total=False):
    cursor: int | str | None
    hasMore: bool
    comments: list[Comment]


class CommentCarouselResult(TypedDict, total=False):
    """``client.comments.carousel()`` 的返回。"""

    code: int
    data: CommentCarouselData
    message: str


class CommentsResult(TypedDict):
    """``client.comments.get()`` 的返回：热评与按时间倒序的最新评论。"""

    type: CommentType
    resource_id: int | str
    total: int | None
    offset: int
    more: bool | None
    hot: list[Comment]
    latest: list[Comment]
