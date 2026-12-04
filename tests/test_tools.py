"""``tools`` 的离线测试（不联网、不发真请求）。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from citric_ncm.client import NcmClient
from citric_ncm.config import NcmConfig
from citric_ncm.errors import NcmError, NcmNotFoundError
from citric_ncm.tools import (
    SEARCH_TYPES,
    album_detail,
    album_summary,
    artist_songs,
    artist_summary,
    comment_summary,
    comments,
    mv_summary,
    new_songs,
    playlist_detail,
    playlist_summary,
    raw_lyrics,
    recommended_playlists,
    search,
    song_detail,
    song_summary,
    song_url,
    toplists,
)


class _FakeClient(NcmClient):
    """替身客户端。

    回放预先塞好的 body：给一个 dict 就一直回它，给多个就按顺序一条条回
    （歌单是两步请求，需要这个）。
    """

    def __init__(self, *bodies: Any, config: NcmConfig | None = None) -> None:
        super().__init__(config)
        self.bodies = list(bodies)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def request(self, route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        self.calls.append((route, dict(data or {})))
        if not self.bodies:
            raise AssertionError(f"the fake client received an unexpected request: {route}")
        # 只有一条就一直回它
        return self.bodies[0] if len(self.bodies) == 1 else self.bodies.pop(0)


# --------------------------------------------------------------------------- #
# 投影
# --------------------------------------------------------------------------- #


def test_song_summary_new_fields() -> None:
    song = {
        "id": 10001,
        "name": "测试歌曲",
        "ar": [{"name": "测试歌手"}],
        "al": {"name": "测试专辑", "id": 20001},
        "dt": 62840,
        "fee": 0,
    }
    summary = song_summary(song)
    assert summary == {
        "id": 10001,
        "name": "测试歌曲",
        "artists": ["测试歌手"],
        "album": "测试专辑",
        "album_id": 20001,
        "duration_ms": 62840,
        "duration": "01:02",
        "fee": 0,  # 0 不该被 compact 吃掉
        "url": "https://music.163.com/#/song?id=10001",
    }


def test_song_summary_old_fields_and_missing() -> None:
    """老接口给的是 artists / album / duration，且可能啥都没有。"""

    summary = song_summary({"artists": ["甲", "乙"], "album": "某专辑", "duration": 120000})
    assert summary["artists"] == ["甲", "乙"]
    assert summary["album"] == "某专辑"
    assert summary["duration"] == "02:00"
    assert "id" not in summary
    assert song_summary({}) == {}


def test_song_summary_accepts_plain_string_artists() -> None:
    """``artists`` 的元素有时是字符串而不是 dict。"""

    assert song_summary({"artists": ["甲"]})["artists"] == ["甲"]


def test_song_summary_album_as_plain_string() -> None:
    """老格式里 ``album`` 可能直接就是专辑名字符串，不是对象。"""

    summary = song_summary({"name": "x", "album": "某专辑"})
    assert summary["album"] == "某专辑"
    assert "album_id" not in summary


def test_search_types_cover_documented_values() -> None:
    assert SEARCH_TYPES["song"] == 1
    assert SEARCH_TYPES["album"] == 10
    assert SEARCH_TYPES["artist"] == 100
    assert SEARCH_TYPES["playlist"] == 1000
    assert SEARCH_TYPES["mv"] == 1004


def test_comment_summary() -> None:
    summary = comment_summary(
        {
            "commentId": 1,
            "user": {"nickname": "谁", "userId": 42},
            "content": "好听",
            "timeStr": "2015-08-25",
            "likedCount": 0,  # 0 是个有意义的数，别被吞掉
            "beReplied": [{"x": 1}, {"x": 2}],
        }
    )
    assert summary["user"] == "谁"
    assert summary["user_id"] == 42
    assert summary["liked"] == 0
    assert summary["replies"] == 2
    assert summary["time"] == "2015-08-25"


def test_comment_summary_truncates_long_content() -> None:
    summary = comment_summary({"content": "字" * 500}, max_chars=100)
    assert len(summary["content"]) < 500
    assert "truncated" in summary["content"]


def test_comment_time_prefers_the_timestamp_over_the_server_string() -> None:
    """``timeStr`` 是服务端按自己的时区渲染的；有时就按 display_timezone 算。"""

    summary = comment_summary(
        {"time": 1755532800000, "timeStr": "1999-01-01", "content": "x"},
        tz=ZoneInfo("UTC"),
    )

    assert summary["time"] == "2025-08-18"


# --------------------------------------------------------------------------- #
# 搜索
# --------------------------------------------------------------------------- #


async def test_search_projects_and_passes_params() -> None:
    fake = _FakeClient(
        {
            "code": 200,
            "result": {
                "songCount": 325,
                "songs": [{"id": 1, "name": "歌", "ar": [{"name": "谁"}], "dt": 90000}],
            },
        }
    )

    result = await search(fake, keywords="测试关键词", limit=3)

    assert result["total"] == 325
    assert result["type"] == "song"
    assert result["items"][0]["duration"] == "01:30"
    route, params = fake.calls[0]
    assert route == "/api/cloudsearch/pc"
    assert params == {"s": "测试关键词", "type": 1, "limit": 3, "offset": 0, "total": True}


async def test_search_rejects_bad_type() -> None:
    fake = _FakeClient({"result": {}})
    with pytest.raises(ValueError, match="type must be one of"):
        await search(fake, keywords="x", type="book")
    assert fake.calls == []


async def test_search_uses_default_limit() -> None:
    fake = _FakeClient({"result": {"songs": []}}, config=NcmConfig(default_limit=7))
    await search(fake, keywords="x")
    assert fake.calls[0][1]["limit"] == 7


async def test_search_rejects_zero_limit() -> None:
    fake = _FakeClient({"result": {}})
    with pytest.raises(ValueError, match="limit"):
        await search(fake, keywords="x", limit=0)
    assert fake.calls == []


async def test_search_rejects_negative_offset() -> None:
    fake = _FakeClient({"result": {}})
    with pytest.raises(ValueError, match="offset"):
        await search(fake, keywords="x", offset=-1)
    assert fake.calls == []


# --------------------------------------------------------------------------- #
# 歌曲
# --------------------------------------------------------------------------- #


async def test_song_detail_sends_c_param() -> None:
    """详情接口要的是 ``c=[{"id": n}]`` 这种 JSON 字符串，不是 ids。"""

    fake = _FakeClient({"code": 200, "songs": [{"id": 5, "name": "歌"}]})
    result = await song_detail(fake, song_id="5")

    route, params = fake.calls[0]
    assert route == "/api/v3/song/detail"
    assert json.loads(params["c"]) == [{"id": 5}]
    assert result["name"] == "歌"


async def test_song_detail_raises_when_empty() -> None:
    client = _FakeClient({"code": 200, "songs": []})
    with pytest.raises(NcmNotFoundError, match="not found"):
        await song_detail(client, song_id="1")


async def test_song_url_unavailable_is_normal() -> None:
    client = _FakeClient({"code": 200, "data": [{"url": None, "fee": 1, "code": -110}]})

    result = await song_url(client, song_id="1")

    assert result["available"] is False
    assert result["fee"] == 1
    assert result["code"] == -110
    assert "VIP" in result["message"]


async def test_song_url_available() -> None:
    client = _FakeClient(
        {
            "code": 200,
            "data": [{"url": "http://x/y.mp3", "br": 320000, "size": 123, "type": "mp3", "fee": 0}],
        }
    )

    result = await song_url(client, song_id="1")

    assert result["available"] is True
    assert result["url"] == "http://x/y.mp3"
    assert result["br"] == 320000


async def test_song_url_passes_level() -> None:
    fake = _FakeClient({"code": 200, "data": [{"url": "http://x/y.flac", "level": "lossless"}]})
    await song_url(fake, song_id="7", level="lossless")

    route, params = fake.calls[0]
    assert route == "/api/song/enhance/player/url/v1"
    assert params["level"] == "lossless"
    assert params["ids"] == "[7]"


async def test_song_url_rejects_non_numeric_id() -> None:
    """``"1,2"`` 直接拼进 ``[...]`` 会悄悄变成批量查询；和 song_detail 一样先转 int。"""

    fake = _FakeClient({"code": 200, "data": [{}]})
    with pytest.raises(ValueError):
        await song_url(fake, song_id="1,2")
    assert fake.calls == []


# --------------------------------------------------------------------------- #
# 歌单（两步请求）
# --------------------------------------------------------------------------- #

PLAYLIST_BODY = {
    "code": 200,
    "playlist": {
        "id": 24381616,
        "name": "测试歌单",
        "trackCount": 4,
        "subscribedCount": 100,
        "commentCount": 7,
        "updateTime": 1755532800000,
        "creator": {"nickname": "测试用户", "userId": 1000},
        "trackIds": [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}],
    },
}


async def test_playlist_detail_two_steps_and_restores_order() -> None:
    """详情只给 trackIds，要再取一次 song/detail；返回顺序必须按歌单顺序还原。"""

    detail = {
        "code": 200,
        # 故意把顺序打乱：接口不保证顺序，而歌单顺序本身是信息
        "songs": [{"id": 3, "name": "三"}, {"id": 1, "name": "一"}, {"id": 2, "name": "二"}],
    }
    fake = _FakeClient(
        PLAYLIST_BODY,
        detail,
        config=NcmConfig(max_playlist_tracks=10, display_timezone="Asia/Shanghai"),
    )

    result = await playlist_detail(fake, playlist_id="24381616")

    assert [t["name"] for t in result["tracks"]] == ["一", "二", "三"]
    assert [t["position"] for t in result["tracks"]] == [1, 2, 3]
    assert result["track_count"] == 4
    assert result["tracks_truncated"] is False
    assert result["subscribed_count"] == 100
    assert result["update_time"] == "2025-08-19"

    calls = fake.calls
    assert calls[0][0] == "/api/v6/playlist/detail"
    assert calls[1][0] == "/api/v3/song/detail"
    assert json.loads(calls[1][1]["c"]) == [
        {"id": 1},
        {"id": 2},
        {"id": 3},
        {"id": 4},
    ]


async def test_playlist_detail_truncates_but_keeps_true_count() -> None:
    """截断只影响列出的曲目数，track_count 必须还是歌单真实总数。"""

    fake = _FakeClient(
        PLAYLIST_BODY,
        {"code": 200, "songs": [{"id": 1, "name": "一"}, {"id": 2, "name": "二"}]},
        config=NcmConfig(max_playlist_tracks=2),
    )

    result = await playlist_detail(fake, playlist_id="1")

    assert len(result["tracks"]) == 2
    assert result["track_count"] == 4
    assert result["tracks_truncated"] is True


async def test_playlist_detail_raises_when_missing() -> None:
    client = _FakeClient({"code": 200, "playlist": None})
    with pytest.raises(NcmNotFoundError, match=r"playlist .* not found"):
        await playlist_detail(client, playlist_id="1")


@pytest.mark.parametrize("empty", [{}, {"id": None, "name": ""}, {"trackIds": []}])
async def test_playlist_detail_rejects_empty_shell(empty: dict[str, Any]) -> None:
    """回归：不能只看"是不是 dict"。

    请求不存在的歌单时也可能回 200 加一个空壳，那样会被当成"成功但没曲目"，
    比直接报错更难查。
    """

    client = _FakeClient({"code": 200, "playlist": empty})
    with pytest.raises(NcmNotFoundError, match=r"playlist .* not found"):
        await playlist_detail(client, playlist_id="999999999999")


async def test_playlist_detail_only_fetches_tracks_when_asked() -> None:
    """track_limit=0 时不该白白再发一次 song/detail。"""

    fake = _FakeClient(PLAYLIST_BODY)
    result = await playlist_detail(fake, playlist_id="1", track_limit=0)

    assert result["tracks"] == []
    assert len(fake.calls) == 1


# --------------------------------------------------------------------------- #
# 专辑 / 歌手
# --------------------------------------------------------------------------- #


async def test_album_detail() -> None:
    fake = _FakeClient(
        {
            "code": 200,
            "album": {
                "id": 123456,
                "name": "测试专辑",
                "artists": [{"name": "测试歌手"}],
                "size": 2,
            },
            "songs": [{"id": 1, "name": "A", "ar": [{"name": "X"}]}, {"id": 2, "name": "B"}],
        }
    )

    result = await album_detail(fake, album_id="123456")

    assert result["name"] == "测试专辑"
    assert [t["name"] for t in result["tracks"]] == ["A", "B"]
    assert result["tracks_truncated"] is False
    assert fake.calls[0][0] == "/api/v1/album/123456"


@pytest.mark.parametrize("album", [{}, {"id": None, "name": ""}])
async def test_album_detail_rejects_empty_shell(album: dict[str, Any]) -> None:
    """回归：接口可能回 200 加一个空壳，不能当成"成功但没曲目"。"""

    fake = _FakeClient({"code": 200, "album": album, "songs": []})
    with pytest.raises(NcmNotFoundError, match=r"album .* not found"):
        await album_detail(fake, album_id="1")


async def test_album_detail_respects_track_limit() -> None:
    fake = _FakeClient(
        {
            "code": 200,
            "album": {"id": 1, "name": "x"},
            "songs": [{"id": i, "name": f"曲{i}"} for i in range(5)],
        }
    )

    result = await album_detail(fake, album_id="1", track_limit=2)

    assert len(result["tracks"]) == 2
    assert result["tracks_truncated"] is True


@pytest.mark.parametrize(
    ("track_limit", "album_count", "playlist_count"),
    [(None, 5, 3), (0, 0, 0), (2, 2, 2)],
)
async def test_track_limit_means_the_same_for_albums_and_playlists(
    track_limit: int | None, album_count: int, playlist_count: int
) -> None:
    """同名参数同一套语义：None = 默认（专辑全部 / 歌单 max_playlist_tracks），
    0 = 不列，正数 = 上限。"""

    album = _FakeClient(
        {
            "code": 200,
            "album": {"id": 1, "name": "x"},
            "songs": [{"id": i, "name": f"曲{i}"} for i in range(5)],
        }
    )
    album_result = await album_detail(album, album_id="1", track_limit=track_limit)
    assert len(album_result["tracks"]) == album_count

    songs = {"code": 200, "songs": [{"id": i, "name": f"曲{i}"} for i in range(1, 5)]}
    playlist = _FakeClient(PLAYLIST_BODY, songs, config=NcmConfig(max_playlist_tracks=3))
    playlist_result = await playlist_detail(playlist, playlist_id="1", track_limit=track_limit)
    assert len(playlist_result["tracks"]) == playlist_count


async def test_negative_track_limit_is_rejected() -> None:
    fake = _FakeClient({"code": 200, "album": {"id": 1, "name": "x"}, "songs": []})
    with pytest.raises(ValueError, match="track_limit"):
        await album_detail(fake, album_id="1", track_limit=-1)


async def test_album_tracks_carry_position_and_track_number() -> None:
    """下载器要按曲序命名：给专辑内次序，接口有音轨号 / 碟号时一并带上。"""

    fake = _FakeClient(
        {
            "code": 200,
            "album": {"id": 1, "name": "x"},
            "songs": [
                {"id": 10, "name": "A", "no": 1, "cd": "1"},
                {"id": 11, "name": "B", "no": 2, "cd": "2"},
            ],
        }
    )
    result = await album_detail(fake, album_id="1")

    assert [(t["position"], t["track_no"], t["disc"]) for t in result["tracks"]] == [
        (1, 1, "1"),
        (2, 2, "2"),
    ]


async def test_artist_songs_reads_old_format() -> None:
    """回归：这个接口回老格式，投影必须认 ``artists``/``album``/``duration``。"""

    fake = _FakeClient(
        {
            "code": 200,
            "total": 56,
            "more": True,
            "songs": [
                {
                    "id": 1,
                    "name": "测试歌曲",
                    "artists": [{"name": "测试歌手"}],
                    "album": {"name": "测试专辑"},
                    "duration": 120000,
                }
            ],
        }
    )

    result = await artist_songs(fake, artist_id="1001", limit=5)

    assert result["total"] == 56
    item = result["items"][0]
    assert item["artists"] == ["测试歌手"]
    assert item["album"] == "测试专辑"
    assert item["duration"] == "02:00"
    assert fake.calls[0] == (
        "/api/v1/artist/songs",
        {"id": "1001", "limit": 5, "offset": 0},
    )


# --------------------------------------------------------------------------- #
# 评论
# --------------------------------------------------------------------------- #


async def test_comments_hits_both_routes() -> None:
    fake = _FakeClient(
        {"code": 200, "hotComments": [{"commentId": 1, "content": "热"}], "total": 100},
        {
            "code": 200,
            "comments": [{"commentId": 2, "content": "新"}],
            "total": 9987,
            "more": True,
        },
    )

    result = await comments(fake, resource_id="10001", kind="song", limit=3)

    assert result["total"] == 9987
    assert result["hot"][0]["content"] == "热"
    assert result["latest"][0]["content"] == "新"
    assert result["more"] is True
    calls = fake.calls
    assert calls[0][0] == "/api/v1/resource/hotcomments/R_SO_4_10001"
    assert calls[1][0] == "/api/v1/resource/comments/R_SO_4_10001"


@pytest.mark.parametrize(
    ("kind", "prefix"),
    [
        ("song", "R_SO_4_"),
        ("album", "R_AL_3_"),
        ("playlist", "A_PL_0_"),
        ("mv", "R_MV_5_"),
        ("program", "A_DJ_1_"),
    ],
)
async def test_comments_rid_prefix_per_kind(kind: str, prefix: str) -> None:
    fake = _FakeClient({"code": 200, "hotComments": []}, {"code": 200, "comments": []})
    await comments(fake, resource_id="7", kind=kind)
    assert fake.calls[0][0].endswith(f"{prefix}7")


async def test_comments_normalises_kind() -> None:
    """和 search 的 type 一样，大小写与首尾空格不该决定成败。"""

    fake = _FakeClient({"code": 200, "hotComments": []}, {"code": 200, "comments": []})
    result = await comments(fake, resource_id="7", kind=" Song ")

    assert result["kind"] == "song"
    assert fake.calls[0][0].endswith("R_SO_4_7")


async def test_comments_rejects_bad_kind() -> None:
    fake = _FakeClient({"code": 200})
    with pytest.raises(ValueError, match="kind must be one of"):
        await comments(fake, resource_id="1", kind="book")
    assert fake.calls == []


async def test_comments_uses_configured_default_limit() -> None:
    fake = _FakeClient(
        {"code": 200, "hotComments": []},
        {"code": 200, "comments": []},
        config=NcmConfig(default_comment_limit=5),
    )
    await comments(fake, resource_id="1")
    assert fake.calls[0][1]["limit"] == 5


# --------------------------------------------------------------------------- #
# 发现
# --------------------------------------------------------------------------- #


async def test_toplists() -> None:
    fake = _FakeClient(
        {
            "code": 200,
            "list": [
                {
                    "id": 3001,
                    "name": "测试榜",
                    "trackCount": 100,
                    "playCount": 6501463040,
                    "updateFrequency": "每天更新",
                }
            ],
            "artistToplist": {"name": "测试歌手榜"},
        }
    )

    result = await toplists(fake)

    assert result["artist_toplist"] == "测试歌手榜"
    item = result["items"][0]
    assert item["name"] == "测试榜"
    assert item["update_frequency"] == "每天更新"
    assert item["url"].endswith("/playlist?id=3001")


async def test_recommended_playlists_casts_float_play_count() -> None:
    """这个接口的 playCount 是浮点数，直接给调用方看 ``63546288.0`` 很怪。"""

    fake = _FakeClient(
        {
            "code": 200,
            "result": [
                {
                    "id": 1,
                    "name": "歌单",
                    "trackCount": 228,
                    "playCount": 63546288.0,
                    "picUrl": "https://example.com/cover.jpg",
                }
            ],
        }
    )

    result = await recommended_playlists(fake, limit=3)

    assert result["items"][0]["play_count"] == 63546288
    assert isinstance(result["items"][0]["play_count"], int)
    assert result["items"][0]["cover"] == "https://example.com/cover.jpg"


async def test_new_songs_unwraps_and_reads_old_format() -> None:
    """推荐新歌每条是 ``{song: {...}}`` 的包装，且里面是老格式。"""

    fake = _FakeClient(
        {
            "code": 200,
            "result": [
                {
                    "id": 9,
                    "name": "外层名",
                    "alg": "server_doudi",
                    "song": {
                        "id": 9,
                        "name": "测试新歌",
                        "artists": [{"name": "测试歌手"}],
                        "album": {"name": "测试专辑"},
                        "duration": 211686,
                    },
                }
            ],
        }
    )

    result = await new_songs(fake, limit=1)

    item = result["items"][0]
    assert item["name"] == "测试新歌"  # 取的是 song 里的，不是外层的
    assert item["artists"] == ["测试歌手"]
    assert item["duration"] == "03:31"
    assert item["reason"] == "server_doudi"


async def test_new_songs_tolerates_flat_entries() -> None:
    """没有 song 包装时就地当歌曲用，别炸。"""

    client = _FakeClient({"code": 200, "result": [{"id": 1, "name": "直给", "ar": [{"name": "谁"}]}]})
    result = await new_songs(client, limit=1)
    assert result["items"][0]["name"] == "直给"


# --------------------------------------------------------------------------- #
# 歌词（原样）
# --------------------------------------------------------------------------- #

LRC = """[ti:测试歌曲]
[00:19.59]第一行歌词
[00:22.08]第二行歌词
[00:24.54]
[00:27.00]第三行歌词
"""
TLRC = "[00:19.59]First line\n[00:22.08]Second line\n"


async def test_raw_lyrics_is_verbatim() -> None:
    """``raw_lyrics`` 原样给 LRC：不解析、不截断，空的那项是 None。"""

    long_lrc = LRC * 50
    fake = _FakeClient({"code": 200, "lrc": {"lyric": long_lrc}, "tlyric": {"lyric": "  "}})

    result = await raw_lyrics(fake, song_id="7")

    assert result == {"id": "7", "lrc": long_lrc, "translation": None, "romaji": None}
    assert len(fake.calls) == 1, "默认不该多打 lyric/v1"


async def test_raw_lyrics_word_by_word_adds_yrc_but_keeps_the_old_lrc() -> None:
    """逐字歌词来自 lyric/v1；lrc 仍取老接口（v1 的 lrc 开头是 JSON 制作人员行）。"""

    yrc = '{"t":0,"c":[{"tx":"作词: "}]}\n[1000,2000](1000,500,0)相(1500,500,0)遇\n'
    fake = _FakeClient(
        {"code": 200, "lrc": {"lyric": LRC}},
        {
            "code": 200,
            "lrc": {"lyric": '{"t":0,"c":[]}'},
            "yrc": {"lyric": yrc},
            "ytlrc": {"lyric": ""},
        },
    )

    result = await raw_lyrics(fake, song_id="7", word_by_word=True)

    assert result["lrc"] == LRC
    assert result["yrc"] == yrc
    assert result["yrc_translation"] is None
    assert [route for route, _ in fake.calls] == [
        "/api/song/lyric",
        "/api/song/lyric/v1",
    ]


async def test_not_found_is_an_ncm_error_and_a_lookup_error() -> None:
    """ "没这个东西"要能被 ``except NcmError`` 兜住，也能被 ``except LookupError`` 认出来。"""

    client = _FakeClient({"code": 200, "songs": []})
    with pytest.raises(NcmError) as exc:
        await song_detail(client, song_id="1")
    assert isinstance(exc.value, LookupError)
    assert exc.value.kind == "not_found"
    assert exc.value.retryable is False


# --------------------------------------------------------------------------- #
# 各种搜索类型（只读 songs 会让搜歌手返回空）
# --------------------------------------------------------------------------- #

ARTIST_HIT: dict[str, Any] = {
    "id": 1001,
    "name": "测试歌手",
    "alias": ["Test Artist"],
    "albumSize": 787,
    "musicSize": 2855,
    "mvSize": 432,
    "picUrl": "https://example.com/artist.jpg",
    "trans": None,
}
ALBUM_HIT: dict[str, Any] = {
    "id": 2001,
    "name": "测试专辑",
    "artists": [{"name": "测试歌手"}, {"name": "合作歌手"}],
    "size": 1,
    "publishTime": 1755532800000,
    "company": "Test Records",
    "picUrl": "https://example.com/album.jpg",
}
PLAYLIST_HIT: dict[str, Any] = {
    "id": 3001,
    "name": "测试歌单",
    "creator": {"nickname": "测试用户", "userId": 1000},
    "trackCount": 269,
    "playCount": 926577,
    "description": "歌单强烈推荐" * 40,
    "coverImgUrl": "https://example.com/playlist.jpg",
}
MV_HIT: dict[str, Any] = {
    "id": 4001,
    "name": "测试 MV",
    "artistName": "测试歌手",
    "artistId": 5001,
    "duration": 74000,
    "playCount": 8425,
    "cover": "https://example.com/mv.jpg",
}

SEARCH_FIXTURES = {
    "song": (
        {
            "songs": [{"id": 1, "name": "测试歌曲", "ar": [{"name": "测试歌手"}], "dt": 133171}],
            "songCount": 286,
        },
        286,
        "测试歌曲",
    ),
    "artist": ({"artists": [ARTIST_HIT], "artistCount": 25}, 25, "测试歌手"),
    "album": ({"albums": [ALBUM_HIT], "albumCount": 596}, 596, "测试专辑"),
    "playlist": (
        {"playlists": [PLAYLIST_HIT], "playlistCount": 405},
        405,
        "测试歌单",
    ),
    "mv": ({"mvs": [MV_HIT], "mvCount": 482}, 482, "测试 MV"),
}


@pytest.mark.parametrize("type_key", ["song", "artist", "album", "playlist", "mv"])
async def test_search_reads_the_collection_matching_type(type_key: str) -> None:
    """回归：搜歌手时结果在 ``result.artists``，只读 ``songs`` 会得到空列表 + total=null。"""

    result_body, expected_total, expected_name = SEARCH_FIXTURES[type_key]
    fake = _FakeClient({"code": 200, "result": result_body})

    result = await search(fake, keywords="测试关键词", type=type_key)

    assert result["total"] == expected_total
    assert result["type"] == type_key
    assert len(result["items"]) == 1
    assert result["items"][0]["name"] == expected_name
    assert fake.calls[0][1]["type"] == SEARCH_TYPES[type_key]


async def test_search_empty_type_returns_zero_not_null() -> None:
    """搜不到东西时 total 应该是 0 而不是 null。"""

    fake = _FakeClient({"code": 200, "result": {"artists": [], "artistCount": 0}})
    result = await search(fake, keywords="不存在的人", type="artist")

    assert result["total"] == 0
    assert result["items"] == []


def test_artist_summary() -> None:
    summary = artist_summary(ARTIST_HIT)
    assert summary["name"] == "测试歌手"
    assert summary["albums"] == 787
    assert summary["songs"] == 2855
    assert summary["mvs"] == 432
    assert summary["alias"] == ["Test Artist"]
    assert summary["url"].endswith("/artist?id=1001")


def test_album_summary_formats_publish_date() -> None:
    summary = album_summary(ALBUM_HIT, tz=ZoneInfo("Asia/Shanghai"))
    assert summary["artists"] == ["测试歌手", "合作歌手"]
    assert summary["size"] == 1
    assert summary["publish_date"] == "2025-08-19"
    assert summary["company"] == "Test Records"


def test_publish_date_follows_display_timezone() -> None:
    """日期按传进来的时区渲染，跟宿主时区无关。"""

    assert album_summary(ALBUM_HIT, tz=ZoneInfo("Asia/Shanghai"))["publish_date"] == "2025-08-19"
    assert album_summary(ALBUM_HIT, tz=ZoneInfo("UTC"))["publish_date"] == "2025-08-18"


def test_playlist_summary_truncates_description() -> None:
    summary = playlist_summary(PLAYLIST_HIT, max_desc_chars=20)
    assert summary["creator"] == "测试用户"
    assert summary["creator_id"] == 1000
    assert summary["track_count"] == 269
    assert summary["play_count"] == 926577
    assert len(summary["description"]) < len(PLAYLIST_HIT["description"])
    assert "truncated" in summary["description"]


def test_mv_summary() -> None:
    summary = mv_summary(MV_HIT)
    assert summary["artist"] == "测试歌手"
    assert summary["duration"] == "01:14"
    assert summary["play_count"] == 8425


def test_mv_summary_falls_back_to_artists_list() -> None:
    summary = mv_summary({"id": 1, "name": "x", "artists": [{"name": "甲"}, {"name": "乙"}]})
    assert summary["artist"] == "甲、乙"


def test_summaries_survive_empty_input() -> None:
    """字段缺失时不该抛，也不该留下空壳。"""

    assert album_summary({}) == {}
    assert artist_summary({"id": 1}) == {
        "id": 1,
        "url": "https://music.163.com/#/artist?id=1",
    }
    assert playlist_summary({}) == {}
    assert mv_summary({}) == {}
    assert comment_summary({}) == {}
