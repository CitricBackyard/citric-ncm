"""库内部的小工具：结果裁剪、节流、时间戳格式化。

这些实现刻意不对外承诺 API：它们只是为了不把第三方工具包带进依赖。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping
from datetime import datetime, timedelta, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = [
    "DEFAULT_TIMEZONE",
    "PacingLimiter",
    "compact",
    "format_timestamp",
    "resolve_timezone",
    "truncate",
]

#: 不指定时区时按宿主时区走。
DEFAULT_TIMEZONE = "local"

#: ``compact`` 认为"空"的值。注意 ``0`` / ``False`` 不在里面：它们是有意义的数据。
_EMPTY: tuple[object, ...] = (None, "", [], {})

_UNKNOWN_TZ_HINT = "use local / utc / or an IANA name (e.g. Asia/Shanghai)"


# ---- 结果裁剪 -------------------------------------------------------------- #


def compact(value: Any) -> Any:
    """递归丢掉 ``None`` / 空串 / 空列表 / 空字典。

    每个子节点只递归一次。写成 ``if compact(item) not in _EMPTY`` 那种双重求值会让
    代价按嵌套深度翻倍（深度 20 就要 1.6 秒），所以这里先算再判断。
    """

    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for key, item in value.items():
            compacted = compact(item)
            if compacted not in _EMPTY:
                result[str(key)] = compacted
        return result
    if isinstance(value, (list, tuple)):
        items: list[Any] = []
        for item in value:
            compacted = compact(item)
            if compacted not in _EMPTY:
                items.append(compacted)
        return items
    return value


def truncate(text: str, limit: int, *, suffix: str = "…[truncated]") -> str:
    """按字符数截断；``limit <= 0`` 表示不截断。"""

    if limit <= 0 or len(text) <= limit:
        return text
    return text[:limit] + suffix


# ---- 节流 ------------------------------------------------------------------ #


class PacingLimiter:
    """最小间隔 + 并发上限的异步限流器。

    网易对请求频率敏感，而 HTTP 层本身没有节流，所以客户端统一套这一层。
    """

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


# ---- 时间 ------------------------------------------------------------------ #


class _SystemLocal(tzinfo):
    """宿主本地时区，按每个时刻向操作系统要偏移。

    ``datetime.now().astimezone().tzinfo`` 是"现在"的固定偏移；有夏令时的地区拿它
    格式化冬天的历史时间戳会差一小时。这里每次都问 ``time.localtime``，偏移跟着
    时刻走。
    """

    def _local(self, dt: datetime) -> time.struct_time:
        stamp = time.mktime((dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, dt.weekday(), 0, -1))
        return time.localtime(stamp)

    def utcoffset(self, dt: datetime | None) -> timedelta:
        if dt is None:
            return timedelta(seconds=time.localtime().tm_gmtoff)
        return timedelta(seconds=self._local(dt).tm_gmtoff)

    def dst(self, dt: datetime | None) -> timedelta:
        if dt is None:
            return timedelta(0)
        local = self._local(dt)
        return timedelta(hours=1) if local.tm_isdst > 0 else timedelta(0)

    def tzname(self, dt: datetime | None) -> str:
        return time.localtime().tm_zone if dt is None else self._local(dt).tm_zone

    def fromutc(self, dt: datetime) -> datetime:
        stamp = (dt.replace(tzinfo=None) - datetime(1970, 1, 1)).total_seconds()
        offset = timedelta(seconds=time.localtime(stamp).tm_gmtoff)
        return (dt + offset).replace(tzinfo=self)

    def __repr__(self) -> str:
        return "<system local timezone>"


_SYSTEM_LOCAL = _SystemLocal()


def _tzdata_present() -> bool:
    """系统或 ``tzdata`` 包到底有没有时区数据库。"""

    try:
        ZoneInfo("UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def resolve_timezone(spec: str | None = None, *, fallback: str = DEFAULT_TIMEZONE) -> tzinfo:
    """把 ``local`` / ``utc`` / IANA 名解析成 :class:`tzinfo`。

    解析不了就抛 :class:`ValueError`，并区分"名字不认识"和"机器上没有时区数据库"。
    """

    raw = (spec or fallback or DEFAULT_TIMEZONE).strip()
    lowered = raw.lower()
    if lowered in {"local", "system"}:
        return _SYSTEM_LOCAL
    if lowered in {"utc", "z"}:
        try:
            return ZoneInfo("UTC")
        except (ZoneInfoNotFoundError, ValueError) as exc:  # pragma: no cover - tzdata 依赖兜底
            raise ValueError(
                "no timezone database on this system; install the tzdata package, or use local / utc"
            ) from exc

    try:
        return ZoneInfo(raw)
    except ZoneInfoNotFoundError as exc:
        if not _tzdata_present():
            raise ValueError(
                f"no timezone database on this system, cannot resolve {raw!r}: "
                "install the tzdata package, or use local / utc"
            ) from exc
        raise ValueError(f"unknown timezone {raw!r}; {_UNKNOWN_TZ_HINT}") from exc
    except ValueError as exc:  # 名字里有非法字符之类
        raise ValueError(f"unknown timezone {raw!r}; {_UNKNOWN_TZ_HINT}") from exc


def format_timestamp(
    value: Any,
    fmt: str,
    *,
    tz: tzinfo | None = None,
    milliseconds: bool = False,
) -> str | None:
    """时间戳格式化成字符串；不是有效正数就返回 ``None``。

    ``0`` 与负数按"缺失"处理，平台接口就是这么用的。``tz`` 不传按宿主本地时区。
    """

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    seconds = value / 1000 if milliseconds else value
    if seconds <= 0:
        return None
    try:
        return datetime.fromtimestamp(seconds, tz or _SYSTEM_LOCAL).strftime(fmt)
    except (OverflowError, OSError, ValueError):
        return None
