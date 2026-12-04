"""网易云音乐 web API 的异步 Python 客户端。

- :class:`NcmClient` —— 带节流与风控退避的异步客户端；
- :class:`NcmConfig` —— 超时、浏览器指纹、重试与投影长度等配置；
- :class:`NcmError` —— 所有接口错误的基类，子类分出网络层、非 JSON 响应与"没找到"，
  可按 ``kind`` / ``retryable`` 分流；
- :mod:`citric_ncm.tools` —— 检索与投影函数（``search`` / ``raw_lyrics`` /
  ``playlist_detail`` …），返回裁过的字典；
- :func:`encrypt` —— ``/weapi/`` 参数加密，一般不需要直接调用。

库本身不读配置文件、不写用户目录：cookie 由调用方传入，请求结束后需要持久化时用
:meth:`NcmClient.cookie_snapshot` 取走。
"""

from . import tools
from .client import NcmClient
from .config import NcmConfig
from .crypto import encrypt
from .errors import NcmError, NcmNotFoundError, NcmResponseError, NcmTransportError

__version__ = "0.1.0"

__all__ = [
    "NcmClient",
    "NcmConfig",
    "NcmError",
    "NcmNotFoundError",
    "NcmResponseError",
    "NcmTransportError",
    "__version__",
    "encrypt",
    "tools",
]
