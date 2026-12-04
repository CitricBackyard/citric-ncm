"""客户端配置。

``NcmConfig`` 是一个普通 dataclass：不读环境变量、不读配置文件、不碰用户目录。
它只描述传输层怎么发请求；返回多少条、要不要翻页由各个方法的参数决定。

登录态同样不落盘：需要 cookie 时直接传给 :class:`~citric_ncm.NcmClient`，需要持久化
就由调用方自己保存 ``client.cookie_snapshot()``。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from http.cookiejar import CookieJar

from curl_cffi.requests.cookies import Cookies, CookieTypes

from ._validation import require_int, require_number

__all__ = ["NcmConfig"]


@dataclass(slots=True)
class NcmConfig:
    """网易云客户端配置。"""

    impersonate: str = "chrome"
    """``curl_cffi`` 的浏览器指纹；空串表示不伪装。

    网易对 TLS 指纹敏感，默认跟随最新的 ``chrome``。
    """

    timeout: float = 20.0
    """单次请求超时（秒）。"""

    min_request_interval: float = 0.8
    """两次请求开始之间的最小间隔（秒）。网易对频率敏感，不建议调到 0。"""

    max_retries: int = 2
    """遇到 ``-462`` 风控时的重试次数。"""

    retry_backoff: float = 3.0
    """``-462`` 重试的起始退避（秒），每次翻倍。"""

    transport_retries: int = 2
    """网络层失败（连接重置、超时、5xx）的重试次数，和 ``max_retries`` 分开算。"""

    transport_backoff: float = 1.0
    """网络层重试的起始退避（秒），每次翻倍。"""

    cookies: CookieTypes = field(default_factory=dict, repr=False)
    """初始 cookie。可传 ``curl_cffi.Cookies`` / ``http.cookiejar.CookieJar`` /
    dict / ``(name, value)`` 列表；带属性的对象会原样保留。``repr`` 不打印 cookie。"""

    max_concurrency: int = 1
    """同时在飞的请求数上限。默认 1；大于 1 时开始时间仍受最小间隔约束。"""

    def __post_init__(self) -> None:
        require_number(self.timeout, name="timeout", minimum=0, exclusive=True)
        require_number(self.min_request_interval, name="min_request_interval", minimum=0)
        require_int(self.max_concurrency, name="max_concurrency", minimum=1)
        require_int(self.max_retries, name="max_retries", minimum=0)
        require_number(self.retry_backoff, name="retry_backoff", minimum=0)
        require_int(self.transport_retries, name="transport_retries", minimum=0)
        require_number(self.transport_backoff, name="transport_backoff", minimum=0)

        if not isinstance(self.impersonate, str):
            raise TypeError(f"impersonate must be a string, got {self.impersonate!r}")
        if not isinstance(self.cookies, (Cookies, CookieJar, dict, list)):
            raise TypeError(f"cookies must be a cookie jar, dict or list, got {type(self.cookies).__name__}")
