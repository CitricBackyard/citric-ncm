"""公开导出与版本号。"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

import pytest

import citric_ncm
from citric_ncm import (
    NcmClient,
    NcmConfig,
    NcmError,
    NcmNotFoundError,
    NcmResponseError,
    NcmTransportError,
    encrypt,
    tools,
)


def test_version_matches_installed_metadata() -> None:
    try:
        installed = version("citric-ncm")
    except PackageNotFoundError:  # 源码树里没装包时跳过，别把测试变成安装检查
        pytest.skip("citric-ncm is not installed in this environment")
    assert citric_ncm.__version__ == installed


def test_every_exported_name_exists() -> None:
    for name in citric_ncm.__all__:
        assert getattr(citric_ncm, name) is not None


def test_tools_module_is_exported() -> None:
    assert citric_ncm.tools is tools


def test_error_hierarchy() -> None:
    assert issubclass(NcmTransportError, NcmError)
    assert issubclass(NcmResponseError, NcmError)
    assert issubclass(NcmNotFoundError, NcmError)
    assert issubclass(NcmNotFoundError, LookupError)


def test_core_types_are_importable() -> None:
    assert NcmClient.__name__ == "NcmClient"
    assert NcmConfig.__name__ == "NcmConfig"
    assert callable(encrypt)
