"""请求节流。

网易对请求频率敏感，而 HTTP 层本身没有节流，所以客户端统一套这一层。
"""

from __future__ import annotations

import asyncio

__all__ = ["PacingLimiter"]


class PacingLimiter:
    """最小间隔 + 并发上限的异步限流器。"""

    __slots__ = ("_interval", "_last", "_lock", "_sem")

    def __init__(self, min_interval: float = 0.0, max_concurrency: int = 1) -> None:
        self._interval = max(0.0, min_interval)
        self._sem = asyncio.Semaphore(max_concurrency) if max_concurrency > 0 else None
        self._lock = asyncio.Lock()
        self._last: float | None = None

    async def __aenter__(self) -> PacingLimiter:
        if self._sem is not None:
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
            if self._sem is not None:
                self._sem.release()
            raise
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        if self._sem is not None:
            self._sem.release()
