"""``/weapi/`` 参数加密。

网易 web 播放器那套加密是纯算法，没有原生依赖：

1. 明文 JSON 先用固定密钥 ``0CoJUm6Qyw8W8jud`` 做一次 AES-128-CBC；
2. 上一步的结果再用一个**随机 16 位密钥**做第二次 AES-128-CBC，得到 ``params``；
3. 那个随机密钥**倒序**后做教科书式 RSA（无填充）得到 ``encSecKey``。

服务端拿 ``encSecKey`` 反解出随机密钥，再解 ``params``。这些常量是公开的协议细节，
不是密钥，也不提供任何保密性；它们只用于穿过接口的参数格式检查。
"""

from __future__ import annotations

import base64
import json
import secrets
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

__all__ = ["RSA_MODULUS_HEX", "encrypt", "random_secret_key"]

#: AES 固定 IV。
_IV = b"0102030405060708"
#: 第一层 AES 的固定密钥（播放器里写死的 presetKey）。
_PRESET_KEY = b"0CoJUm6Qyw8W8jud"
#: 随机密钥的字符集（大小写字母 + 数字，共 62 个）。
_BASE62 = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

#: RSA 公钥（SubjectPublicKeyInfo / DER 的 Base64）。
_PUBLIC_KEY_DER_B64 = (
    "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDgtQn2JZ34ZC28NWYpAUd98iZ37BUrX/aKzmFbt7cl"
    "FSs6sXqHauqKWqdtLkF2KexO40H1YTX8z2lSgBBOAxLsvaklV8k4cBFK9snQXE9/DDaFt6Rr7iVZMld"
    "czhC0JNgTz+SHXT6CBHuX3e9SdB1Ua44oncaTWz7OBGLbCiK45wIDAQAB"
)

#: 公钥的模数（hex）。测试与对照实现用。
RSA_MODULUS_HEX = (
    "e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7b725152b3ab17a876aea8a5"
    "aa76d2e417629ec4ee341f56135fccf695280104e0312ecbda92557c93870114af6c9d05c4f7f0c3"
    "685b7a46bee255932575cce10b424d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b3e"
    "ce0462db0a22b8e7"
)

_PUBLIC_KEY: RSAPublicKey | None = None


def _public_key() -> RSAPublicKey:
    """解出 RSA 公钥（只做一次）。"""

    global _PUBLIC_KEY
    if _PUBLIC_KEY is None:
        key = serialization.load_der_public_key(base64.b64decode(_PUBLIC_KEY_DER_B64))
        if not isinstance(key, RSAPublicKey):  # pragma: no cover - 常量一定是公钥
            raise TypeError("the embedded constant is not an RSA public key")
        _PUBLIC_KEY = key
    return _PUBLIC_KEY


def _pkcs7(data: bytes, block: int = 16) -> bytes:
    """PKCS#7 补位。

    ``cryptography`` 的 ``Cipher`` 是裸分组密码，**不会自己补位**；块对齐时也要补
    一整块，否则服务端解不出。
    """

    pad = block - len(data) % block
    return data + bytes([pad]) * pad


def _aes_cbc_base64(plaintext: bytes, key: bytes) -> str:
    encryptor = Cipher(algorithms.AES(key), modes.CBC(_IV)).encryptor()
    ciphertext = encryptor.update(_pkcs7(plaintext)) + encryptor.finalize()
    return base64.b64encode(ciphertext).decode("ascii")


def random_secret_key() -> bytes:
    """生成 16 位随机密钥（62 字符集）。

    用 :mod:`secrets` 而不是 :mod:`random`：这里不是保密用途（密钥跟着请求一起发走），
    但没有理由在安全相关的位置留下弱随机。
    """

    return "".join(secrets.choice(_BASE62) for _ in range(16)).encode("ascii")


def _textbook_rsa(plaintext: bytes) -> bytes:
    """教科书式 RSA（无填充）：``c = m^e mod n``。

    **这里绝对不能用带填充的方案。** ``padding.PKCS1v15()`` 会塞 11 字节随机填充，
    同样的明文每次得到不同密文，而服务端只做一次裸幂运算，解出来的密钥就是垃圾，
    表现为所有请求莫名失败。这个协议要求结果唯一，所以只能自己算幂。
    """

    key = _public_key().public_numbers()
    size = (key.n.bit_length() + 7) // 8
    cipher = pow(int.from_bytes(plaintext, "big"), key.e, key.n)
    return cipher.to_bytes(size, "big")


def encrypt(payload: dict[str, Any], *, secret_key: bytes | None = None) -> dict[str, str]:
    """把参数字典加密成 ``{"params": ..., "encSecKey": ...}``。

    ``secret_key`` 只在测试 / 复现时显式传；正常调用留空，每次请求换一把随机密钥。
    """

    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    key = secret_key or random_secret_key()
    if len(key) != 16:
        raise ValueError(f"secret_key must be 16 bytes, got {len(key)}")

    first = _aes_cbc_base64(text, _PRESET_KEY)
    params = _aes_cbc_base64(first.encode("ascii"), key)

    # 随机密钥要倒序后再做教科书式 RSA。
    enc_sec_key = _textbook_rsa(key[::-1]).hex()

    return {"params": params, "encSecKey": enc_sec_key}
