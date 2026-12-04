"""``NcmConfig`` 的校验与默认值。"""

from __future__ import annotations

from typing import Any, cast

import pytest

from citric_ncm import NcmConfig


def test_defaults() -> None:
    config = NcmConfig()

    assert config.default_limit == 10
    assert config.max_desc_chars == 120
    assert config.max_playlist_tracks == 100
    assert config.default_comment_limit == 20
    assert config.display_timezone == "local"
    assert config.impersonate == "chrome"
    assert config.timeout == 20.0
    assert config.min_request_interval == 0.8
    assert config.max_retries == 2
    assert config.retry_backoff == 3.0
    assert config.transport_retries == 2
    assert config.transport_backoff == 1.0
    assert config.cookies == {}


def test_cookies_default_is_not_shared_between_instances() -> None:
    first = NcmConfig()
    second = NcmConfig()

    first.cookies["MUSIC_U"] = "x"

    assert second.cookies == {}


def test_repr_does_not_expose_cookie_values() -> None:
    text = repr(NcmConfig(cookies={"MUSIC_U": "super-secret-value"}))

    assert "super-secret-value" not in text


@pytest.mark.parametrize(
    "field",
    [
        "default_limit",
        "default_comment_limit",
    ],
)
def test_rejects_non_positive_counts(field: str) -> None:
    config = NcmConfig()
    setattr(config, field, 0)
    with pytest.raises(ValueError, match=field):
        config.__post_init__()


@pytest.mark.parametrize(
    "field",
    [
        "max_desc_chars",
        "max_playlist_tracks",
        "min_request_interval",
        "max_retries",
        "retry_backoff",
        "transport_retries",
        "transport_backoff",
    ],
)
def test_rejects_negative_numbers(field: str) -> None:
    config = NcmConfig()
    setattr(config, field, -1)
    with pytest.raises(ValueError, match=field):
        config.__post_init__()


def test_rejects_zero_timeout() -> None:
    with pytest.raises(ValueError, match="timeout"):
        NcmConfig(timeout=0)


@pytest.mark.parametrize("value", ["20", None, True])
def test_rejects_non_numeric_timeout(value: object) -> None:
    with pytest.raises(TypeError, match="timeout"):
        cast(Any, NcmConfig)(timeout=value)


def test_rejects_non_string_impersonate() -> None:
    with pytest.raises(TypeError, match="impersonate"):
        cast(Any, NcmConfig)(impersonate=123)


def test_rejects_non_dict_cookies() -> None:
    with pytest.raises(TypeError, match="cookies"):
        cast(Any, NcmConfig)(cookies=[])


def test_accepts_known_timezones() -> None:
    assert NcmConfig(display_timezone="UTC").display_timezone == "UTC"
    assert NcmConfig(display_timezone="Asia/Shanghai").display_timezone == "Asia/Shanghai"


def test_rejects_unknown_timezone() -> None:
    with pytest.raises(ValueError, match="unknown timezone"):
        NcmConfig(display_timezone="Mars/Olympus_Mons")


def test_rejects_non_string_timezone() -> None:
    config = NcmConfig()
    cast(Any, config).display_timezone = None
    with pytest.raises(TypeError, match="display_timezone"):
        config.__post_init__()


@pytest.mark.parametrize("value", [2.5, True, "2", None])
def test_rejects_non_int_counts(value: object) -> None:
    with pytest.raises(TypeError, match="max_retries"):
        cast(Any, NcmConfig)(max_retries=value)
