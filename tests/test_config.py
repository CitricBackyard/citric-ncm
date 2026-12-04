"""``NcmConfig`` 的校验与默认值。"""

from __future__ import annotations

from http.cookiejar import CookieJar
from typing import Any, cast

import pytest
from curl_cffi.requests.cookies import Cookies

from citric_ncm import NcmConfig


def test_defaults() -> None:
    config = NcmConfig()

    assert config.impersonate == "chrome"
    assert config.timeout == 20.0
    assert config.min_request_interval == 0.8
    assert config.max_concurrency == 1
    assert config.max_retries == 2
    assert config.retry_backoff == 3.0
    assert config.transport_retries == 2
    assert config.transport_backoff == 1.0
    assert config.cookies == {}


def test_cookies_default_is_not_shared_between_instances() -> None:
    first = NcmConfig()
    second = NcmConfig()

    assert isinstance(first.cookies, dict)
    first.cookies["MUSIC_U"] = "x"

    assert second.cookies == {}


def test_cookies_accept_rich_types() -> None:
    jar = CookieJar()
    cookies = Cookies()

    assert NcmConfig(cookies=jar).cookies is jar
    assert NcmConfig(cookies=cookies).cookies is cookies
    assert NcmConfig(cookies=[("MUSIC_U", "x")]).cookies == [("MUSIC_U", "x")]


def test_repr_does_not_expose_cookie_values() -> None:
    text = repr(NcmConfig(cookies={"MUSIC_U": "super-secret-value"}))

    assert "super-secret-value" not in text


@pytest.mark.parametrize("field", ["max_retries", "transport_retries", "max_concurrency"])
@pytest.mark.parametrize("value", [2.5, True, "2", None])
def test_rejects_non_int_numeric_limits(field: str, value: object) -> None:
    with pytest.raises(TypeError, match=field):
        cast(Any, NcmConfig)(**{field: value})


@pytest.mark.parametrize("field", ["max_retries", "transport_retries", "max_concurrency"])
def test_rejects_negative_numeric_limits(field: str) -> None:
    with pytest.raises(ValueError, match=field):
        cast(Any, NcmConfig)(**{field: -1})


def test_rejects_zero_concurrency() -> None:
    with pytest.raises(ValueError, match="max_concurrency"):
        NcmConfig(max_concurrency=0)


@pytest.mark.parametrize("field", ["retry_backoff", "transport_backoff"])
def test_rejects_negative_backoff(field: str) -> None:
    with pytest.raises(ValueError, match=field):
        cast(Any, NcmConfig)(**{field: -0.1})


def test_rejects_zero_timeout() -> None:
    with pytest.raises(ValueError, match="timeout"):
        NcmConfig(timeout=0)


@pytest.mark.parametrize("value", ["20", None, True])
def test_rejects_non_numeric_timeout(value: object) -> None:
    with pytest.raises(TypeError, match="timeout"):
        cast(Any, NcmConfig)(timeout=value)


def test_rejects_negative_request_interval() -> None:
    with pytest.raises(ValueError, match="min_request_interval"):
        NcmConfig(min_request_interval=-1)


def test_rejects_non_string_impersonate() -> None:
    with pytest.raises(TypeError, match="impersonate"):
        cast(Any, NcmConfig)(impersonate=123)


def test_rejects_invalid_cookies() -> None:
    with pytest.raises(TypeError, match="cookies"):
        cast(Any, NcmConfig)(cookies=object())
