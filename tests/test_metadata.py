"""``163 key`` 元数据解密的离线测试。"""

from __future__ import annotations

import base64
from typing import Any, cast

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from citric_ncm import KEY_163_PREFIX, NeteaseMetadata, decrypt_163_key
from citric_ncm.metadata import _KEY

# 用 OpenSSL + 公开的 163key 密钥生成：
#   printf '%s' '<music:...>' | openssl enc -aes-128-ecb \
#     -K 2331346C6A6B5F215C5D2630553C2728 -nosalt | base64
MUSIC_VECTOR = (
    "L64FU3W4YxX3ZFTmbZ+8/S+Xka6L6RnkeRRCX6lmwYySMv2UjL2uwYwEjTSF+WXF0PucNnXfGYG/VUGuRxG"
    "n7l63tV9peEa313lt/UZq3go+jL4vfF6qNe7d7slzaFYI+7LwQmydYwYEaYW4kcZKfWEonY7CbsTSNegpsJ"
    "hMJU2MUfVZJxrDpvk+8g6tT7wP/pCC4vCOMVp7p/jArKV8V8VWVkXwfdlJWyvBMkZ6xFNNpgprqQ9XD+x"
    "FICuX0be0IDf/9xdE8nYC57NgJCOrGA=="
)
DJ_VECTOR = (
    "yRqhKBwOfEpaQFYkVUeR9oUHccTROaX6ZlIHxPLLOs4k1iuWz+PLCYZ0OnMYc3XhYXALeYqMHqo+EfRZ"
    "QvQG3zOVj1varSlStWfMka7RAeM="
)


def _encrypt(plaintext: bytes, *, pad: bool = True) -> str:
    if pad:
        length = 16 - len(plaintext) % 16
        plaintext += bytes([length]) * length
    encryptor = Cipher(algorithms.AES(_KEY), modes.ECB()).encryptor()
    encrypted = encryptor.update(plaintext) + encryptor.finalize()
    return base64.b64encode(encrypted).decode("ascii")


def test_decrypts_a_full_tag_value() -> None:
    metadata = decrypt_163_key(KEY_163_PREFIX + MUSIC_VECTOR)

    assert isinstance(metadata, NeteaseMetadata)
    assert metadata.type == "music"
    assert metadata.data["musicId"] == 1
    assert metadata.data["musicName"] == "Test Song"
    assert metadata.music is metadata.data


def test_accepts_base64_without_the_prefix() -> None:
    assert decrypt_163_key(MUSIC_VECTOR).data["musicName"] == "Test Song"


def test_ignores_whitespace_and_accepts_bytes() -> None:
    spaced = f"  {KEY_163_PREFIX}\n {MUSIC_VECTOR[:40]}\r\n{MUSIC_VECTOR[40:]}  "

    assert decrypt_163_key(spaced).data["musicId"] == 1
    assert decrypt_163_key(spaced.encode("utf-8")).data["musicId"] == 1


def test_dj_metadata_exposes_main_music() -> None:
    metadata = decrypt_163_key(DJ_VECTOR)

    assert metadata.type == "dj"
    assert metadata.data["programId"] == 3
    assert metadata.music == {"id": 2, "name": "Test DJ Song"}


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "not base64!!",
        base64.b64encode(b"\x00" * 15).decode("ascii"),
    ],
)
def test_rejects_bad_base64_or_length(value: str) -> None:
    with pytest.raises(ValueError):
        decrypt_163_key(value)


def test_rejects_invalid_padding() -> None:
    # 16 字节明文用零填充而不是 PKCS#7，解密后最后一个字节是 0。
    vector = _encrypt(b"music:{}" + b"\x00" * 8, pad=False)

    with pytest.raises(ValueError, match="padding"):
        decrypt_163_key(vector)


def test_rejects_plaintext_without_type_prefix() -> None:
    vector = _encrypt(b"hello")

    with pytest.raises(ValueError, match="type prefix"):
        decrypt_163_key(vector)


def test_ignores_trailing_bytes_after_the_json() -> None:
    # 部分文件标签在 JSON 后面还有填充或垃圾内容；只取第一个 JSON 对象。
    vector = _encrypt(b'music:{"musicId": 1}\x00garbage')

    metadata = decrypt_163_key(vector)

    assert metadata.data == {"musicId": 1}


def test_rejects_invalid_json() -> None:
    vector = _encrypt(b"music:not json")

    with pytest.raises(ValueError, match="JSON"):
        decrypt_163_key(vector)


def test_rejects_non_object_json() -> None:
    vector = _encrypt(b"music:[1, 2]")

    with pytest.raises(ValueError, match="JSON object"):
        decrypt_163_key(vector)


def test_rejects_non_utf8_payload() -> None:
    vector = _encrypt(b"music:\xff")

    with pytest.raises(ValueError, match="UTF-8"):
        decrypt_163_key(vector)


def test_rejects_non_string_input() -> None:
    with pytest.raises(TypeError, match="str or bytes"):
        cast(Any, decrypt_163_key)(123)
