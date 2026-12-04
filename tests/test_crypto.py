"""``/weapi/`` 加密的离线测试。

重点是**确定性**：教科书式 RSA 的结果必须唯一。一旦换成任何带随机填充的方案
（比如 ``padding.PKCS1v15()``），同样的输入会得到不同密文，服务端解出来就是垃圾，
表现为所有请求莫名失败。这种错很难查，所以要有测试盯着。
"""

from __future__ import annotations

import base64
import json

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7

from citric_ncm import crypto

IV = b"0102030405060708"
PRESET_KEY = b"0CoJUm6Qyw8W8jud"


def _aes_cbc_decrypt_b64(ciphertext_b64: str, key: bytes) -> bytes:
    raw = base64.b64decode(ciphertext_b64)
    decryptor = Cipher(algorithms.AES(key), modes.CBC(IV)).decryptor()
    padded = decryptor.update(raw) + decryptor.finalize()
    unpadder = PKCS7(128).unpadder()
    return unpadder.update(padded) + unpadder.finalize()


def _decrypt_params(params: str, secret_key: bytes) -> dict[str, object]:
    """把 params 逆回去，验证加密确实可逆。"""

    inner = _aes_cbc_decrypt_b64(params, secret_key).decode("ascii")
    plaintext = _aes_cbc_decrypt_b64(inner, PRESET_KEY)
    return json.loads(plaintext)


# --------------------------------------------------------------------------- #
# 常量
# --------------------------------------------------------------------------- #


def test_modulus_is_the_known_1024_bit_key() -> None:
    modulus = int(crypto.RSA_MODULUS_HEX, 16)
    assert modulus.bit_length() == 1024
    assert crypto.RSA_MODULUS_HEX.startswith("e0b509f6259df8642dbc35662901477d")


def test_modulus_matches_embedded_public_key() -> None:
    """hex 常量只是给人看的，真正用的是 DER 里解出来的那个，两者必须一致。"""

    numbers = crypto._public_key().public_numbers()
    assert numbers.n == int(crypto.RSA_MODULUS_HEX, 16)
    assert numbers.e == 65537


# --------------------------------------------------------------------------- #
# 加密
# --------------------------------------------------------------------------- #


def test_encrypt_produces_the_two_expected_fields() -> None:
    out = crypto.encrypt({"id": 1})
    assert set(out) == {"params", "encSecKey"}
    assert out["params"]
    # 1024 位模数 -> 256 个 hex 字符
    assert len(out["encSecKey"]) == 256
    assert all(c in "0123456789abcdef" for c in out["encSecKey"])


def test_params_round_trips_through_aes() -> None:
    payload = {"s": "罗小黑", "type": 1, "limit": 3, "total": True}
    secret = b"AbCdEfGh12345678"

    out = crypto.encrypt(payload, secret_key=secret)

    assert _decrypt_params(out["params"], secret) == payload


def test_encryption_is_deterministic_for_a_given_key() -> None:
    """核心回归：同输入必须同输出。

    带随机填充的 RSA 会让这条挂掉，而挂掉之后线上表现是"请求全失败"，
    跟加密代码本身看起来毫无关系。
    """

    payload = {"a": 1, "b": "中文"}
    secret = b"0123456789abcdef"

    first = crypto.encrypt(payload, secret_key=secret)
    second = crypto.encrypt(payload, secret_key=secret)

    assert first == second


def test_random_secret_key_is_actually_random_and_base62() -> None:
    keys = {crypto.random_secret_key() for _ in range(50)}
    assert len(keys) == 50
    assert all(len(k) == 16 for k in keys)
    base62 = set(crypto._BASE62.encode())
    assert all(set(k) <= base62 for k in keys)


def test_encrypt_uses_a_fresh_key_when_not_given_one() -> None:
    """不给密钥时每次都要换一把，否则请求可被重放。"""

    payload = {"a": 1}
    results = {json.dumps(crypto.encrypt(payload), sort_keys=True) for _ in range(20)}
    assert len(results) == 20


def test_encrypt_rejects_wrong_secret_key_length() -> None:
    with pytest.raises(ValueError, match="16 bytes"):
        crypto.encrypt({"a": 1}, secret_key=b"short")


def test_pkcs7_padding_handles_block_aligned_input() -> None:
    """正好是 16 的倍数时也要补一整块（否则服务端解不出）。"""

    secret = b"abcdefghijklmnop"
    for size in range(1, 40):
        payload = {"s": "x" * size}
        out = crypto.encrypt(payload, secret_key=secret)
        assert _decrypt_params(out["params"], secret) == payload, f"长度 {size} 往返失败"


@pytest.mark.parametrize(
    "payload",
    [
        {"s": "中文测试"},
        {"s": "emoji 🎵🎶 混排"},
        {"s": '引号 " 和 \\ 反斜杠'},
        {"s": "换行\n制表\t"},
        {"n": 0, "b": False, "empty": "", "null": None},
        {"nested": {"deep": [1, 2, {"x": "y"}]}},
    ],
)
def test_encoding_round_trips(payload: dict[str, object]) -> None:
    secret = b"TestKey123456789"
    out = crypto.encrypt(payload, secret_key=secret)
    assert _decrypt_params(out["params"], secret) == payload


def test_encrypt_dumps_compact_utf8_not_escaped() -> None:
    """中文不能变成 ``\\uXXXX``：服务端按原字节解析。"""

    secret = b"aaaaaaaaaaaaaaaa"
    out = crypto.encrypt({"s": "中文"}, secret_key=secret)
    inner = _aes_cbc_decrypt_b64(out["params"], secret).decode("ascii")
    plaintext = _aes_cbc_decrypt_b64(inner, PRESET_KEY).decode("utf-8")

    assert "中文" in plaintext
    assert "\\u" not in plaintext
    # 紧凑分隔符：不能有空格
    assert ": " not in plaintext
