"""最小可运行示例：搜索、歌曲详情、歌词与歌单。

运行：

    uv run python examples/quickstart.py
"""

from __future__ import annotations

import asyncio

from citric_ncm import NcmClient


async def main() -> None:
    async with NcmClient() as client:
        result = await client.search("罗小黑", type="song", limit=3)
        print(f"搜索命中 {result['total']} 条：")
        for song in result["items"]:
            artists = "、".join(
                artist.get("name", "") if isinstance(artist, dict) else str(artist)
                for artist in song.get("ar") or song.get("artists") or []
            )
            print(f"  {song['name']} - {artists}")

        song = await client.get_song(33891982)
        album = (song.get("al") or {}).get("name")
        print(f"\n歌曲：{song['name']} / {album}")

        lyrics = await client.get_lyrics(33891982)
        for line in (lyrics.lrc or "").splitlines()[:3]:
            print(f"  {line}")

        playlist = await client.get_playlist(24381616, track_limit=5)
        print(f"\n歌单：{playlist['playlist']['name']}，列出 {len(playlist['tracks'])} 首")


if __name__ == "__main__":
    asyncio.run(main())
