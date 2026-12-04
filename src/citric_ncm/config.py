"""客户端配置。

``NcmConfig`` 是一个普通 dataclass：不读环境变量、不读配置文件、不碰用户目录。
它只描述两件事——请求怎么发（超时、浏览器指纹、节流、重试），以及便捷投影保留
多少内容（条数、截断长度、显示时区）。

登录态同样不落盘：需要 cookie 时直接传给 :class:`~citric_ncm.NcmClient`，需要持久化
就由调用方自己保存 ``client.cookie_snapshot()``。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ._internal import resolve_timezone

__all__ = ["NcmConfig"]


def _require_int(name: str, value: int, minimum: int) -> None:
    """要求 ``value`` 是整数且 ``>= minimum``。"""

    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {value!r}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value!r}")


def _require_number(name: str, value: float, minimum: float, *, exclusive: bool = False) -> None:
    """要求 ``value`` 是数字且 ``>= minimum``（``exclusive`` 时严格大于）。"""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number, got {value!r}")
    if exclusive:
        if value <= minimum:
            raise ValueError(f"{name} must be > {minimum}, got {value!r}")
    elif value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value!r}")


@dataclass(slots=True)
class NcmConfig:
    """网易云客户端配置。"""

    # ---- 结果投影 -------------------------------------------------------- #

    default_limit: int = 10
    """搜索默认返回条数。"""

    max_desc_chars: int = 120
    """歌单简介之类的长文案截断长度；``0`` 表示不截断。"""

    max_playlist_tracks: int = 100
    """取歌单曲目时最多列几首；``0`` 表示只取歌单元信息。"""

    default_comment_limit: int = 20
    """评论默认返回条数。"""

    display_timezone: str = "local"
    """日期字段按哪个时区渲染：``local`` / ``utc`` / IANA 名（如 ``Asia/Shanghai``）。

    接口给的是 UTC 时间戳，不显式指定的话同一份数据在 UTC 机器和 +08:00 机器上
    会算出两个日期。需要可复现的结果时建议写死 ``utc``。
    """

    # ---- 传输 ------------------------------------------------------------ #

    impersonate: str = "chrome"
    """``curl_cffi`` 的浏览器指纹；空串表示不伪装。

    网易对 TLS 指纹敏感，默认跟随最新的 ``chrome``。
    """

    timeout: float = 20.0
    """单次请求超时（秒）。"""

    min_request_interval: float = 0.8
    """两次请求之间的最小间隔（秒）。网易对频率敏感，不建议调到 0。"""

    max_retries: int = 2
    """遇到 ``-462`` 风控时的重试次数。"""

    retry_backoff: float = 3.0
    """``-462`` 重试的起始退避（秒），每次翻倍。"""

    transport_retries: int = 2
    """网络层失败（连接重置、超时、5xx）的重试次数，和 ``max_retries`` 分开算。"""

    transport_backoff: float = 1.0
    """网络层重试的起始退避（秒），每次翻倍。"""

    # ---- 凭据 ------------------------------------------------------------ #

    cookies: dict[str, str] = field(default_factory=dict, repr=False)
    """初始 cookie（例如手动粘进来的登录态）。``repr`` 里不显示，避免把登录态打进日志。"""

    def __post_init__(self) -> None:
        _require_int("default_limit", self.default_limit, 1)
        _require_int("max_desc_chars", self.max_desc_chars, 0)
        _require_int("max_playlist_tracks", self.max_playlist_tracks, 0)
        _require_int("default_comment_limit", self.default_comment_limit, 1)
        _require_number("timeout", self.timeout, 0, exclusive=True)
        _require_number("min_request_interval", self.min_request_interval, 0)
        _require_int("max_retries", self.max_retries, 0)
        _require_number("retry_backoff", self.retry_backoff, 0)
        _require_int("transport_retries", self.transport_retries, 0)
        _require_number("transport_backoff", self.transport_backoff, 0)

        if not isinstance(self.impersonate, str):
            raise TypeError(f"impersonate must be a string, got {self.impersonate!r}")
        if not isinstance(self.display_timezone, str):
            raise TypeError(f"display_timezone must be a string, got {self.display_timezone!r}")
        if not isinstance(self.cookies, dict):
            raise TypeError(f"cookies must be a dict, got {type(self.cookies).__name__}")

        # 提前解析时区：拼错了在构造配置时就报，而不是等第一次取专辑/评论才炸。
        resolve_timezone(self.display_timezone)
