"""发现页与推荐相关类型。"""

from __future__ import annotations

from typing import Any, TypedDict

from .common import Song

__all__ = [
    "PrivateRadioResult",
    "RecentPlayResource",
    "RecentPlaysData",
    "RecentPlaysResult",
]


class PrivateRadioResult(TypedDict, total=False):
    """``client.discovery.private_radio()`` 的返回。"""

    code: int
    data: list[Song]
    tag: str | None
    popAdjust: bool
    extTransMap: dict[str, Any] | None


class RecentPlayResource(TypedDict, total=False):
    id: int | str
    name: str
    type: str
    picUrl: str
    playCount: int
    trackCount: int


class RecentPlaysData(TypedDict, total=False):
    title: str | None
    resources: list[RecentPlayResource] | None


class RecentPlaysResult(TypedDict, total=False):
    """``client.discovery.recent_plays()`` 的返回。"""

    code: int
    data: RecentPlaysData
    message: str
