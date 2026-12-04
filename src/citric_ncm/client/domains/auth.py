"""登录态维护。"""

from __future__ import annotations

from typing import cast

from ...types import TokenRefreshResult
from .._helpers import COOKIE_DOMAIN
from .._protocol import _ClientProtocol
from .._routes import AUTH_TOKEN_REFRESH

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
        for name, value in (("os", _DEFAULT_OS), ("appver", _DEFAULT_APPVER)):
            if not cookies.get(name):
                cookies.set(name, value, domain=COOKIE_DOMAIN)
        body = await self._client.request(AUTH_TOKEN_REFRESH, {})
        return cast("TokenRefreshResult", body)
