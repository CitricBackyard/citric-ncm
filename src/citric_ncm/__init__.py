"""网易云音乐 web API 的异步 Python 客户端。

- :class:`NcmClient` —— 带节流与风控退避的异步客户端，高层方法返回完整 JSON 数据；
- :class:`NcmConfig` —— 超时、浏览器指纹与重试配置；
- :class:`NcmError` —— 所有接口错误的基类，子类分出网络层、非 JSON 响应与"没找到"，
  可按 ``type`` / ``retryable`` 分流；
- :class:`Lyrics` —— 经典 LRC 歌词；
- :class:`WordLyrics` —— 逐字歌词；
- :func:`decrypt_163_key` —— 解密文件标签里的 ``163 key`` 元数据；
- :func:`encrypt` —— ``/weapi/`` 参数加密，一般不需要直接调用。

库本身不读配置文件、不写用户目录：cookie 由调用方传入，请求结束后需要持久化时用
:meth:`NcmClient.cookie_snapshot` 取走。
"""

from . import types
from .client import NcmClient
from .config import NcmConfig
from .crypto import encrypt
from .errors import NcmError, NcmNotFoundError, NcmResponseError, NcmTransportError
from .metadata import KEY_163_PREFIX, NeteaseMetadata, decrypt_163_key
from .types import Lyrics, WordLyrics

#: 版本号只有一个事实来源；pyproject 的 dynamic version 也从这里读。
__version__ = "0.2.0a0"

__all__ = [
    "KEY_163_PREFIX",
    "Lyrics",
    "NcmClient",
    "NcmConfig",
    "NcmError",
    "NcmNotFoundError",
    "NcmResponseError",
    "NcmTransportError",
    "NeteaseMetadata",
    "WordLyrics",
    "__version__",
    "decrypt_163_key",
    "encrypt",
    "types",
]
