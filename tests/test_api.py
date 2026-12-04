"""``NcmClient`` 高层方法的离线测试（不联网、不发真请求）。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any, cast

import pytest

from citric_ncm import NcmClient, NcmConfig, WordLyrics
from citric_ncm.errors import NcmError, NcmNotFoundError, NcmResponseError


class _ReplayClient(NcmClient):
    """回放预先塞好的响应；只替换 ``request``，高层编排逻辑照常跑。"""

    def __init__(self, *bodies: Any, config: NcmConfig | None = None) -> None:
        super().__init__(config)
        self.bodies = list(bodies)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def request(self, route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        self.calls.append((route, dict(data or {})))
        if not self.bodies:
            raise AssertionError(f"unexpected request: {route}")
        return self.bodies[0] if len(self.bodies) == 1 else self.bodies.pop(0)


# --------------------------------------------------------------------------- #
# 搜索
# --------------------------------------------------------------------------- #

SEARCH_CASES = {
    "songs": ("songs", "songCount", 1, "song"),
    "albums": ("albums", "albumCount", 10, "album"),
    "artists": ("artists", "artistCount", 100, "artist"),
    "playlists": ("playlists", "playlistCount", 1000, "playlist"),
    "mvs": ("mvs", "mvCount", 1004, "mv"),
    "podcasts": ("djRadios", "djRadiosCount", 1009, "podcast"),
}


async def test_search_returns_the_full_entry() -> None:
    entry = {"id": 1, "name": "歌", "ar": [{"name": "谁"}], "extra": "kept"}
    client = _ReplayClient({"result": {"songs": [entry], "songCount": 9}})

    result = await client.search.songs("测试", limit=2, offset=3)

    assert result == {
        "type": "song",
        "keywords": "测试",
        "total": 9,
        "items": [entry],
    }
    assert client.calls[0] == (
        "/api/cloudsearch/pc",
        {"s": "测试", "type": 1, "limit": 2, "offset": 3, "total": True},
    )


@pytest.mark.parametrize(("method_name", "case"), SEARCH_CASES.items())
async def test_search_uses_the_collection_matching_type(
    method_name: str, case: tuple[str, str, int, str]
) -> None:
    collection, count_field, type_value, expected_type = case
    client = _ReplayClient({"result": {collection: [{"id": 1, "name": "x"}], count_field: 1}})
    method = getattr(client.search, method_name)

    result = await method("x")

    assert result["type"] == expected_type
    assert result["total"] == 1
    assert result["items"][0]["id"] == 1
    assert client.calls[0][1]["type"] == type_value


@pytest.mark.parametrize("limit", [0, -1, 1.5, True])
async def test_search_rejects_invalid_limit(limit: object) -> None:
    client = _ReplayClient({"result": {}})

    with pytest.raises((TypeError, ValueError), match="limit"):
        await client.search.songs("x", limit=cast(Any, limit))


async def test_search_rejects_negative_offset() -> None:
    client = _ReplayClient({"result": {}})

    with pytest.raises(ValueError, match="offset"):
        await client.search.songs("x", offset=-1)


async def test_search_default_keyword_returns_the_data_block() -> None:
    data = {
        "refreshTime": 5000,
        "keywords": [{"showKeyword": "热词", "realkeyword": "热词"}],
    }
    client = _ReplayClient({"code": 200, "data": data})

    result = await client.search.default_keyword()

    assert result is data
    assert client.calls[0] == ("/api/search/default/keyword/get", {})


async def test_search_default_keyword_rejects_a_missing_data_block() -> None:
    client = _ReplayClient({"code": 200})

    with pytest.raises(NcmResponseError, match="data block"):
        await client.search.default_keyword()


async def test_search_suggestions_returns_the_data_block() -> None:
    data = {"recTitle": "建议", "suggests": [{"keyword": "test"}], "recs": []}
    client = _ReplayClient({"code": 200, "data": data})

    result = await client.search.suggestions("test")

    assert result is data
    assert client.calls[0] == (
        "/api/search/pc/suggest/keyword/get",
        {"keyword": "test"},
    )


async def test_search_suggestions_reject_a_missing_data_block() -> None:
    client = _ReplayClient({"code": 200})

    with pytest.raises(NcmResponseError, match="data block"):
        await client.search.suggestions("test")


# --------------------------------------------------------------------------- #
# 歌曲
# --------------------------------------------------------------------------- #


async def test_song_returns_the_raw_entry() -> None:
    entry = {"id": 5, "name": "歌", "extra": "kept"}
    client = _ReplayClient({"songs": [entry]})

    result = await client.song.get(5)

    assert result is entry
    assert client.calls[0] == (
        "/api/v3/song/detail",
        {"c": json.dumps([{"id": 5}])},
    )


async def test_song_raises_when_missing() -> None:
    client = _ReplayClient({"songs": []})

    with pytest.raises(NcmNotFoundError, match="not found"):
        await client.song.get(5)


async def test_song_rejects_non_numeric_id() -> None:
    client = _ReplayClient({})

    with pytest.raises(ValueError, match="song_id"):
        await client.song.get("abc")
    with pytest.raises(TypeError, match="song_id"):
        await client.song.get(True)
    with pytest.raises(TypeError, match="song_id"):
        await client.song.get(cast(Any, 1.5))
    with pytest.raises(TypeError, match="song_id"):
        await client.song.get(cast(Any, float("inf")))


async def test_lyrics_returns_classic_lrc_only() -> None:
    body = {
        "lrc": {"lyric": "[00:01]第一行\n", "version": 1},
        "tlyric": {"lyric": "[00:01]First line\n"},
        "romalrc": {"lyric": ""},
        "nolyric": False,
    }
    client = _ReplayClient(body)

    result = await client.song.lyrics(7)

    assert result.id == 7
    assert result.lrc == "[00:01]第一行\n"
    assert result.translation == "[00:01]First line\n"
    assert result.romaji is None
    assert result.raw is body
    assert not hasattr(result, "yrc")
    assert client.calls == [
        (
            "/api/song/lyric",
            {"id": "7", "lv": -1, "kv": -1, "tv": -1, "rv": -1},
        )
    ]


async def test_word_lyrics_returns_v1_data() -> None:
    yrc = "[1000,2000](1000,500,0)相(1500,500,0)遇\n"
    body = {
        "lrc": {"lyric": "a"},
        "tlyric": {"lyric": "t"},
        "romalrc": {"lyric": "r"},
        "yrc": {"lyric": yrc},
        "ytlrc": {"lyric": "yt"},
    }
    client = _ReplayClient(body)

    result = await client.song.word_lyrics(7)

    assert isinstance(result, WordLyrics)
    assert result.id == 7
    assert result.lrc == "a"
    assert result.translation == "t"
    assert result.romaji == "r"
    assert result.yrc == yrc
    assert result.yrc_translation == "yt"
    assert result.raw is body
    assert client.calls == [
        (
            "/api/song/lyric/v1",
            {
                "id": "7",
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
    ]


async def test_song_url_returns_the_raw_entry() -> None:
    entry = {"id": 1, "url": "http://x/y.mp3", "level": "standard", "extra": "kept"}
    client = _ReplayClient({"data": [entry]})

    result = await client.song.url(1)

    assert result is entry
    assert client.calls[0] == (
        "/api/song/enhance/player/url/v1",
        {"ids": "[1]", "level": "standard", "encodeType": "flac"},
    )


async def test_song_url_rejects_unknown_level() -> None:
    client = _ReplayClient({"data": [{"id": 1, "url": "x"}]})

    with pytest.raises(ValueError, match="level"):
        await client.song.url(1, level="bogus")
    with pytest.raises(TypeError, match="level"):
        await client.song.url(1, level=cast(Any, 1))

    assert client.calls == []


async def test_song_url_rejects_empty_data() -> None:
    client = _ReplayClient({"data": []})

    with pytest.raises(NcmResponseError, match="no data entry"):
        await client.song.url(1)


# --------------------------------------------------------------------------- #
# 歌单 / 专辑
# --------------------------------------------------------------------------- #

PLAYLIST = {
    "playlist": {
        "id": 1,
        "name": "测试歌单",
        "trackCount": 3,
        "trackIds": [{"id": 3}, {"id": 1}, {"id": 2}],
    }
}
SONGS = {
    "songs": [
        {"id": 1, "name": "一"},
        {"id": 2, "name": "二"},
        {"id": 3, "name": "三"},
    ]
}


async def test_playlist_restores_the_playlist_order() -> None:
    client = _ReplayClient(PLAYLIST, SONGS)

    result = await client.playlist.get(1)

    assert result["playlist"]["name"] == "测试歌单"
    assert [song["name"] for song in result["tracks"]] == ["三", "一", "二"]
    assert result["playlist"]["tracks"] == result["tracks"]
    assert result["track_offset"] == 0
    assert result["tracks_truncated"] is False
    assert [route for route, _ in client.calls] == [
        "/api/v6/playlist/detail",
        "/api/v3/song/detail",
    ]


async def test_playlist_respects_track_limit_and_offset() -> None:
    songs = {"songs": [{"id": 1, "name": "一"}, {"id": 2, "name": "二"}]}
    client = _ReplayClient(PLAYLIST, songs)

    result = await client.playlist.get(1, track_limit=2, track_offset=1)

    assert [song["id"] for song in result["tracks"]] == [1, 2]
    assert result["track_offset"] == 1
    assert result["tracks_truncated"] is False
    assert json.loads(client.calls[1][1]["c"]) == [{"id": 1}, {"id": 2}]


async def test_playlist_limit_zero_skips_the_song_request() -> None:
    client = _ReplayClient(PLAYLIST)

    result = await client.playlist.get(1, track_limit=0)

    assert result["tracks"] == []
    assert result["tracks_truncated"] is True
    assert len(client.calls) == 1


async def test_playlist_fetches_songs_in_batches(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("citric_ncm.client.domains.playlist._SONG_BATCH", 2)
    playlist = {
        "playlist": {
            "id": 1,
            "name": "p",
            "trackIds": [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}, {"id": 5}],
        }
    }
    client = _ReplayClient(
        playlist,
        {"songs": [{"id": 1}, {"id": 2}]},
        {"songs": [{"id": 3}, {"id": 4}]},
        {"songs": [{"id": 5}]},
    )

    result = await client.playlist.get(1)

    assert [song["id"] for song in result["tracks"]] == [1, 2, 3, 4, 5]
    assert len(client.calls) == 4


async def test_playlist_rejects_empty_shell() -> None:
    client = _ReplayClient({"playlist": {}})

    with pytest.raises(NcmNotFoundError, match=r"playlist .* not found"):
        await client.playlist.get(1)


async def test_playlist_maps_404_to_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _ReplayClient({})

    async def fail(route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        raise NcmError(route, 404, "missing playlist")

    monkeypatch.setattr(client, "request", fail)

    with pytest.raises(NcmNotFoundError, match="missing playlist"):
        await client.playlist.get(1)


async def test_playlist_preserves_other_api_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _ReplayClient({})

    async def fail(route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        raise NcmError(route, 500, "server error")

    monkeypatch.setattr(client, "request", fail)

    with pytest.raises(NcmError, match="500"):
        await client.playlist.get(1)


ALBUM = {
    "album": {"id": 1, "name": "测试专辑", "size": 3},
    "songs": [
        {"id": 1, "name": "一"},
        {"id": 2, "name": "二"},
        {"id": 3, "name": "三"},
    ],
}


async def test_album_returns_the_full_songs() -> None:
    client = _ReplayClient(ALBUM)

    result = await client.album.get(1)

    assert result["album"]["name"] == "测试专辑"
    assert [song["name"] for song in result["songs"]] == ["一", "二", "三"]
    assert result["songs_truncated"] is False
    assert client.calls[0] == ("/api/v1/album/1", {})


async def test_album_respects_track_limit_and_offset() -> None:
    client = _ReplayClient(ALBUM)

    result = await client.album.get(1, track_limit=1, track_offset=1)

    assert [song["id"] for song in result["songs"]] == [2]
    assert result["songs_offset"] == 1
    assert result["songs_truncated"] is True


async def test_album_rejects_empty_shell() -> None:
    client = _ReplayClient({"album": {}})

    with pytest.raises(NcmNotFoundError, match=r"album .* not found"):
        await client.album.get(1)


async def test_album_maps_404_to_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _ReplayClient({})

    async def fail(route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        raise NcmError(route, 404, "missing album")

    monkeypatch.setattr(client, "request", fail)

    with pytest.raises(NcmNotFoundError, match="missing album"):
        await client.album.get(1)


async def test_album_preserves_other_api_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _ReplayClient({})

    async def fail(route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        raise NcmError(route, 500, "server error")

    monkeypatch.setattr(client, "request", fail)

    with pytest.raises(NcmError, match="500"):
        await client.album.get(1)


# --------------------------------------------------------------------------- #
# 歌手 / 评论
# --------------------------------------------------------------------------- #


async def test_artist_songs_returns_the_raw_body() -> None:
    body = {"songs": [{"id": 1, "name": "x"}], "total": 1, "more": False}
    client = _ReplayClient(body)

    result = await client.artist.songs(1001, limit=5, offset=2)

    assert result is body
    assert client.calls[0] == (
        "/api/v2/artist/songs",
        {"id": "1001", "limit": 5, "offset": 2},
    )


async def test_artist_songs_legacy_returns_the_raw_body() -> None:
    body = {"songs": [{"id": 1, "name": "x"}], "total": 1, "more": False}
    client = _ReplayClient(body)

    result = await client.artist.songs_legacy(1001, limit=5, offset=2)

    assert result is body
    assert client.calls[0] == (
        "/api/v1/artist/songs",
        {"id": "1001", "limit": 5, "offset": 2},
    )


async def test_comments_returns_hot_and_latest() -> None:
    client = _ReplayClient(
        {"hotComments": [{"commentId": 1}], "total": 100},
        {"comments": [{"commentId": 2}], "total": 200, "more": True},
    )

    result = await client.comments.get(7, resource_type="song", limit=3)

    assert result["type"] == "song"
    assert result["total"] == 200
    assert result["hot"][0]["commentId"] == 1
    assert result["latest"][0]["commentId"] == 2
    assert result["more"] is True
    assert [route for route, _ in client.calls] == [
        "/api/v1/resource/hotcomments/R_SO_4_7",
        "/api/v1/resource/comments/R_SO_4_7",
    ]


async def test_comments_keeps_a_zero_latest_total() -> None:
    client = _ReplayClient(
        {"hotComments": [], "total": 100},
        {"comments": [], "total": 0},
    )

    result = await client.comments.get(7)

    assert result["total"] == 0


@pytest.mark.parametrize(
    ("type_key", "prefix"),
    [
        ("song", "R_SO_4_"),
        ("album", "R_AL_3_"),
        ("playlist", "A_PL_0_"),
        ("mv", "R_MV_5_"),
        ("program", "A_DJ_1_"),
    ],
)
async def test_comments_rid_prefix_per_type(type_key: str, prefix: str) -> None:
    client = _ReplayClient({"hotComments": []}, {"comments": []})

    await cast(Any, client).comments.get(7, resource_type=type_key)

    assert client.calls[0][0].endswith(f"{prefix}7")


async def test_comments_normalises_type() -> None:
    client = _ReplayClient({"hotComments": []}, {"comments": []})

    result = await cast(Any, client).comments.get(7, resource_type=" Song ")

    assert result["type"] == "song"
    assert client.calls[0][0].endswith("R_SO_4_7")


async def test_comments_rejects_unknown_type() -> None:
    client = _ReplayClient({})

    with pytest.raises(ValueError, match="resource_type must be one of"):
        await cast(Any, client).comments.get(7, resource_type="book")

    assert client.calls == []


# --------------------------------------------------------------------------- #
# 发现
# --------------------------------------------------------------------------- #


async def test_toplists_returns_the_raw_body() -> None:
    body = {"list": [{"id": 1, "name": "榜"}], "artistToplist": {"name": "歌手榜"}}
    client = _ReplayClient(body)

    result = await client.toplists.get()

    assert result is body


async def test_toplists_groups_returns_the_raw_body() -> None:
    body = {"code": 200, "data": [{"name": "榜单推荐", "list": [{"id": 1}]}]}
    client = _ReplayClient(body)

    result = await client.toplists.groups()

    assert result is body
    assert client.calls[0] == ("/api/toplist/detail/v2", {})


async def test_playlist_categories_returns_the_raw_body() -> None:
    body = {"code": 200, "playlists": [{"id": 1}], "playlistIds": [1]}
    client = _ReplayClient(body)

    result = await client.playlist.categories()

    assert result is body
    assert client.calls[0] == ("/api/playlist/category/list", {})


async def test_highquality_playlists_sends_paging_params() -> None:
    body = {"code": 200, "playlists": [{"id": 1}], "more": True}
    client = _ReplayClient(body)

    result = await client.playlist.high_quality(category="电子", limit=5, last_timestamp=9)

    assert result is body
    assert client.calls[0] == (
        "/api/playlist/highquality/list",
        {"cat": "电子", "limit": 5, "lasttime": 9},
    )


async def test_highquality_playlists_rejects_negative_last_timestamp() -> None:
    client = _ReplayClient({"code": 200})

    with pytest.raises(ValueError, match="last_timestamp"):
        await client.playlist.high_quality(last_timestamp=-1)


@pytest.mark.parametrize(("image_fm", "expected"), [(True, 1), (False, 0)])
async def test_private_radio_maps_the_flag(image_fm: bool, expected: int) -> None:
    body = {"code": 200, "data": [{"id": 1}]}
    client = _ReplayClient(body)

    result = await client.discovery.private_radio(image_fm=image_fm)

    assert result is body
    assert client.calls[0] == ("/api/v1/radio/get", {"imageFm": expected})


async def test_recent_plays_sends_the_limit() -> None:
    body = {"code": 200, "data": {"title": None, "resources": None}}
    client = _ReplayClient(body)

    result = await client.discovery.recent_plays(limit=3)

    assert result is body
    assert client.calls[0] == ("/api/pc/recent/listen/list", {"limit": 3})


async def test_recommended_playlists_returns_full_entries() -> None:
    entries = [{"id": 1, "name": "歌单", "extra": "kept"}]
    client = _ReplayClient({"result": entries})

    result = await client.discovery.recommended_playlists(limit=3)

    assert result == entries
    assert client.calls[0][1] == {"limit": 3, "total": True, "n": 1000}


async def test_recommended_playlists_tolerates_a_missing_result() -> None:
    client = _ReplayClient({"code": 200})

    assert await client.discovery.recommended_playlists() == []


async def test_new_songs_returns_full_entries() -> None:
    entries = [{"id": 1, "name": "外层", "song": {"id": 1, "name": "歌"}}]
    client = _ReplayClient({"result": entries})

    result = await client.discovery.new_songs(limit=3)

    assert result == entries
    assert client.calls[0][1] == {"limit": 3}


# --------------------------------------------------------------------------- #
# 播客 / 节目
# --------------------------------------------------------------------------- #


async def test_get_podcast_returns_the_raw_body() -> None:
    body = {"code": 200, "djRadio": {"id": 1, "name": "播客"}}
    client = _ReplayClient(body)

    result = await client.podcast.get("1")

    assert result is body
    assert client.calls[0] == ("/api/djradio/get", {"id": 1})


async def test_get_podcast_categories_returns_the_raw_body() -> None:
    body = {"code": 200, "data": [{"id": 11, "name": "知识"}]}
    client = _ReplayClient(body)

    result = await client.podcast.categories()

    assert result is body
    assert client.calls[0] == ("/api/djradio/category/excludehot", {})


async def test_get_podcast_programs_sends_paging_and_order() -> None:
    body = {"code": 200, "count": 1, "more": False, "programs": [{"id": 1}]}
    client = _ReplayClient(body)

    result = await client.podcast.programs(2, limit=5, offset=3, asc=True)

    assert result is body
    assert client.calls[0] == (
        "/api/dj/program/byradio",
        {"radioId": 2, "limit": 5, "offset": 3, "asc": True},
    )


async def test_get_podcast_programs_rejects_non_bool_asc() -> None:
    client = _ReplayClient({"code": 200})

    with pytest.raises(TypeError, match="asc"):
        await client.podcast.programs(2, asc=cast(Any, 1))

    assert client.calls == []


async def test_get_program_returns_the_raw_body() -> None:
    body = {"code": 200, "program": {"id": 1, "name": "节目"}}
    client = _ReplayClient(body)

    result = await client.podcast.program("1")

    assert result is body
    assert client.calls[0] == ("/api/dj/program/detail", {"id": 1})


# --------------------------------------------------------------------------- #
# 登录态
# --------------------------------------------------------------------------- #


async def test_auth_refresh_adds_os_appver_and_returns_the_body() -> None:
    body = {"code": 200}
    client = _ReplayClient(body)

    result = await client.auth.refresh()

    assert result is body
    assert client.calls[0] == ("/api/login/token/refresh", {})
    assert client.cookies["os"] == "pc"
    assert client.cookies["appver"] == "2.10.13"
    defaults = [cookie for cookie in client.cookies.jar if cookie.name in {"os", "appver"}]
    assert {cookie.domain for cookie in defaults} == {".music.163.com"}


async def test_auth_refresh_keeps_existing_os_appver() -> None:
    client = _ReplayClient({"code": 200})
    client.cookies.update({"os": "android", "appver": "9.0"})

    await client.auth.refresh()

    assert client.cookies["os"] == "android"
    assert client.cookies["appver"] == "9.0"


# --------------------------------------------------------------------------- #
# 补充接口
# --------------------------------------------------------------------------- #


async def test_chorus_returns_segments() -> None:
    body = {"code": 200, "chorus": [{"id": 1, "startTime": 1, "endTime": 2}]}
    client = _ReplayClient(body)

    result = await client.song.chorus(7)

    assert result is body
    assert client.calls[0] == ("/api/song/chorus", {"ids": "[7]"})


async def test_comment_carousel_returns_the_data_block() -> None:
    body = {"code": 200, "data": {"cursor": 1, "hasMore": True, "comments": []}}
    client = _ReplayClient(body)

    result = await client.comments.carousel(7, cursor=2)

    assert result is body
    assert client.calls[0] == (
        "/api/comment/pc/song/mode/initial/carousel",
        {"songId": 7, "cursor": 2},
    )


async def test_playlist_tags_returns_the_raw_body() -> None:
    body = {"code": 200, "tags": [{"id": 1, "name": "华语"}], "categories": {"0": "语种"}}
    client = _ReplayClient(body)

    result = await client.playlist.tags()

    assert result is body
    assert client.calls[0] == ("/api/playlist/tags", {})


async def test_playlist_stats_returns_the_raw_body() -> None:
    body = {"code": 200, "commentCount": 1, "playCount": 2}
    client = _ReplayClient(body)

    result = await client.playlist.stats("1")

    assert result is body
    assert client.calls[0] == ("/api/playlist/detail/dynamic", {"id": 1})


async def test_album_stats_returns_the_raw_body() -> None:
    body = {"code": 200, "commentCount": 1, "subCount": 2}
    client = _ReplayClient(body)

    result = await client.album.stats("1")

    assert result is body
    assert client.calls[0] == ("/api/album/detail/dynamic", {"id": 1})


async def test_search_charts_returns_the_raw_body() -> None:
    body = {"code": 200, "data": {"tabInfo": {}, "itemInfo": {}, "items": {}}}
    client = _ReplayClient(body)

    result = await client.search.charts()

    assert result is body
    assert client.calls[0] == ("/api/search/pc/chart/list", {})


async def test_new_id_endpoints_reject_bad_ids() -> None:
    client = _ReplayClient({})

    with pytest.raises(ValueError, match="song_id"):
        await client.song.chorus("abc")
    with pytest.raises(ValueError, match="song_id"):
        await client.comments.carousel("abc")
    with pytest.raises(ValueError, match="playlist_id"):
        await client.playlist.stats("abc")
    with pytest.raises(ValueError, match="album_id"):
        await client.album.stats("abc")
