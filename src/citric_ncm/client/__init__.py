"""网易云 web 接口客户端。

所有请求都走 ``/weapi/`` 加密通道（见 :mod:`citric_ncm.crypto`）：明文 ``/api/`` 能不能用
按路由而异，而加密通道上同名功能都正常，所以统一走加密通道，不按路由猜。

客户端只做 HTTP 与编排，不读配置文件、不写用户目录。cookie 是内存里的一份字典：
构造时传入，之后服务端下发的新字段会被合并进来；需要持久化的调用方在请求结束后
用 :meth:`NcmClient.cookie_snapshot` 取走即可。

高层方法返回接口的完整 JSON 数据，只是把嵌套过深的外层结构整理成稳定的信封
（例如 ``get_playlist()`` 返回歌单元数据与完整曲目列表）。返回类型见
:mod:`citric_ncm.types`。
"""

from __future__ import annotations

from ..errors import NcmError, NcmNotFoundError, NcmResponseError, NcmTransportError
from ._content import _ContentApi
from ._core import _ClientCore
from ._helpers import DOMAIN
from ._podcast import _PodcastApi
from ._search import _SearchApi

__all__ = [
    "DOMAIN",
    "NcmClient",
    "NcmError",
    "NcmNotFoundError",
    "NcmResponseError",
    "NcmTransportError",
]


class NcmClient(_SearchApi, _ContentApi, _PodcastApi, _ClientCore):
    """带节流和风控退避的异步客户端。

    - **节流**：接口本身没有限速，而网易对频率敏感，所以统一套一层最小间隔。
    - **退避**：``-462`` 是风控，可能一闪而过也可能粘一阵，按指数退避再来一两次；
      网络层失败另有一份额度，两者不互相挤占。
    - **cookie**：服务端下发的字段（尤其 ``NMTID``）会留在内存里，后续请求带上。

    可以当异步上下文管理器用：``async with NcmClient(config) as client: ...``，
    退出时关掉会话。

    :param config: 配置；不传就用默认值。
    :param cookies: 初始 cookie，优先级高于 ``config.cookies``。
    """

    async def __aenter__(self) -> NcmClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.close()
