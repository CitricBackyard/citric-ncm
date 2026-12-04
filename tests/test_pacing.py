"""请求节流的离线测试。"""

from __future__ import annotations

import asyncio
import time
from itertools import pairwise

import pytest

from citric_ncm._pacing import PacingLimiter


async def test_pacing_limiter_enforces_the_interval() -> None:
    limiter = PacingLimiter(0.05)

    async with limiter:
        pass

    started = time.monotonic()
    async with limiter:
        pass

    assert time.monotonic() - started >= 0.04


async def test_pacing_limiter_serialises_concurrent_entries() -> None:
    limiter = PacingLimiter(0)
    order: list[str] = []

    async def worker(name: str) -> None:
        async with limiter:
            order.append(f"{name}:in")
            await asyncio.sleep(0)
            order.append(f"{name}:out")

    await asyncio.gather(worker("a"), worker("b"))

    assert order == ["a:in", "a:out", "b:in", "b:out"]


async def test_pacing_limiter_allows_configured_concurrency() -> None:
    limiter = PacingLimiter(0, max_concurrency=2)
    order: list[str] = []

    async def worker(name: str) -> None:
        async with limiter:
            order.append(f"{name}:in")
            await asyncio.sleep(0.02)
            order.append(f"{name}:out")

    await asyncio.gather(worker("a"), worker("b"))

    assert set(order[:2]) == {"a:in", "b:in"}


async def test_pacing_limiter_never_exceeds_configured_concurrency() -> None:
    limiter = PacingLimiter(0, max_concurrency=2)
    active = 0
    peak = 0

    async def worker() -> None:
        nonlocal active, peak
        async with limiter:
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.02)
            active -= 1

    await asyncio.gather(worker(), worker(), worker())

    assert peak == 2


async def test_pacing_limiter_spaces_starts_with_concurrency() -> None:
    limiter = PacingLimiter(0.05, max_concurrency=2)
    starts: list[float] = []

    async def worker() -> None:
        async with limiter:
            starts.append(time.monotonic())
            await asyncio.sleep(0.01)

    await asyncio.gather(worker(), worker(), worker())
    starts.sort()

    assert all(later - earlier >= 0.04 for earlier, later in pairwise(starts))


def test_pacing_limiter_rejects_zero_concurrency() -> None:
    with pytest.raises(ValueError, match="max_concurrency"):
        PacingLimiter(0, max_concurrency=0)


async def test_pacing_limiter_releases_the_slot_on_cancellation() -> None:
    limiter = PacingLimiter(10)
    async with limiter:
        pass

    async def acquire() -> None:
        async with limiter:
            pass

    task = asyncio.create_task(acquire())
    await asyncio.sleep(0)  # 让它拿到信号量并进入 interval 等待
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    # 被取消时必须把信号量还回来，否则这里会超时。
    limiter._interval = 0
    await asyncio.wait_for(acquire(), timeout=0.5)
