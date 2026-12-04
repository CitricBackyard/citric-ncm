"""``_internal`` 的离线测试。"""

from __future__ import annotations

import asyncio
import time
from zoneinfo import ZoneInfo

import pytest

from citric_ncm._internal import (
    PacingLimiter,
    compact,
    format_timestamp,
    resolve_timezone,
    truncate,
)


def test_compact_drops_empty_values_but_keeps_zero_and_false() -> None:
    assert compact(
        {
            "zero": 0,
            "false": False,
            "none": None,
            "empty_string": "",
            "empty_list": [],
            "empty_dict": {},
            "nested": [0, {"keep": 1, "drop": None}],
        }
    ) == {"zero": 0, "false": False, "nested": [0, {"keep": 1}]}


def test_compact_coerces_dict_keys_to_strings() -> None:
    assert compact({1: "a"}) == {"1": "a"}


def test_compact_leaves_scalars_alone() -> None:
    assert compact("x") == "x"
    assert compact(0) == 0
    assert compact(None) is None


def test_truncate() -> None:
    assert truncate("short", 10) == "short"
    assert truncate("0123456789", 10) == "0123456789"
    assert truncate("0123456789a", 10) == "0123456789…[truncated]"
    assert truncate("anything", 0) == "anything"
    assert truncate("anything", -1) == "anything"


def test_resolve_timezone_variants() -> None:
    assert str(resolve_timezone("utc")) == "UTC"
    assert resolve_timezone("Asia/Shanghai") == ZoneInfo("Asia/Shanghai")
    assert resolve_timezone("local") is resolve_timezone("system")
    assert resolve_timezone(None) is resolve_timezone("local")


def test_resolve_timezone_rejects_unknown_name() -> None:
    with pytest.raises(ValueError, match="unknown timezone"):
        resolve_timezone("Mars/Olympus_Mons")


def test_format_timestamp_in_a_fixed_timezone() -> None:
    # 2025-08-18T16:00:00Z
    stamp = 1755532800000
    assert format_timestamp(stamp, "%Y-%m-%d", tz=ZoneInfo("UTC"), milliseconds=True) == ("2025-08-18")
    assert (
        format_timestamp(stamp, "%Y-%m-%d", tz=ZoneInfo("Asia/Shanghai"), milliseconds=True) == "2025-08-19"
    )


@pytest.mark.parametrize("value", [None, "", 0, -1, True, False, [], {}])
def test_format_timestamp_treats_invalid_values_as_missing(value: object) -> None:
    assert format_timestamp(value, "%Y-%m-%d") is None


def test_format_timestamp_supports_seconds() -> None:
    assert format_timestamp(1755532800, "%Y-%m-%d", tz=ZoneInfo("UTC")) == "2025-08-18"


async def test_pacing_limiter_enforces_the_interval() -> None:
    limiter = PacingLimiter(0.05)

    async with limiter:
        pass

    started = time.monotonic()
    async with limiter:
        pass

    assert time.monotonic() - started >= 0.04


async def test_pacing_limiter_serialises_concurrent_entries() -> None:
    limiter = PacingLimiter(0, max_concurrency=1)
    order: list[str] = []

    async def worker(name: str) -> None:
        async with limiter:
            order.append(f"{name}:in")
            await asyncio.sleep(0)
            order.append(f"{name}:out")

    await asyncio.gather(worker("a"), worker("b"))

    assert order == ["a:in", "a:out", "b:in", "b:out"]
