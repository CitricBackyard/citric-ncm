"""歌曲、歌单、评论与榜单接口。"""

from __future__ import annotations

import json
from typing import Any, cast

from .._validation import limit as _limit
from .._validation import offset as _offset
from .._validation import track_limit as _track_limit
from ..errors import NcmNotFoundError, NcmResponseError
from ..types import (
    Album,
    AlbumResult,
    ArtistSongsResult,
    ArtistSongsV2Result,
    CommentsResult,
    CommentType,
    HighQualityPlaylistsResult,
    Lyrics,
    NewSongEntry,
    Playlist,
    PlaylistCategoriesResult,
    PlaylistResult,
    PrivateRadioResult,
    RecentPlaysResult,
    Song,
    SongURL,
    ToplistsResult,
    ToplistsV2Result,
)
from ._helpers import (
    _COMMENT_TYPES,
    _SONG_BATCH,
    _dict_entries,
    _lyric_text,
    _normalise_type,
    _numeric_id,
    _page,
)
from ._protocol import _ClientProtocol


class _ContentApi:
    async def get_song(self: _ClientProtocol, song_id: int | str) -> Song:
        """歌曲详情（完整原始条目）。"""

        numeric_id = _numeric_id(song_id, name="song_id")
        route = "/api/v3/song/detail"
        body = await self.request(route, {"c": json.dumps([{"id": numeric_id}])})
        songs = _dict_entries(body, "songs")
        if not songs:
            raise NcmNotFoundError(route, message=f"song {song_id} not found")
        return cast("Song", songs[0])

    async def get_lyrics(
        self: _ClientProtocol,
        song_id: int | str,
        *,
        word_by_word: bool = False,
    ) -> Lyrics:
        """原样 LRC 文本，不解析、不截断。

        ``word_by_word=True`` 时多打一次 ``/api/song/lyric/v1``，额外返回逐字歌词
        ``yrc`` 与 ``yrc_translation``。``lrc`` 仍取老接口。
        """

        numeric_id = _numeric_id(song_id, name="song_id")
        body = await self.request(
            "/api/song/lyric",
            {"id": str(numeric_id), "lv": -1, "kv": -1, "tv": -1, "rv": -1},
        )
        yrc = None
        yrc_translation = None
        v1: dict[str, Any] | None = None
        if word_by_word:
            v1 = await self.request(
                "/api/song/lyric/v1",
                {
                    "id": str(numeric_id),
                    "cp": False,
                    "lv": 0,
                    "tv": 0,
                    "rv": 0,
                    "kv": 0,
                    "yv": 0,
                    "ytv": 0,
                    "yrv": 0,
                },
            )
            yrc = _lyric_text(v1, "yrc")
            yrc_translation = _lyric_text(v1, "ytlrc")

        return Lyrics(
            id=song_id,
            lrc=_lyric_text(body, "lrc"),
            translation=_lyric_text(body, "tlyric"),
            romaji=_lyric_text(body, "romalrc"),
            yrc=yrc,
            yrc_translation=yrc_translation,
            raw=body,
            raw_v1=v1,
        )

    async def get_song_url(
        self: _ClientProtocol,
        song_id: int | str,
        *,
        level: str = "standard",
    ) -> SongURL:
        """播放直链（返回 ``data[0]`` 的完整条目）。

        能拿到哪一档取决于账号与歌曲的 ``fee``。``fee`` 非 0 的歌在匿名态下
        ``url`` 是 ``None``，这是接口的正常行为。
        """

        numeric_id = _numeric_id(song_id, name="song_id")
        route = "/api/song/enhance/player/url/v1"
        body = await self.request(
            route,
            {"ids": f"[{numeric_id}]", "level": level, "encodeType": "flac"},
        )
        data = body.get("data")
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            raise NcmResponseError(route, None, "response contains no data entry")
        return cast("SongURL", data[0])

    async def get_playlist(
        self: _ClientProtocol,
        playlist_id: int | str,
        *,
        track_limit: int | None = None,
        track_offset: int = 0,
    ) -> PlaylistResult:
        """歌单详情与完整曲目。

        ``track_limit=None`` 取从 ``track_offset`` 开始的全部曲目；``0`` 只取歌单元数据；
        正数是上限。曲目按歌单顺序返回。
        """

        numeric_id = _numeric_id(playlist_id, name="playlist_id")
        limit = _track_limit(track_limit)
        offset = _offset(track_offset, name="track_offset")
        route = "/api/v6/playlist/detail"
        body = await self.request(route, {"id": str(numeric_id), "n": 100000, "s": 8})
        playlist = body.get("playlist")
        if not isinstance(playlist, dict) or not (playlist.get("id") or playlist.get("name")):
            raise NcmNotFoundError(route, message=f"playlist {playlist_id} not found")

        track_ids: list[int] = []
        for entry in _dict_entries(playlist, "trackIds"):
            raw_id = entry.get("id")
            if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                track_ids.append(raw_id)
        picked, truncated = _page(track_ids, limit=limit, offset=offset)
        tracks = await self._songs_by_id(picked)
        return {
            "playlist": cast("Playlist", playlist),
            "tracks": tracks,
            "track_offset": offset,
            "tracks_truncated": truncated,
        }

    async def get_album(
        self: _ClientProtocol,
        album_id: int | str,
        *,
        track_limit: int | None = None,
        track_offset: int = 0,
    ) -> AlbumResult:
        """专辑详情与完整歌曲。``track_limit`` / ``track_offset`` 语义同 :meth:`get_playlist`。"""

        numeric_id = _numeric_id(album_id, name="album_id")
        limit = _track_limit(track_limit)
        offset = _offset(track_offset, name="track_offset")
        route = f"/api/v1/album/{numeric_id}"
        body = await self.request(route, {})
        album = body.get("album")
        if not isinstance(album, dict) or not (album.get("id") or album.get("name")):
            raise NcmNotFoundError(route, message=f"album {album_id} not found")

        songs = _dict_entries(body, "songs")
        selected, truncated = _page(songs, limit=limit, offset=offset)
        return {
            "album": cast("Album", album),
            "songs": cast("list[Song]", selected),
            "songs_truncated": truncated,
        }

    async def _songs_by_id(self: _ClientProtocol, song_ids: list[int]) -> list[Song]:
        """按 id 批量取歌曲，按传入顺序返回；缺失的 id 跳过。"""

        if not song_ids:
            return []
        by_id: dict[int, Song] = {}
        for start in range(0, len(song_ids), _SONG_BATCH):
            chunk = song_ids[start : start + _SONG_BATCH]
            body = await self.request(
                "/api/v3/song/detail",
                {"c": json.dumps([{"id": song_id} for song_id in chunk])},
            )
            for entry in _dict_entries(body, "songs"):
                raw_id = entry.get("id")
                if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                    by_id[raw_id] = cast("Song", entry)
        return [by_id[song_id] for song_id in song_ids if song_id in by_id]

    async def get_artist_songs(
        self: _ClientProtocol,
        artist_id: int | str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSongsResult:
        """歌手作品（接口原始响应，``/api/v1/artist/songs``）。"""

        numeric_id = _numeric_id(artist_id, name="artist_id")
        count = _limit(limit)
        start = _offset(offset)
        body = await self.request(
            "/api/v1/artist/songs",
            {"id": str(numeric_id), "limit": count, "offset": start},
        )
        return cast("ArtistSongsResult", body)

    async def get_artist_songs_v2(
        self: _ClientProtocol,
        artist_id: int | str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSongsV2Result:
        """歌手作品的新版接口（``/api/v2/artist/songs``）。"""

        numeric_id = _numeric_id(artist_id, name="artist_id")
        count = _limit(limit)
        start = _offset(offset)
        body = await self.request(
            "/api/v2/artist/songs",
            {"id": str(numeric_id), "limit": count, "offset": start},
        )
        return cast("ArtistSongsV2Result", body)

    async def get_comments(
        self: _ClientProtocol,
        resource_id: int | str,
        *,
        type: CommentType = "song",
        limit: int = 20,
        offset: int = 0,
    ) -> CommentsResult:
        """评论：热评与按时间倒序的最新评论。"""

        type_key = _normalise_type(type, _COMMENT_TYPES)
        template = _COMMENT_TYPES[type_key]

        numeric_id = _numeric_id(resource_id, name="resource_id")
        rid = template.format(id=numeric_id)
        count = _limit(limit)
        start = _offset(offset)

        hot_body = await self.request(
            f"/api/v1/resource/hotcomments/{rid}",
            {"rid": numeric_id, "limit": count, "offset": start},
        )
        latest_body = await self.request(
            f"/api/v1/resource/comments/{rid}",
            {"rid": numeric_id, "limit": count, "offset": start},
        )
        hot = _dict_entries(hot_body, "hotComments")
        latest = _dict_entries(latest_body, "comments")
        total = latest_body.get("total")
        if total is None:
            total = hot_body.get("total")
        return cast(
            "CommentsResult",
            {
                "type": type_key,
                "resource_id": resource_id,
                "total": total,
                "offset": start,
                "more": latest_body.get("more"),
                "hot": hot,
                "latest": latest,
            },
        )

    async def get_toplists(self: _ClientProtocol) -> ToplistsResult:
        """所有排行榜（接口原始响应）。"""

        body = await self.request("/api/toplist", {})
        return cast("ToplistsResult", body)

    async def get_toplists_v2(self: _ClientProtocol) -> ToplistsV2Result:
        """新版榜单聚合（``/api/toplist/detail/v2``），按分组返回榜单和前三首。"""

        body = await self.request("/api/toplist/detail/v2", {})
        return cast("ToplistsV2Result", body)

    async def get_playlist_categories(self: _ClientProtocol) -> PlaylistCategoriesResult:
        """歌单分类页：分类横幅、推荐歌单、歌单 id 与精品歌单入口。"""

        body = await self.request("/api/playlist/category/list", {})
        return cast("PlaylistCategoriesResult", body)

    async def get_highquality_playlists(
        self: _ClientProtocol,
        *,
        cat: str = "全部",
        limit: int = 30,
        lasttime: int = 0,
    ) -> HighQualityPlaylistsResult:
        """精品歌单，``lasttime`` 用于翻页。"""

        count = _limit(limit)
        stamp = _offset(lasttime, name="lasttime")
        body = await self.request(
            "/api/playlist/highquality/list",
            {"cat": cat, "limit": count, "lasttime": stamp},
        )
        return cast("HighQualityPlaylistsResult", body)

    async def get_private_radio(
        self: _ClientProtocol,
        *,
        image_fm: bool = True,
    ) -> PrivateRadioResult:
        """私人 FM 推荐曲目；登录后内容会随账号变化。"""

        body = await self.request(
            "/api/v1/radio/get",
            {"imageFm": 1 if image_fm else 0},
        )
        return cast("PrivateRadioResult", body)

    async def get_recent_plays(
        self: _ClientProtocol,
        *,
        limit: int = 30,
    ) -> RecentPlaysResult:
        """最近播放；匿名请求通常只得到空数据，需要登录 cookie。"""

        count = _limit(limit)
        body = await self.request("/api/pc/recent/listen/list", {"limit": count})
        return cast("RecentPlaysResult", body)

    async def get_recommended_playlists(
        self: _ClientProtocol,
        *,
        limit: int = 10,
    ) -> list[Playlist]:
        """推荐歌单。"""

        count = _limit(limit)
        body = await self.request(
            "/api/personalized/playlist",
            {"limit": count, "total": True, "n": 1000},
        )
        return [cast("Playlist", entry) for entry in _dict_entries(body, "result")]

    async def get_new_songs(self: _ClientProtocol, *, limit: int = 10) -> list[NewSongEntry]:
        """推荐新歌。"""

        count = _limit(limit)
        body = await self.request("/api/personalized/newsong", {"limit": count})
        return [cast("NewSongEntry", entry) for entry in _dict_entries(body, "result")]
