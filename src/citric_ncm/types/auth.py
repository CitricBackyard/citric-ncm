"""登录态相关类型。"""

from __future__ import annotations

from typing import TypedDict

__all__ = ["TokenRefreshResult"]


class TokenRefreshResult(TypedDict, total=False):
    """``client.auth.refresh()`` 的原始响应。"""

    code: int
    message: str
    msg: str
