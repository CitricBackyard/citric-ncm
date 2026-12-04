"""客户端的传输层：会话、cookie、节流、重试与 weapi 请求。"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from copy import copy
from http.cookiejar import CookieJar
from typing import Any

from curl_cffi import requests as cffi_requests
from curl_cffi.requests.cookies import Cookies, CookieTypes
from curl_cffi.requests.exceptions import RequestException

from .. import crypto
from .._pacing import PacingLimiter
from ..config import NcmConfig
from ..errors import NcmError, NcmResponseError, NcmTransportError
from ._helpers import COOKIE_DOMAIN, DOMAIN, _backoff, _route_path

logger = logging.getLogger(__name__)


def _copy_jar(source: Cookies) -> Cookies:
    """复制 jar 和 Cookie 对象，避免 snapshot 与 client 共享可变 Cookie。"""

    target = Cookies()
    for cookie in source.jar:
        target.jar.set_cookie(copy(cookie))
    return target


def _cookie_jar(value: CookieTypes | None) -> Cookies:
    """把支持的类型统一成 jar；纯 kv 挂到默认域，带属性的对象保留属性。"""

    if value is None:
        return Cookies()
    if isinstance(value, Cookies):
        return _copy_jar(value)
    if isinstance(value, CookieJar):
        return _copy_jar(Cookies(value))
    jar = Cookies()
    for name, cookie_value in value.items() if isinstance(value, dict) else value:
        jar.set(str(name), str(cookie_value), domain=COOKIE_DOMAIN)
    return jar


class _ClientCore:
    """传输、cookie 与重试逻辑，不含具体接口方法。"""

    def __init__(
        self,
        config: NcmConfig | None = None,
        *,
        cookies: CookieTypes | None = None,
    ) -> None:
        self.config = config if config is not None else NcmConfig()
        self._cookies = _cookie_jar(self.config.cookies)
        if cookies is not None:
            self._cookies.update(_cookie_jar(cookies))
        self._limiter = PacingLimiter(
            self.config.min_request_interval,
            self.config.max_concurrency,
        )
        self._session: cffi_requests.AsyncSession | None = None

    @property
    def cookies(self) -> Cookies:
        """当前 cookie jar；属性（domain/path/expiry 等）会保留。"""

        return self._cookies

    def __repr__(self) -> str:
        return f"{type(self).__name__}(timeout={self.config.timeout!r}, cookies={sorted(self.cookies)!r})"

    def cookie_snapshot(self) -> Cookies:
        """返回带属性的 cookie jar 深拷贝。"""

        return _copy_jar(self.cookies)

    # ---- 会话 ------------------------------------------------------------ #

    def _ensure_session(self) -> cffi_requests.AsyncSession:
        if self._session is None:
            # impersonate 打开浏览器 TLS 指纹；网易对指纹敏感，默认必须伪装。
            # 与 session 共享同一个 CookieJar：Set-Cookie 的域/path/过期属性由 curl 维护。
            self._session = cffi_requests.AsyncSession(
                timeout=self.config.timeout,
                impersonate=self.config.impersonate or None,
                max_clients=self.config.max_concurrency,
                cookies=self.cookies.jar,
                headers={"Referer": DOMAIN, "Origin": DOMAIN},
            )
        return self._session

    async def close(self) -> None:
        """关掉底层会话；重复调用是安全的。"""

        session, self._session = self._session, None
        if session is not None:
            await self._close_session(session)

    async def _close_session(self, session: cffi_requests.AsyncSession) -> None:
        """关掉底层会话（测试可以覆盖这个方法）。"""

        try:
            await session.close()
        except Exception as exc:  # pragma: no cover - 关闭失败不该盖住真正的错误
            logger.debug("failed to close the NCM session: %s", exc)

    @property
    def _csrf(self) -> str:
        return self.cookies.get("__csrf") or ""

    # ---- 底层请求 -------------------------------------------------------- #

    async def request(self, route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """发一个 weapi 请求，返回响应 body（JSON 对象）。

        ``route`` 写接口路径，``/api/song/lyric`` 与 ``/weapi/song/lyric`` 都认，统一发到
        ``/weapi/song/lyric``。高层方法都建在这个方法上；需要接口的完整原始响应时直接
        用它。

        失败一律抛 :class:`NcmError` 家族：业务错误、网络层失败
        （:class:`NcmTransportError`）、非 JSON 响应（:class:`NcmResponseError`）。
        ``-462`` 风控与网络层失败会按配置退避重试，额度分开算
        （``max_retries`` / ``transport_retries``）。
        """

        url = f"{DOMAIN}/weapi/{_route_path(route)}"
        payload = dict(data or {})

        # 风控（-462）与传输层失败各有一份重试额度：-462 可能粘一阵，要退避得久；
        # 连接抖动则是一过性的，短退避就够，两者不该互相挤占次数。
        risk_left = self.config.max_retries
        transport_left = self.config.transport_retries
        while True:
            # 每次尝试都重新取 csrf：响应里的 Set-Cookie 可能已经换了一个。
            payload["csrf_token"] = self._csrf
            try:
                async with self._limiter:
                    body = await self._post_once(url, route, payload)
            except NcmError as exc:
                if not exc.retryable or transport_left <= 0:
                    raise
                transport_left -= 1
                delay = _backoff(
                    self.config.transport_backoff,
                    self.config.transport_retries,
                    transport_left,
                )
                logger.debug("%s failed at the transport layer, retrying in %.1fs", route, delay)
            else:
                code = body.get("code")
                if code in (200, 201) or code is None:
                    return body
                error = NcmError(route, code, str(body.get("message") or body.get("msg") or ""))
                if not error.retryable or risk_left <= 0:
                    raise error
                risk_left -= 1
                delay = _backoff(self.config.retry_backoff, self.config.max_retries, risk_left)
                logger.debug("route %s returned %s, retrying in %.1fs", route, code, delay)
            await asyncio.sleep(delay)

    async def _post_once(self, url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        session = self._ensure_session()
        try:
            response = await session.post(
                url,
                data=crypto.encrypt(payload),
            )
        except RequestException as exc:
            raise NcmTransportError(route, None, str(exc)) from exc

        # 网易回的是 text/plain，不能按 content-type 判断，直接试着解析。
        status = getattr(response, "status_code", None)
        try:
            body = response.json()
        except Exception as exc:
            snippet = (response.text or "")[:200]
            raise NcmResponseError(route, status, f"response starts with: {snippet!r}") from exc

        if not isinstance(body, dict):
            raise NcmResponseError(route, status, f"got a {type(body).__name__}")
        return body
