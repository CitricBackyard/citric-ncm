"""请求节流。

网易对请求频率敏感，而 HTTP 层本身没有节流，所以客户端统一套这一层。
"""

from __future__ import annotations

import asyncio

__all__ = ["PacingLimiter"]


class PacingLimiter:
    """最小间隔 + 可配置并发的异步限流器。

    ``max_concurrency`` 限制同时在飞的请求数；请求开始时间仍至少相隔
    ``min_interval`` 秒。
    """

    __slots__ = ("_interval", "_last", "_lock", "_sem")

    def __init__(self, min_interval: float = 0.0, max_concurrency: int = 1) -> None:
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be >= 1")
        self._interval = max(0.0, min_interval)
        self._sem = asyncio.Semaphore(max_concurrency)
        self._lock = asyncio.Lock()
        self._last: float | None = None

    async def __aenter__(self) -> PacingLimiter:
        await self._sem.acquire()
        try:
            if self._interval:
                async with self._lock:
                    loop = asyncio.get_running_loop()
                    now = loop.time()
                    if self._last is not None:
                        wait = self._interval - (now - self._last)
                        if wait > 0:
                            await asyncio.sleep(wait)
                    self._last = loop.time()
        except BaseException:
            # 拿到信号量之后、真正进到 with 体之前被取消时 __aexit__ 不会被调用，
            # 不还回去就等于永久漏掉一格并发额度。
            self._sem.release()
            raise
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        self._sem.release()
