"""构建产物的冒烟测试。

``uv build`` 之后用隔离环境运行：

    uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py

只走离线路径，目标是证明装出来的 wheel / sdist 能 import 并产出合法的加密参数。
"""

from __future__ import annotations

from importlib.metadata import version as distribution_version

from citric_ncm import (
    KEY_163_PREFIX,
    Lyrics,
    NcmClient,
    NcmConfig,
    NcmError,
    NeteaseMetadata,
    WordLyrics,
    __version__,
    decrypt_163_key,
    encrypt,
    types,
)


def main() -> None:
    assert distribution_version("citric-ncm") == __version__

    config = NcmConfig()
    assert config.timeout > 0
    assert config.min_request_interval >= 0

    client = NcmClient(config)
    assert client.config is config
    assert client.cookie_snapshot() == {}

    payload = encrypt({"id": 1})
    assert set(payload) == {"params", "encSecKey"}
    assert len(payload["encSecKey"]) == 256

    assert KEY_163_PREFIX == "163 key(Don't modify):"
    assert callable(decrypt_163_key)
    assert Lyrics.__name__ == "Lyrics"
    assert WordLyrics.__name__ == "WordLyrics"
    assert NeteaseMetadata.__name__ == "NeteaseMetadata"
    assert types.Song is not None
    assert issubclass(NcmError, RuntimeError)

    print(f"citric-ncm {__version__} smoke test passed")


if __name__ == "__main__":
    main()
