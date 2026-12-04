"""登录态维护。"""

from __future__ import annotations

from typing import cast

from ...types import TokenRefreshResult
from .._protocol import _ClientProtocol

_DEFAULT_OS = "pc"
_DEFAULT_APPVER = "2.10.13"


class AuthApi:
    """``client.auth`` 领域。"""

    def __init__(self, client: _ClientProtocol) -> None:
        self._client = client

    async def refresh(self) -> TokenRefreshResult:
        """续期 ``MUSIC_U``，成功后会吸收新的 ``MUSIC_U`` / ``__csrf``。

        刷新接口要求登录态，并且需要 ``os`` / ``appver`` cookie；缺失时补上
        ``os=pc``、``appver=2.10.13``，已有值不覆盖。
        """

        cookies = self._client.cookies
        cookies.setdefault("os", _DEFAULT_OS)
        cookies.setdefault("appver", _DEFAULT_APPVER)
        body = await self._client.request("/api/login/token/refresh", {})
        return cast("TokenRefreshResult", body)
