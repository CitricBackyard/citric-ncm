"""Smoke test for built distributions.

Run after ``uv build`` with an isolated environment:

    uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py

It only exercises offline code paths. The goal is to prove that the installed
wheel/sdist can import the package and produce a valid encrypted payload.
"""

from __future__ import annotations

from citric_ncm import NcmClient, NcmConfig, NcmError, __version__, encrypt
from citric_ncm.tools import song_summary


def main() -> None:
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
