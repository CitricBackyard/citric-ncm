"""真实请求的 opt-in 联测。

默认跳过，CI 保持离线。手动运行：

    CITRIC_NCM_LIVE=1 uv run pytest
    CITRIC_NCM_LIVE=1 uv run pytest tests/test_live.py --no-cov

Windows PowerShell：

    $env:CITRIC_NCM_LIVE='1'; uv run pytest
    $env:CITRIC_NCM_LIVE='1'; uv run pytest tests/test_live.py --no-cov

这些用例匿名请求真实接口，可能被 ``-462`` 风控挡住；失败时先换出口或稍后再试。
"""

from __future__ import annotations

import os

import pytest

from citric_ncm import NcmClient

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.environ.get("CITRIC_NCM_LIVE") != "1",
        reason="set CITRIC_NCM_LIVE=1 to run real network tests",
    ),
]


async def test_search_returns_items() -> None:
    async with NcmClient() as client:
        result = await client.search("test", type="song", limit=1)

    assert result["type"] == "song"
    assert result["items"], "real search returned no items"


async def test_song_detail_and_lyrics() -> None:
    async with NcmClient() as client:
        song = await client.song(33891982)
        lyrics = await client.lyrics(33891982)

    assert song["id"] == 33891982
    assert lyrics.id == 33891982
    assert lyrics.lrc, "expected the reference song to have lyrics"
