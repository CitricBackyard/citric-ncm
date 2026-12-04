"""异常层级。

所有接口相关的失败都是 :class:`NcmError`，调用方一处 ``except`` 就能兜住，再按
:attr:`NcmError.type` / :attr:`NcmError.retryable` 分流。参数写错（不认识的搜索类型、
负的 ``limit``）仍然抛 :class:`ValueError`：那是调用方的代码问题，不该和
"网易那边出了状况"混在一个类型里。
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "NcmError",
    "NcmNotFoundError",
    "NcmResponseError",
    "NcmTransportError",
]

#: 风控 / 登录类错误码 -> 人话。这几个都是"请求本身没问题，但被挡住了"。
_BLOCKED_CODES: dict[int, str] = {
    -462: (
        "blocked by the NetEase risk control (usually asks for phone binding). It may clear in "
        "seconds or stick for a while; retry later or switch network egress. Rapid repeated "
        "retries only make it worse."
    ),
    -460: (
        "flagged as cheating by NetEase (usually a non-mainland / overseas egress IP); "
        "use from a normal mainland network."
    ),
    301: "login required or the session is no longer valid; log in again.",
    -447: "login session expired or kicked offline; log in again.",
    -110: "login or VIP membership required.",
}

#: 资源类错误码 -> 人话（跟风控无关，是 id 写错了）。
_RESOURCE_CODES: dict[int, str] = {
    404: "the requested resource does not exist (wrong id, or the content was deleted).",
}

#: 值得重试一次的错误码：``-462`` 有几率一次就中，退避后重试常常就过了。
_RETRY_CODES = frozenset({-462})


class NcmError(RuntimeError):
    """所有接口错误的基类。

    直接实例化表示**业务错误**：接口回了 JSON，但 ``code`` 不是成功。子类分出
    :class:`NcmTransportError`（网络层）、:class:`NcmResponseError`（响应不是 JSON 对象）
    与 :class:`NcmNotFoundError`（请求成功但资源不存在）。

    :param route: 出错时请求的路由。
    :param code: 接口返回的 ``code``；传输错误时为 ``None``。
    :param message: 接口给的原始说明；没有就留空。
    """

    type: str = "api"

    def __init__(self, route: str, code: Any = None, message: str = "") -> None:
        self.route = route
        self.code = code
        self.message = message
        super().__init__(self._describe())

    def _describe(self) -> str:
        code = self.code
        hint = _BLOCKED_CODES.get(code) if isinstance(code, int) else None
        if hint is None and isinstance(code, int):
            hint = _RESOURCE_CODES.get(code)
        detail = self.message or hint or "the API gave no reason"
        return f"NetEase API {self.route} failed (code={code}): {detail}"

    @property
    def retryable(self) -> bool:
        """换个时间再发一次有没有意义（只有 ``-462`` 算）。"""

        return self.code in _RETRY_CODES


class NcmTransportError(NcmError):
    """请求没发出去或没收到响应：连接被重置、超时、DNS 失败。可以退避重试。"""

    type = "transport"

    def _describe(self) -> str:
        return f"NetEase API {self.route} failed (transport): {self.message}"

    @property
    def retryable(self) -> bool:
        return True


class NcmResponseError(NcmError):
    """收到了响应，但不是 JSON 对象。``status`` 是 HTTP 状态码。

    404 基本是路由写错了（或接口已下线）；5xx 是网关那边的问题，算可重试。
    """

    type = "response"

    def __init__(self, route: str, status: int | None, message: str = "") -> None:
        self.status = status
        super().__init__(route, None, message)

    def _describe(self) -> str:
        if self.status == 404:
            reason = "HTTP 404: the route may not exist or may be offline"
        elif self.status is None:
            reason = "response is not a JSON object"
        else:
            reason = f"HTTP {self.status}: response is not a JSON object"
        return f"NetEase API {self.route} failed ({reason}): {self.message}"

    @property
    def retryable(self) -> bool:
        return isinstance(self.status, int) and self.status >= 500


class NcmNotFoundError(NcmError, LookupError):
    """接口正常回答了，但要的歌 / 歌单 / 专辑不存在（id 写错或已删除）。

    同时是 :class:`LookupError`，批量处理时可以单独跳过。
    """

    type = "not_found"

    def _describe(self) -> str:
        return self.message or f"NetEase API {self.route} found no matching content"
