"""构建产物的冒烟测试。

``uv build`` 之后用隔离环境运行：

    uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py

只走离线路径，目标是证明装出来的 wheel / sdist 能 import 并产出合法的加密参数。
"""

from __future__ import annotations

from importlib.metadata import version as distribution_version

from citric_ncm import NcmClient, NcmConfig, NcmError, __version__, encrypt
from citric_ncm.tools import song_summary


def main() -> None:
    assert distribution_version("citric-ncm") == __version__

    config = NcmConfig()
    assert config.timeout > 0
    assert config.default_limit == 10

    client = NcmClient(config)
    assert client.config is config
    assert client.cookie_snapshot() == {}

    payload = encrypt({"id": 1})
    assert set(payload) == {"params", "encSecKey"}
    assert len(payload["encSecKey"]) == 256

    summary = song_summary({"id": 1, "name": "x", "ar": [{"name": "y"}]})
    assert summary["name"] == "x"
    assert issubclass(NcmError, RuntimeError)

    print(f"citric-ncm {__version__} smoke test passed")


if __name__ == "__main__":
    main()
