"""``NcmClient`` 的离线测试（不联网）。

盯住这几点：
  - 请求要带 ``csrf_token``、URL 要改写成 ``/weapi/``；
  - cookie jar 由 curl_cffi 维护，客户端只共享同一个 jar；
  - **不能按 content-type 判断 JSON**（网易回的是 text/plain）；
  - ``-462`` 要退避重试，``-110`` 这种业务错误不该重试；
  - cookie 只在内存里，不读写磁盘。
"""

from __future__ import annotations

import asyncio
from http.cookiejar import CookieJar
from typing import Any

import pytest
from curl_cffi.requests.cookies import Cookies

from citric_ncm.client import NcmClient, NcmError, NcmResponseError, NcmTransportError
from citric_ncm.client._core import _cookie_jar
from citric_ncm.config import NcmConfig


class _FakeResponse:
    def __init__(
        self,
        payload: Any,
        *,
        status: int = 200,
        raw: str | None = None,
    ):
        self._payload = payload
        self.status_code = status
        self.text = raw if raw is not None else "{}"

    def json(self) -> Any:
        if self._payload is _NOT_JSON:
            raise ValueError("not JSON")
        return self._payload


_NOT_JSON = object()


class _RecordingClient(NcmClient):
    """把 ``_post_once`` 换掉，只观察客户端自己的编排逻辑。"""

    def __init__(self, *responses: Any, **kwargs: Any) -> None:
        super().__init__(NcmConfig(min_request_interval=0, **kwargs))
        self._responses = list(responses)
        self.posts: list[tuple[str, dict[str, Any]]] = []

    async def _post_once(self, url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.posts.append((url, payload))
        if not self._responses:
            raise AssertionError(f"got an unexpected extra request: {route}")
        return self._responses.pop(0)


class _StubSession:
    """伪装 curl_cffi 的 AsyncSession，只实现 post/close。"""

    def __init__(self, response: Any) -> None:
        self.response = response
        self.closed = False

    async def post(self, url: str, **kwargs: Any) -> Any:
        return self.response

    async def close(self) -> None:
        self.closed = True


class _SessionClient(NcmClient):
    """把会话换成替身，走 ``_ensure_session`` / ``_close_session`` 两个接缝。"""

    def __init__(self, session: Any, **kwargs: Any) -> None:
        super().__init__(NcmConfig(min_request_interval=0, **kwargs))
        self.stub = session
        self.closed_sessions: list[Any] = []

    def _ensure_session(self) -> Any:
        self._session = self.stub
        return self.stub

    async def _close_session(self, session: Any) -> None:
        self.closed_sessions.append(session)
        await session.close()


def _session_client(response: Any, **kwargs: Any) -> _SessionClient:
    return _SessionClient(_StubSession(response), **kwargs)


async def _no_sleep(seconds: float) -> None:
    return None


# --------------------------------------------------------------------------- #
# 请求编排
# --------------------------------------------------------------------------- #


async def test_rewrites_api_prefix_to_weapi() -> None:
    """``/api/...`` 要改写成 ``/weapi/...``。这套客户端只走加密通道。"""

    client = _RecordingClient({"code": 200, "ok": 1})
    await client.request("/api/cloudsearch/pc", {"s": "x"})

    url, _ = client.posts[0]
    assert url == "https://music.163.com/weapi/cloudsearch/pc"


@pytest.mark.parametrize("route", ["/api/song/lyric", "/weapi/song/lyric", "api/song/lyric", "song/lyric"])
async def test_route_prefix_is_normalised(route: str) -> None:
    """``/weapi/`` 开头也要认：只剥 ``/api/`` 会拼成 ``/weapi//weapi/...``，服务端回 404。"""

    client = _RecordingClient({"code": 200})
    await client.request(route)

    url, _ = client.posts[0]
    assert url == "https://music.163.com/weapi/song/lyric"


async def test_injects_csrf_token_from_cookies() -> None:
    client = _RecordingClient({"code": 200}, cookies={"__csrf": "abc123"})
    await client.request("/api/x", {"a": 1})

    _, payload = client.posts[0]
    assert payload["csrf_token"] == "abc123"


async def test_csrf_token_is_empty_string_without_cookies() -> None:
    client = _RecordingClient({"code": 200})
    await client.request("/api/x", {})

    _, payload = client.posts[0]
    assert payload["csrf_token"] == ""


async def test_request_accepts_none_data() -> None:
    client = _RecordingClient({"code": 200})
    result = await client.request("/api/x")

    assert result == {"code": 200}
    assert client.posts[0][1] == {"csrf_token": ""}


# --------------------------------------------------------------------------- #
# 返回码
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("code", [200, 201])
async def test_accepts_success_codes(code: int) -> None:
    client = _RecordingClient({"code": code, "data": 1})
    assert (await client.request("/api/x"))["data"] == 1


async def test_missing_code_is_treated_as_success() -> None:
    """有些接口（比如歌单曲目那种）不给 code 字段，不该因此报错。"""

    client = _RecordingClient({"songs": []})
    assert await client.request("/api/x") == {"songs": []}


async def test_business_error_raises_with_code() -> None:
    client = _RecordingClient({"code": -110, "message": "需要登录"})

    with pytest.raises(NcmError) as exc:
        await client.request("/api/song/enhance/player/url/v1")

    assert exc.value.code == -110
    assert exc.value.type == "api"
    assert exc.value.retryable is False
    assert "需要登录" in str(exc.value)


async def test_business_error_falls_back_to_hint_when_no_message() -> None:
    """``-460`` 这类码要能自己翻成人话。"""

    client = _RecordingClient({"code": -460})

    with pytest.raises(NcmError, match="cheating"):
        await client.request("/api/x")


def test_resource_error_maps_to_a_hint() -> None:
    assert "does not exist" in str(NcmError("/api/x", 404))


async def test_error_110_is_not_retried() -> None:
    """业务错误重试没意义，只会浪费时间和配额。"""

    client = _RecordingClient({"code": -110}, {"code": 200})

    with pytest.raises(NcmError):
        await client.request("/api/x")

    assert len(client.posts) == 1


# --------------------------------------------------------------------------- #
# 风控退避
# --------------------------------------------------------------------------- #


async def test_risk_control_462_is_retried_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``-462`` 是粘滞性风控，退避后重试常常就过了。"""

    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr("citric_ncm.client._core.asyncio.sleep", fake_sleep)

    client = NcmClient(NcmConfig(min_request_interval=0, max_retries=2, retry_backoff=3.0))
    responses = [{"code": -462, "message": "请绑定手机"}, {"code": 200, "data": "ok"}]

    async def fake_post(url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        return responses.pop(0)

    monkeypatch.setattr(client, "_post_once", fake_post)

    result = await client.request("/api/x")

    assert result["data"] == "ok"
    assert slept == [3.0], "第一次重试应退避 3 秒"


async def test_risk_control_462_gives_up_after_max_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("citric_ncm.client._core.asyncio.sleep", _no_sleep)

    client = NcmClient(NcmConfig(min_request_interval=0, max_retries=2, retry_backoff=1.0))
    calls = 0

    async def fake_post(url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        return {"code": -462}

    monkeypatch.setattr(client, "_post_once", fake_post)

    with pytest.raises(NcmError) as exc:
        await client.request("/api/x")

    assert exc.value.code == -462
    assert calls == 3, "max_retries=2 时总共应请求 3 次（首发 + 2 次重试）"


async def test_retry_refreshes_the_csrf_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """重试前要重新读 cookie：响应可能已经换了 __csrf。"""

    monkeypatch.setattr("citric_ncm.client._core.asyncio.sleep", _no_sleep)

    seen: list[str] = []
    client = NcmClient(
        NcmConfig(min_request_interval=0, max_retries=1, retry_backoff=0),
        cookies={"__csrf": "old"},
    )

    async def fake_post(url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        seen.append(payload["csrf_token"])
        client.cookies.set("__csrf", "new", domain=".music.163.com")
        return {"code": -462} if len(seen) == 1 else {"code": 200}

    monkeypatch.setattr(client, "_post_once", fake_post)

    assert await client.request("/api/x") == {"code": 200}
    assert seen == ["old", "new"]


async def test_backoff_doubles(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr("citric_ncm.client._core.asyncio.sleep", fake_sleep)

    client = NcmClient(NcmConfig(min_request_interval=0, max_retries=3, retry_backoff=2.0))

    async def fake_post(url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"code": -462}

    monkeypatch.setattr(client, "_post_once", fake_post)

    with pytest.raises(NcmError):
        await client.request("/api/x")

    assert slept == [2.0, 4.0, 8.0]


# --------------------------------------------------------------------------- #
# 响应解析
# --------------------------------------------------------------------------- #


async def test_parses_json_even_when_content_type_is_plain_text() -> None:
    """回归：网易回的是 ``text/plain``，按 content-type 判断会把成功当失败。"""

    body = {"code": 200, "result": {"songCount": 332}}
    client = _session_client(_FakeResponse(body, raw='{"code":200}'))

    assert await client.request("/api/x") == body


async def test_non_json_404_points_at_the_route() -> None:
    """404 HTML 基本是路由写错了：错误要说"路由可能不存在"。"""

    client = _session_client(_FakeResponse(_NOT_JSON, status=404, raw="<html>WAF</html>"))

    with pytest.raises(NcmResponseError, match="route may not exist") as exc:
        await client.request("/api/x")

    assert "<html>" in str(exc.value)
    assert exc.value.status == 404
    assert exc.value.type == "response"
    assert exc.value.retryable is False
    assert isinstance(exc.value, NcmError)


async def test_non_dict_json_raises() -> None:
    client = _session_client(_FakeResponse([1, 2, 3]))

    with pytest.raises(NcmResponseError, match="list"):
        await client.request("/api/x")


async def test_5xx_response_is_retryable() -> None:
    client = _session_client(_FakeResponse(_NOT_JSON, status=503), transport_retries=0)

    with pytest.raises(NcmResponseError) as exc:
        await client.request("/api/x")

    assert exc.value.retryable is True


class _FlakySession:
    """前 ``failures`` 次 post 抛连接错误，之后回正常响应。"""

    def __init__(self, failures: int, response: Any) -> None:
        self.failures = failures
        self.response = response
        self.posts = 0

    async def post(self, url: str, **kwargs: Any) -> Any:
        from curl_cffi.requests.exceptions import RequestException

        self.posts += 1
        if self.posts <= self.failures:
            raise RequestException("connection reset")
        return self.response

    async def close(self) -> None:
        return None


async def test_transport_error_is_an_ncm_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """网络层失败和业务错误同源：``except NcmError`` 一处兜住，再按 type 分流。"""

    monkeypatch.setattr("citric_ncm.client._core.asyncio.sleep", _no_sleep)
    session = _FlakySession(failures=99, response=None)
    client = _SessionClient(session, transport_retries=2)

    with pytest.raises(NcmTransportError, match="transport") as exc:
        await client.request("/api/x")

    assert isinstance(exc.value, NcmError)
    assert exc.value.type == "transport"
    assert exc.value.retryable is True
    assert session.posts == 3, "transport_retries=2 时总共 3 次（首发 + 2 次重试）"


async def test_transport_error_is_retried_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """连接抖动是一过性的：退避后重试，整轮批量下载不该因此中断。"""

    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr("citric_ncm.client._core.asyncio.sleep", fake_sleep)
    session = _FlakySession(failures=2, response=_FakeResponse({"code": 200, "ok": 1}))
    client = _SessionClient(session, transport_retries=2, transport_backoff=0.5)

    assert (await client.request("/api/x"))["ok"] == 1
    assert slept == [0.5, 1.0]


async def test_transport_and_risk_retries_have_separate_budgets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """一次连接抖动不该吃掉 -462 的重试额度，反之亦然。"""

    monkeypatch.setattr("citric_ncm.client._core.asyncio.sleep", _no_sleep)
    client = NcmClient(NcmConfig(min_request_interval=0, max_retries=1, transport_retries=1))
    outcomes: list[Any] = [
        NcmTransportError("/api/x", None, "reset"),
        {"code": -462},
        {"code": 200, "ok": 1},
    ]

    async def fake_post(url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(client, "_post_once", fake_post)

    assert (await client.request("/api/x"))["ok"] == 1
    assert outcomes == []


# --------------------------------------------------------------------------- #
# cookie
# --------------------------------------------------------------------------- #


async def test_session_shares_the_client_cookie_jar(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class _Session:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

        async def close(self) -> None:
            return None

    monkeypatch.setattr("citric_ncm.client._core.cffi_requests.AsyncSession", _Session)
    client = NcmClient(NcmConfig(min_request_interval=0, max_concurrency=2), cookies={"MUSIC_U": "secret"})
    client._ensure_session()

    assert captured["cookies"] is client.cookies.jar
    assert captured["max_clients"] == 2
    await client.close()


def test_cookie_jar_inputs_are_normalised() -> None:
    assert len(_cookie_jar(None)) == 0

    source = CookieJar()
    copied = _cookie_jar(source)
    assert isinstance(copied, Cookies)
    assert copied.jar is not source


def test_cookie_snapshot_keeps_attributes_and_is_a_deep_copy() -> None:
    cookies = Cookies()
    cookies.set("MUSIC_U", "secret", domain=".music.163.com", path="/", secure=True)
    client = NcmClient(cookies=cookies)

    snapshot = client.cookie_snapshot()
    snapshot_cookie = next(iter(snapshot.jar))
    snapshot_cookie.value = "changed"

    assert client.cookies["MUSIC_U"] == "secret"
    cookie = next(iter(client.cookies.jar))
    assert cookie.domain == ".music.163.com"
    assert cookie.path == "/"
    assert cookie.secure is True


def test_list_cookies_are_host_scoped() -> None:
    client = NcmClient(cookies=[("MUSIC_U", "secret")])

    cookie = next(iter(client.cookies.jar))
    assert cookie.domain == ".music.163.com"
    assert cookie.path == "/"


def test_cookie_jar_input_keeps_attributes() -> None:
    source = Cookies()
    source.set("MUSIC_U", "secret", domain=".music.163.com", path="/weapi", secure=True)

    client = NcmClient(cookies=source.jar)

    cookie = next(iter(client.cookies.jar))
    assert cookie.domain == ".music.163.com"
    assert cookie.path == "/weapi"
    assert cookie.secure is True
    assert client.cookies.jar is not source.jar


async def test_config_cookies_are_the_starting_point() -> None:
    client = NcmClient(NcmConfig(min_request_interval=0, cookies={"MUSIC_U": "abc", "__csrf": "tok"}))
    assert client.cookies["MUSIC_U"] == "abc"
    assert client._csrf == "tok"
    assert {cookie.domain for cookie in client.cookies.jar} == {".music.163.com"}


async def test_explicit_cookies_win_over_config() -> None:
    client = NcmClient(
        NcmConfig(min_request_interval=0, cookies={"MUSIC_U": "from-config"}),
        cookies={"MUSIC_U": "explicit"},
    )

    assert client.cookies["MUSIC_U"] == "explicit"


async def test_repr_does_not_leak_cookie_values() -> None:
    client = NcmClient(cookies={"MUSIC_U": "super-secret-value"})

    text = repr(client)

    assert "MUSIC_U" in text
    assert "super-secret-value" not in text


# --------------------------------------------------------------------------- #
# 生命周期
# --------------------------------------------------------------------------- #


async def test_close_is_idempotent() -> None:
    """关闭走 ``_close_session`` 接缝：真实地关一次，第二次不再关。"""

    session = _StubSession(_FakeResponse({"code": 200}))
    client = _SessionClient(session)

    await client.request("/api/x")  # 先让会话被惰性建出来
    assert client._session is session

    await client.close()
    await client.close()

    assert session.closed is True
    assert client.closed_sessions == [session]
    assert client._session is None


async def test_session_is_created_lazily(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[dict[str, Any]] = []

    class _Session:
        def __init__(self, **kwargs: Any) -> None:
            created.append(kwargs)

        async def close(self) -> None:
            return None

    monkeypatch.setattr("citric_ncm.client._core.cffi_requests.AsyncSession", _Session)

    client = NcmClient(NcmConfig(min_request_interval=0))
    assert client._session is None
    assert client._ensure_session() is client._ensure_session()
    assert len(created) == 1
    assert created[0]["impersonate"] == "chrome"
    assert created[0]["timeout"] == 20.0
    assert created[0]["headers"] == {
        "Referer": "https://music.163.com",
        "Origin": "https://music.163.com",
    }
    await client.close()


async def test_context_manager_closes_the_session() -> None:
    session = _StubSession(_FakeResponse({"code": 200}))
    client = _SessionClient(session)

    async with client:
        await client.request("/api/x")

    assert session.closed is True


async def test_default_config_is_used() -> None:
    client = NcmClient()

    assert isinstance(client.config, NcmConfig)
    assert client.config.timeout == 20.0
    assert client.cookies == {}


# --------------------------------------------------------------------------- #
# 并发
# --------------------------------------------------------------------------- #


class _ConcurrentClient(NcmClient):
    def __init__(self, *, max_concurrency: int) -> None:
        super().__init__(NcmConfig(min_request_interval=0, max_concurrency=max_concurrency))
        self.active = 0
        self.peak = 0

    async def _post_once(self, url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.active += 1
        self.peak = max(self.peak, self.active)
        await asyncio.sleep(0.02)
        self.active -= 1
        return {"code": 200}


async def test_request_honours_max_concurrency() -> None:
    client = _ConcurrentClient(max_concurrency=2)

    await asyncio.gather(*(client.request("/api/song/detail", {}) for _ in range(4)))

    assert client.peak == 2
    await client.close()


class _FirstRequestClient(NcmClient):
    def __init__(self, *, max_concurrency: int) -> None:
        super().__init__(NcmConfig(min_request_interval=0, max_concurrency=max_concurrency))
        self.session_ids: set[int] = set()

    async def _post_once(self, url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.session_ids.add(id(self._ensure_session()))
        await asyncio.sleep(0.02)
        return {"code": 200}


async def test_concurrent_first_requests_share_one_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Session:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs

        async def close(self) -> None:
            return None

    monkeypatch.setattr("citric_ncm.client._core.cffi_requests.AsyncSession", _Session)
    client = _FirstRequestClient(max_concurrency=3)

    await asyncio.gather(*(client.request("/api/song/detail", {}) for _ in range(4)))

    assert len(client.session_ids) == 1
    await client.close()
