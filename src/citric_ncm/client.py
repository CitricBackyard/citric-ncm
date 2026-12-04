"""网易云 web 接口客户端。

所有请求都走 ``/weapi/`` 加密通道（见 :mod:`citric_ncm.crypto`）：明文 ``/api/`` 能不能用
按路由而异，而加密通道上同名功能都正常，所以统一走加密通道，不按路由猜。

客户端只做 HTTP 与编排，不读配置文件、不写用户目录。cookie 是内存里的一份字典：
构造时传入，之后服务端下发的新字段会被合并进来；需要持久化的调用方在请求结束后
用 :meth:`NcmClient.cookie_snapshot` 取走即可。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from typing import Any

from curl_cffi import requests as cffi_requests
from curl_cffi.requests.exceptions import RequestException

from . import crypto
from ._internal import PacingLimiter
from .config import NcmConfig
from .errors import NcmError, NcmNotFoundError, NcmResponseError, NcmTransportError

logger = logging.getLogger(__name__)

__all__ = [
    "DOMAIN",
    "NcmClient",
    "NcmError",
    "NcmNotFoundError",
    "NcmResponseError",
    "NcmTransportError",
]

#: 接口基址。
DOMAIN = "https://music.163.com"

#: ``request()`` 认的路由前缀：两种都剥掉，再统一拼成 ``/weapi/...``。
_ROUTE_PREFIXES = ("weapi/", "api/")

#: ``Set-Cookie`` 的属性名，不是 cookie 本身。
#: cookie jar 会把 ``PATH`` / ``DOMAIN`` 之类当成键暴露出来，不排掉就会在后续请求里
#: 被当成 cookie 发回去。
_COOKIE_ATTRIBUTES = {
    "PATH",
    "DOMAIN",
    "EXPIRES",
    "MAX-AGE",
    "SECURE",
    "HTTPONLY",
    "SAMESITE",
    "VERSION",
    "COMMENT",
    "PATH_IS_DEFAULT",
    "SECURE_IS_DEFAULT",
}


def _route_path(route: str) -> str:
    """``/api/x`` / ``/weapi/x`` / ``api/x`` -> ``x``。

    只剥 ``/api/`` 的话，``/weapi/x`` 会拼成 ``/weapi//weapi/x``，服务端回 404 HTML，
    看起来像"响应格式变了"。
    """

    path = route.strip().lstrip("/")
    for prefix in _ROUTE_PREFIXES:
        if path.startswith(prefix):
            return path[len(prefix) :]
    return path


def _backoff(base: float, total: int, left: int) -> float:
    """第 ``total - left`` 次重试的等待时间：``base`` 起，每次翻倍。"""

    return base * (2 ** (total - left - 1))


class NcmClient:
    """带节流和风控退避的异步客户端。

    - **节流**：接口本身没有限速，而网易对频率敏感，所以统一套一层最小间隔。
    - **退避**：``-462`` 是风控，可能一闪而过也可能粘一阵，按指数退避再来一两次；
      网络层失败另有一份额度，两者不互相挤占。
    - **cookie**：服务端下发的字段（尤其 ``NMTID``）会留在内存里，后续请求带上。

    可以当异步上下文管理器用：``async with NcmClient(config) as client: ...``，
    退出时关掉会话。

    :param config: 配置；不传就用默认值。
    :param cookies: 初始 cookie，优先级高于 ``config.cookies``。
    """

    def __init__(
        self,
        config: NcmConfig | None = None,
        *,
        cookies: Mapping[str, str] | None = None,
    ) -> None:
        self.config = config if config is not None else NcmConfig()
        # 优先级：显式传入 > 配置里的 cookies
        self.cookies: dict[str, str] = {
            **{str(k): str(v) for k, v in self.config.cookies.items()},
            **{str(k): str(v) for k, v in (cookies or {}).items()},
        }
        self._limiter = PacingLimiter(self.config.min_request_interval, max_concurrency=1)
        self._session: cffi_requests.AsyncSession | None = None

    def __repr__(self) -> str:
        return f"{type(self).__name__}(timeout={self.config.timeout!r}, cookies={sorted(self.cookies)!r})"

    def cookie_snapshot(self) -> dict[str, str]:
        """返回当前 cookie 的副本，适合交给调用方自己持久化。"""

        return dict(self.cookies)

    # ---- 会话 ------------------------------------------------------------ #

    def _ensure_session(self) -> cffi_requests.AsyncSession:
        if self._session is None:
            # impersonate 打开浏览器 TLS 指纹；网易对指纹敏感，默认必须伪装。
            self._session = cffi_requests.AsyncSession(
                timeout=self.config.timeout,
                impersonate=self.config.impersonate or None,
                headers={"Referer": DOMAIN, "Origin": DOMAIN},
            )
        return self._session

    async def __aenter__(self) -> NcmClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.close()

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
        return self.cookies.get("__csrf", "")

    def _absorb_cookies(self, response: Any) -> None:
        """收下响应里的 ``Set-Cookie``（``NMTID`` 就靠这个传下去）。"""

        jar = getattr(response, "cookies", None)
        if jar is None:
            return
        try:
            items = jar.items() if hasattr(jar, "items") else []
        except Exception:  # pragma: no cover - 不同版本的 cookie jar 行为不一致
            return

        for name, value in items:
            name, value = str(name), str(value)
            if not name or not value or name.upper() in _COOKIE_ATTRIBUTES:
                continue
            self.cookies[name] = value

    # ---- 请求 ------------------------------------------------------------ #

    async def request(self, route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """发一个 weapi 请求，返回响应 body（JSON 对象）。

        ``route`` 写接口路径，``/api/song/lyric`` 与 ``/weapi/song/lyric`` 都认，统一发到
        ``/weapi/song/lyric``。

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
                cookies=dict(self.cookies),
            )
        except RequestException as exc:
            raise NcmTransportError(route, None, str(exc)) from exc

        self._absorb_cookies(response)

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
