"""请求节流的离线测试。"""

from __future__ import annotations

import asyncio
import time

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
    limiter = PacingLimiter(0, max_concurrency=1)
    order: list[str] = []

    async def worker(name: str) -> None:
        async with limiter:
            order.append(f"{name}:in")
            await asyncio.sleep(0)
            order.append(f"{name}:out")

    await asyncio.gather(worker("a"), worker("b"))

    assert order == ["a:in", "a:out", "b:in", "b:out"]
