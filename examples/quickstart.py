"""最小可运行示例：搜索、歌曲详情与歌词。

运行：

    uv run python examples/quickstart.py
"""

from __future__ import annotations

import asyncio

from citric_ncm import NcmClient, tools


async def main() -> None:
    async with NcmClient() as client:
        result = await tools.search(client, keywords="罗小黑", limit=3)
        print(f"搜索命中 {result['total']} 条：")
        for item in result["items"]:
            print(f"  {item['name']} - {'、'.join(item.get('artists', []))}")

        song = await tools.song_detail(client, song_id=33891982)
        print(f"\n歌曲：{song['name']} / {song.get('album')} / {song.get('duration')}")

        lyrics = await tools.raw_lyrics(client, song_id=33891982)
        first_lines = (lyrics.get("lrc") or "").splitlines()[:3]
        print("\n歌词开头：")
        for line in first_lines:
            print(f"  {line}")


if __name__ == "__main__":
    asyncio.run(main())
