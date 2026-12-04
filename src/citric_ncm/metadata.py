"""``163 key`` 元数据解密。

网易云下载的音乐文件会把歌曲信息写进标签（MP3 的 comment、FLAC 的 description 等），
格式是 ``163 key(Don't modify):`` 加一段 Base64。解出来的内容是 ``music:{json}``
或 ``dj:{json}``。

流程：

1. 去掉 ``163 key(Don't modify):`` 前缀；
2. Base64 解码；
3. AES-128-ECB 解密（固定密钥，见下）并去掉 PKCS#7 填充；
4. 按第一个 ``:`` 拆出类型前缀，剩余部分按 JSON 解析。

这个密钥是播放器里的公开常量，只用于格式兼容，不提供任何保密性。
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

__all__ = ["KEY_163_PREFIX", "NeteaseMetadata", "decrypt_163_key"]

#: 文件标签里的固定前缀。
KEY_163_PREFIX = "163 key(Don't modify):"

#: AES-128-ECB 的固定密钥（公开协议常量）。
_KEY = b"#14ljk_!\\]&0U<'("


@dataclass(frozen=True, slots=True)
class NeteaseMetadata:
    """解密后的 163key 元数据。

    :param type: 前缀，常见的是 ``music`` 或 ``dj``。
    :param data: 前缀后面的 JSON 对象，原样保留。
    """

    type: str
    data: dict[str, Any]

    @property
    def music(self) -> dict[str, Any]:
        """歌曲信息。``dj`` 类型下取 ``mainMusic``，其余类型直接返回 ``data``。"""

        if self.type == "dj":
            main = self.data.get("mainMusic")
            return main if isinstance(main, dict) else {}
        return self.data


def _unpad(data: bytes) -> bytes:
    pad = data[-1]
    if pad < 1 or pad > 16 or data[-pad:] != bytes([pad]) * pad:
        raise ValueError("163key payload has invalid PKCS#7 padding")
    return data[:-pad]


def _parse_payload(payload: str) -> dict[str, Any]:
    """解析第一个 JSON 对象，忽略尾部的多余字节。

    部分文件标签在 JSON 之后还带一点填充 / 垃圾内容；这里只取第一个完整 JSON 值，
    不依赖"找最后一个 ``}``"这种启发式。
    """

    try:
        value, _ = json.JSONDecoder().raw_decode(payload.lstrip())
    except json.JSONDecodeError as exc:
        raise ValueError("163key payload is not valid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError(f"163key payload must be a JSON object, got {type(value).__name__}")
    return value


def decrypt_163_key(value: str | bytes) -> NeteaseMetadata:
    """解密 ``163 key(Don't modify):...`` 元数据。

    ``value`` 可以是完整的标签值（带前缀），也可以只是前缀后面的 Base64。空白字符会被
    忽略，方便直接传入从文件里读到的多行注释。

    解析失败抛 :class:`ValueError`，包括 Base64 非法、密文长度不对、填充非法、UTF-8
    解不开、没有类型前缀、JSON 非法或不是对象。这个函数不访问网络，也不读写文件。
    """

    raw = value.decode("utf-8") if isinstance(value, bytes) else value
    if not isinstance(raw, str):
        raise TypeError(f"value must be str or bytes, got {type(raw).__name__}")

    text = raw.strip()
    if text.startswith(KEY_163_PREFIX):
        text = text[len(KEY_163_PREFIX) :].strip()
    text = "".join(text.split())
    if not text:
        raise ValueError("163key value is empty")

    try:
        ciphertext = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("163key value is not valid Base64") from exc
    if not ciphertext or len(ciphertext) % 16:
        raise ValueError("163key ciphertext length must be a non-zero multiple of 16")

    decryptor = Cipher(algorithms.AES(_KEY), modes.ECB()).decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    plaintext = _unpad(padded)

    try:
        decoded = plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("163key payload is not valid UTF-8") from exc

    prefix, separator, payload = decoded.partition(":")
    if not separator or not prefix:
        raise ValueError("163key payload has no type prefix (expected 'music:' or 'dj:')")

    return NeteaseMetadata(type=prefix, data=_parse_payload(payload))
