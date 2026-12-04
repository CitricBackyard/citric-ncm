"""检索与投影函数：调接口 + 把响应裁成紧凑字典。

这里的函数返回的是**有损投影**：字段挑过、长文本截断（上限在
:class:`~citric_ncm.NcmConfig` 里），适合展示、日志或写入空间有限的上下文。
需要完整原文时直接用 ``client.request(route, data)``。

**同一个概念有新旧两套字段名，两种都要认**（接口不同路由给的不一样）：

===========  ==========  ==========
概念         新格式       老格式
===========  ==========  ==========
歌手         ``ar``       ``artists``
专辑         ``al``       ``album``
时长(毫秒)   ``dt``       ``duration``
===========  ==========  ==========

``/api/v3/song/detail`` 回新格式，``/api/v1/artist/songs`` 与推荐新歌回老格式。
只认一套的话，某一类接口就会静默地少字段。

曲目数上限的约定统一：``track_limit=None`` 走默认（歌单是配置里的
``max_playlist_tracks``，专辑是全部），``0`` 表示一首都不列，正数就是上限。
"""

from __future__ import annotations

import json
from datetime import tzinfo
from typing import Any

from ._internal import compact, format_timestamp, resolve_timezone, truncate
from .client import NcmClient
from .config import NcmConfig
from .errors import NcmNotFoundError

__all__ = [
    "COMMENT_KINDS",
    "SEARCH_TYPES",
    "album_detail",
    "album_summary",
    "artist_songs",
    "artist_summary",
    "comment_summary",
    "comments",
    "mv_summary",
    "new_songs",
    "playlist_detail",
    "playlist_summary",
    "raw_lyrics",
    "recommended_playlists",
    "search",
    "song_detail",
    "song_summary",
    "song_url",
    "toplists",
]

#: 工具层的 type 名 -> 接口的 type 值。
SEARCH_TYPES = {
    "song": 1,
    "album": 10,
    "artist": 100,
    "playlist": 1000,
    "mv": 1004,
}

#: 每种类型的搜索结果在哪个字段里、计数在哪个字段里。
#: 搜歌手时响应里是 ``artists`` / ``artistCount``，读 ``songs`` 只会得到空结果。
_SEARCH_SHAPES = {
    "song": ("songs", "songCount"),
    "album": ("albums", "albumCount"),
    "artist": ("artists", "artistCount"),
    "playlist": ("playlists", "playlistCount"),
    "mv": ("mvs", "mvCount"),
}

#: 网页版详情页，给调用方拼链接用。
_WEB_URLS = {
    "song": "https://music.163.com/#/song?id={id}",
    "album": "https://music.163.com/#/album?id={id}",
    "artist": "https://music.163.com/#/artist?id={id}",
    "playlist": "https://music.163.com/#/playlist?id={id}",
    "mv": "https://music.163.com/#/mv?id={id}",
}

#: 评论的 rid 前缀：歌 / 专辑 / 歌单 / MV / 电台节目。
COMMENT_KINDS = {
    "song": "R_SO_4_{id}",
    "album": "R_AL_3_{id}",
    "playlist": "A_PL_0_{id}",
    "mv": "R_MV_5_{id}",
    "program": "A_DJ_1_{id}",
}


# ---- 小工具 --------------------------------------------------------------- #


def _clock(ms: Any) -> str | None:
    """毫秒 -> ``MM:SS``（歌词时间轴和歌曲时长共用；0 是合法值）。"""

    if not isinstance(ms, (int, float)) or isinstance(ms, bool) or ms < 0:
        return None
    total = int(ms / 1000)
    return f"{total // 60:02d}:{total % 60:02d}"


def _date(ms: Any, tz: tzinfo | None = None) -> str | None:
    """毫秒时间戳 -> ``YYYY-MM-DD``；``tz`` 不传按宿主时区。"""

    return format_timestamp(ms, "%Y-%m-%d", tz=tz, milliseconds=True)


def _web_url(kind: str, item_id: Any) -> str | None:
    template = _WEB_URLS.get(kind)
    return template.format(id=item_id) if template and item_id else None


def _artists(item: dict[str, Any]) -> list[str]:
    """取歌手名，兼容 ``ar``（新）/ ``artists``（老）。

    元素可能是 dict 也可能是字符串（``artist_songs`` 里两处不一样）。
    """

    raw = item.get("ar") or item.get("artists") or []
    if isinstance(raw, (dict, str)):
        raw = [raw]
    names: list[str] = []
    for entry in raw:
        name = entry.get("name") if isinstance(entry, dict) else entry
        if name:
            names.append(str(name))
    return names


def _album(item: dict[str, Any]) -> dict[str, Any]:
    """取专辑，兼容 ``al``（新）/ ``album``（老）。

    老格式的 ``album`` 可能就是个字符串（专辑名），这时直接把它当专辑名用；
    一律当成 dict 处理的话专辑名会静默消失。
    """

    value = item.get("al") or item.get("album") or {}
    if isinstance(value, dict):
        return value
    return {"name": str(value)} if value else {}


def _duration_ms(item: dict[str, Any]) -> Any:
    """取时长，兼容 ``dt``（新）/ ``duration``（老，也用于 MV）。"""

    return item.get("dt") or item.get("duration")


def _display_tz(config: NcmConfig) -> tzinfo:
    """配置里的显示时区；解析不了就在构造配置时已经抛过了。"""

    return resolve_timezone(config.display_timezone)


def _int_or(value: Any) -> Any:
    """整数值的 float 转成 int（接口有时把播放量给成 ``63546288.0``）。"""

    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _limit(value: int | None, default: int, *, name: str = "limit") -> int:
    """``None`` -> 默认值；其余必须是正整数。"""

    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int or None, got {type(value).__name__}")
    if value < 1:
        raise ValueError(f"{name} must be >= 1, got {value}")
    return value


def _offset(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"offset must be an int, got {type(value).__name__}")
    if value < 0:
        raise ValueError(f"offset must not be negative, got {value}")
    return value


# ---- 投影 ----------------------------------------------------------------- #


def song_summary(song: dict[str, Any]) -> dict[str, Any]:
    """歌曲裁成 ``{id, 歌名, 歌手, 专辑, 时长}``。"""

    duration_ms = _duration_ms(song)
    album = _album(song)

    return compact(
        {
            "id": song.get("id"),
            "name": song.get("name"),
            "artists": _artists(song),
            "album": album.get("name"),
            "album_id": album.get("id"),
            "duration_ms": duration_ms,
            "duration": _clock(duration_ms),
            "fee": song.get("fee"),
            "url": _web_url("song", song.get("id")),
        }
    )


def album_summary(album: dict[str, Any], *, tz: tzinfo | None = None) -> dict[str, Any]:
    """专辑：``{id, 名称, 歌手, 曲目数, 发行日期, 公司, 封面}``。"""

    return compact(
        {
            "id": album.get("id"),
            "name": album.get("name"),
            "artists": _artists(album),
            "size": album.get("size"),
            "publish_date": _date(album.get("publishTime"), tz),
            "company": album.get("company"),
            "cover": album.get("picUrl") or album.get("blurPicUrl"),
            "url": _web_url("album", album.get("id")),
        }
    )


def artist_summary(artist: dict[str, Any]) -> dict[str, Any]:
    """歌手：``{id, 名称, 别名, 专辑数, 歌曲数, MV 数, 头像}``。"""

    alias = artist.get("alias") or artist.get("trans")
    return compact(
        {
            "id": artist.get("id"),
            "name": artist.get("name"),
            "alias": list(alias) if isinstance(alias, list) and alias else None,
            "albums": artist.get("albumSize"),
            "songs": artist.get("musicSize"),
            "mvs": artist.get("mvSize"),
            "cover": artist.get("picUrl"),
            "url": _web_url("artist", artist.get("id")),
        }
    )


def playlist_summary(playlist: dict[str, Any], max_desc_chars: int = 120) -> dict[str, Any]:
    """歌单：``{id, 名称, 创建者, 曲目数, 播放量, 简介, 封面}``。"""

    creator = playlist.get("creator") or {}
    return compact(
        {
            "id": playlist.get("id"),
            "name": playlist.get("name"),
            "creator": creator.get("nickname") if isinstance(creator, dict) else None,
            "creator_id": creator.get("userId") if isinstance(creator, dict) else None,
            "track_count": playlist.get("trackCount"),
            "play_count": playlist.get("playCount"),
            "description": truncate(str(playlist.get("description") or ""), max_desc_chars) or None,
            "cover": playlist.get("coverImgUrl"),
            "url": _web_url("playlist", playlist.get("id")),
        }
    )


def mv_summary(mv: dict[str, Any]) -> dict[str, Any]:
    """MV：``{id, 名称, 歌手, 时长, 播放量, 封面}``。"""

    duration_ms = _duration_ms(mv)
    return compact(
        {
            "id": mv.get("id"),
            "name": mv.get("name"),
            "artist": mv.get("artistName") or "、".join(_artists(mv)) or None,
            "artist_id": mv.get("artistId"),
            "duration_ms": duration_ms,
            "duration": _clock(duration_ms),
            "play_count": mv.get("playCount"),
            "cover": mv.get("cover"),
            "url": _web_url("mv", mv.get("id")),
        }
    )


def comment_summary(
    comment: dict[str, Any], max_chars: int = 300, *, tz: tzinfo | None = None
) -> dict[str, Any]:
    """评论：``{id, 用户, 内容, 时间, 点赞数}``。楼中楼只取条数，不展开。"""

    if not comment:
        return {}
    user = comment.get("user") or {}
    replied = comment.get("beReplied") or []
    return compact(
        {
            "id": comment.get("commentId"),
            "user": user.get("nickname") if isinstance(user, dict) else None,
            "user_id": user.get("userId") if isinstance(user, dict) else None,
            "content": truncate(str(comment.get("content") or ""), max_chars) or None,
            "time": comment.get("timeStr") or _date(comment.get("time"), tz),
            "liked": comment.get("likedCount"),
            "replies": len(replied) if isinstance(replied, list) else None,
        }
    )


#: 除歌单 / 专辑以外的搜索类型 -> 投影函数（那两种要额外传截断长度 / 时区）。
_SEARCH_PROJECTORS = {
    "song": song_summary,
    "artist": artist_summary,
    "mv": mv_summary,
}


# ---- 接口 ----------------------------------------------------------------- #


async def search(
    client: NcmClient,
    *,
    keywords: str,
    type: str = "song",
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    """搜索歌曲 / 专辑 / 歌手 / 歌单 / MV。"""

    type_key = (type or "song").strip().lower()
    type_value = SEARCH_TYPES.get(type_key)
    if type_value is None:
        raise ValueError(f"type must be one of {' / '.join(SEARCH_TYPES)}, got {type!r}")

    count = _limit(limit, client.config.default_limit)
    offset = _offset(offset)
    body = await client.request(
        "/api/cloudsearch/pc",
        {
            "s": keywords,
            "type": type_value,
            "limit": count,
            "offset": offset,
            "total": True,
        },
    )

    collection, count_field = _SEARCH_SHAPES[type_key]
    result = body.get("result") or {}
    entries = [entry for entry in (result.get(collection) or []) if isinstance(entry, dict)]

    if type_key == "playlist":
        items = [playlist_summary(entry, client.config.max_desc_chars) for entry in entries]
    elif type_key == "album":
        tz = _display_tz(client.config)
        items = [album_summary(entry, tz=tz) for entry in entries]
    else:
        projector = _SEARCH_PROJECTORS[type_key]
        items = [projector(entry) for entry in entries]

    return {
        "keywords": keywords,
        "type": type_key,
        "total": result.get(count_field),
        "items": items,
    }


async def song_detail(client: NcmClient, *, song_id: str | int) -> dict[str, Any]:
    """歌曲详情。"""

    body = await client.request("/api/v3/song/detail", {"c": json.dumps([{"id": int(song_id)}])})
    songs = [s for s in (body.get("songs") or []) if isinstance(s, dict)]
    if not songs:
        raise NcmNotFoundError("/api/v3/song/detail", message=f"song {song_id} not found")
    return song_summary(songs[0])


async def raw_lyrics(client: NcmClient, *, song_id: str | int, word_by_word: bool = False) -> dict[str, Any]:
    """原样的 LRC 文本，**不解析、不截断**。

    返回 ``{"id", "lrc", "translation", "romaji"}``，没有的那项是 ``None``（纯音乐、
    没有译文都会这样）。要时间轴的话自己选一个 LRC 解析器；这个包不内置。

    ``word_by_word=True`` 时多打一次 ``/api/song/lyric/v1``，再加两项：``yrc``（逐字
    歌词，网易自己的格式：``[开始ms,时长ms](字开始ms,字时长ms,0)字…`` 一行一句，
    开头的制作人员信息是 ``{"t":..,"c":[..]}`` 这种 JSON 行）与 ``yrc_translation``。
    没有逐字歌词的歌这两项是 ``None``。``lrc`` 仍取老接口：``lyric/v1`` 的 ``lrc``
    把制作人员行也换成了 JSON 行，直接交给 LRC 解析器会多出一堆怪行。
    """

    body = await client.request(
        "/api/song/lyric", {"id": str(song_id), "lv": -1, "kv": -1, "tv": -1, "rv": -1}
    )
    result: dict[str, Any] = {
        "id": song_id,
        "lrc": _lyric_text(body, "lrc"),
        "translation": _lyric_text(body, "tlyric"),
        "romaji": _lyric_text(body, "romalrc"),
    }
    if word_by_word:
        v1 = await client.request(
            "/api/song/lyric/v1",
            {
                "id": str(song_id),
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
        result["yrc"] = _lyric_text(v1, "yrc")
        result["yrc_translation"] = _lyric_text(v1, "ytlrc")
    return result


def _lyric_text(body: dict[str, Any], key: str) -> str | None:
    block = body.get(key)
    text = block.get("lyric") if isinstance(block, dict) else None
    return text if isinstance(text, str) and text.strip() else None


async def song_url(
    client: NcmClient,
    *,
    song_id: str | int,
    level: str = "standard",
) -> dict[str, Any]:
    """播放直链。

    ``level`` 常见取值是 ``standard`` / ``higher`` / ``exhigh`` / ``lossless`` /
    ``hires``，能拿到哪一档取决于账号与歌曲的 ``fee``。``fee`` 非 0（会员/付费）的歌
    在匿名态下拿不到 url（``code=-110``），这是接口的正常行为，不是 bug。
    """

    # 先转 int：直接拼字符串的话 "1,2" 这种输入会悄悄变成批量查询。
    body = await client.request(
        "/api/song/enhance/player/url/v1",
        {"ids": f"[{int(song_id)}]", "level": level, "encodeType": "flac"},
    )
    entries = body.get("data")
    if not isinstance(entries, list):
        entries = []
    data = entries[0] if entries and isinstance(entries[0], dict) else {}
    url = data.get("url")
    if not url:
        return compact(
            {
                "id": song_id,
                "available": False,
                "level": level,
                "fee": data.get("fee"),
                "code": data.get("code"),
                "message": (
                    "no playable URL (usually a VIP/copyright restriction; login required): "
                    "an empty url from this endpoint is normal."
                ),
            }
        )
    return compact(
        {
            "id": song_id,
            "available": True,
            "url": url,
            "level": data.get("level") or level,
            "br": data.get("br"),
            "size": data.get("size"),
            "type": data.get("type"),
            "fee": data.get("fee"),
        }
    )


async def playlist_detail(
    client: NcmClient,
    *,
    playlist_id: str | int,
    track_limit: int | None = None,
) -> dict[str, Any]:
    """歌单详情 + 曲目列表。

    两步走：``/api/v6/playlist/detail`` 只给 ``trackIds``（不含歌曲信息），再拿这些 id
    去 ``/api/v3/song/detail`` 批量取详情。所以 ``track_count`` 是歌单真实曲目数，
    ``tracks`` 是截断后实际列出的部分。

    ``track_limit``：``None`` = 配置里的 ``max_playlist_tracks``，``0`` = 只要歌单信息
    不列曲目（省掉第二个请求），正数 = 上限。和 :func:`album_detail` 同一套约定。
    """

    limit = _track_limit(track_limit, default=client.config.max_playlist_tracks)
    body = await client.request("/api/v6/playlist/detail", {"id": str(playlist_id), "n": 100000, "s": 8})
    playlist = body.get("playlist")
    # 别只看"是不是 dict"：请求不存在的歌单时也可能回一个空壳，
    # 所以要求它至少有个能认的身份（id 或 name）。
    if not isinstance(playlist, dict) or not (playlist.get("id") or playlist.get("name")):
        raise NcmNotFoundError("/api/v6/playlist/detail", message=f"playlist {playlist_id} not found")

    summary = playlist_summary(playlist, client.config.max_desc_chars)
    # trackIds 里是 {"id": n} 的对象；只认能当 id 用的值，脏数据直接跳过。
    track_ids: list[int] = []
    for entry in playlist.get("trackIds") or []:
        if isinstance(entry, dict):
            raw_id = entry.get("id")
            if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                track_ids.append(raw_id)
    summary["track_count"] = playlist.get("trackCount") or len(track_ids)
    summary["subscribed_count"] = playlist.get("subscribedCount")
    summary["comment_count"] = playlist.get("commentCount")
    summary["update_time"] = _date(playlist.get("updateTime"), _display_tz(client.config))

    picked = track_ids[:limit]
    tracks: list[dict[str, Any]] = []
    if picked:
        detail = await client.request(
            "/api/v3/song/detail",
            {"c": json.dumps([{"id": tid} for tid in picked])},
        )
        # 接口不保证顺序，按 trackIds 的顺序还原（歌单顺序本身就是信息）。
        by_id = {s.get("id"): s for s in (detail.get("songs") or []) if isinstance(s, dict)}
        for index, tid in enumerate(picked, start=1):
            song = by_id.get(tid)
            if song is None:
                continue
            entry = song_summary(song)
            entry["position"] = index
            tracks.append(entry)

    summary["tracks"] = tracks
    summary["tracks_truncated"] = len(track_ids) > len(picked)
    # tracks 单独补回来：compact 会把空列表吃掉，但"一首都没列"和"没这个字段"是两回事。
    return compact(summary) | {"tracks": tracks}


async def album_detail(
    client: NcmClient,
    *,
    album_id: str | int,
    track_limit: int | None = None,
) -> dict[str, Any]:
    """专辑详情 + 曲目列表。

    ``track_limit``：``None`` = 全部（专辑通常不长），``0`` = 只要专辑信息，正数 = 上限。
    和 :func:`playlist_detail` 同一套约定。

    每首曲目带 ``position``（在专辑里的次序，从 1 起），以及接口给了时的 ``track_no``
    （音轨号，接口字段 ``no``）与 ``disc``（碟号，接口字段 ``cd``，字符串）。单曲专辑的
    ``no`` 实测可能是 0，要按曲序排的话优先用 ``position``。
    """

    body = await client.request(f"/api/v1/album/{int(album_id)}", {})
    album = body.get("album")
    if not isinstance(album, dict):
        raise NcmNotFoundError(f"/api/v1/album/{album_id}", message=f"album {album_id} not found")

    songs = [s for s in (body.get("songs") or []) if isinstance(s, dict)]
    limit = _track_limit(track_limit, default=len(songs))

    tracks: list[dict[str, Any]] = []
    for index, song in enumerate(songs[:limit], start=1):
        entry = song_summary(song)
        entry["position"] = index
        track_no = song.get("no")
        if isinstance(track_no, int) and not isinstance(track_no, bool):
            entry["track_no"] = track_no
        disc = song.get("cd")
        if isinstance(disc, str) and disc.strip():
            entry["disc"] = disc.strip()
        tracks.append(entry)

    summary = album_summary(album, tz=_display_tz(client.config))
    summary["company"] = album.get("company") or summary.get("company")
    summary["sub_type"] = album.get("subType")
    summary["tracks_truncated"] = len(songs) > limit
    # tracks 单独补回来：compact 会把空列表吃掉，而 track_limit=0 时"一首没列"是有意的。
    return compact(summary) | {"tracks": tracks}


def _track_limit(track_limit: int | None, *, default: int) -> int:
    """``None`` -> 默认值；``0`` -> 不列；负数是调用方写错了。"""

    if track_limit is None:
        return default
    if isinstance(track_limit, bool) or not isinstance(track_limit, int):
        raise TypeError(f"track_limit must be an int or None, got {type(track_limit).__name__}")
    if track_limit < 0:
        raise ValueError(
            f"track_limit must not be negative, got {track_limit} (None = default, 0 = list no tracks)"
        )
    return track_limit


async def artist_songs(
    client: NcmClient,
    *,
    artist_id: str | int,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """歌手作品。

    这个接口回的是**老格式**（``artists`` / ``album`` / ``duration``），投影函数要能
    同时认新旧两套字段名，否则这里会缺歌手和专辑。
    """

    count = _limit(limit, 20)
    offset = _offset(offset)
    body = await client.request(
        "/api/v1/artist/songs", {"id": str(artist_id), "limit": count, "offset": offset}
    )
    songs = [s for s in (body.get("songs") or []) if isinstance(s, dict)]
    return {
        "artist_id": artist_id,
        "total": body.get("total"),
        "offset": offset,
        "more": body.get("more"),
        "items": [song_summary(s) for s in songs],
    }


async def comments(
    client: NcmClient,
    *,
    resource_id: str | int,
    kind: str = "song",
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    """评论（热门 + 最新）。

    热门榜和按时间分页是两个不同路由：``/hotcomments`` 只给热评（条数由服务端定），
    ``/comments`` 给按时间倒序的分页流。一次调用两边都取，省得调用方来回试。
    """

    template = COMMENT_KINDS.get(kind)
    if template is None:
        raise ValueError(f"kind must be one of {' / '.join(COMMENT_KINDS)}, got {kind!r}")

    rid = template.format(id=int(resource_id))
    count = _limit(limit, client.config.default_comment_limit)
    offset = _offset(offset)

    hot_body = await client.request(
        f"/api/v1/resource/hotcomments/{rid}",
        {"rid": int(resource_id), "limit": count, "offset": offset},
    )
    latest_body = await client.request(
        f"/api/v1/resource/comments/{rid}",
        {"rid": int(resource_id), "limit": count, "offset": offset},
    )

    hot = hot_body.get("hotComments") or []
    latest = latest_body.get("comments") or []
    tz = _display_tz(client.config)

    return {
        "resource_id": resource_id,
        "kind": kind,
        "total": latest_body.get("total") or hot_body.get("total"),
        "offset": offset,
        "more": latest_body.get("more"),
        "hot": [comment_summary(c, tz=tz) for c in hot if isinstance(c, dict)],
        "latest": [comment_summary(c, tz=tz) for c in latest if isinstance(c, dict)],
    }


async def toplists(client: NcmClient) -> dict[str, Any]:
    """所有排行榜。榜单本身也是歌单，拿到 id 可以接着喂给 :func:`playlist_detail`。"""

    body = await client.request("/api/toplist", {})
    entries = [e for e in (body.get("list") or []) if isinstance(e, dict)]
    artist_toplist = body.get("artistToplist")
    return {
        "items": [
            compact(
                {
                    "id": entry.get("id"),
                    "name": entry.get("name"),
                    "update_frequency": entry.get("updateFrequency"),
                    "track_count": entry.get("trackCount"),
                    "play_count": entry.get("playCount"),
                    "cover": entry.get("coverImgUrl"),
                    "url": _web_url("playlist", entry.get("id")),
                }
            )
            for entry in entries
        ],
        "artist_toplist": artist_toplist.get("name") if isinstance(artist_toplist, dict) else None,
    }


async def recommended_playlists(client: NcmClient, *, limit: int = 10) -> dict[str, Any]:
    """推荐歌单。"""

    count = _limit(limit, 10)
    body = await client.request("/api/personalized/playlist", {"limit": count, "total": True, "n": 1000})
    entries = [e for e in (body.get("result") or []) if isinstance(e, dict)]
    return {
        "items": [
            compact(
                {
                    "id": entry.get("id"),
                    "name": entry.get("name"),
                    "track_count": entry.get("trackCount"),
                    "play_count": _int_or(entry.get("playCount")),
                    "cover": entry.get("picUrl"),
                    "url": _web_url("playlist", entry.get("id")),
                }
            )
            for entry in entries
        ],
    }


async def new_songs(client: NcmClient, *, limit: int = 10) -> dict[str, Any]:
    """推荐新歌。

    每条是 ``{id, name, song: {...}, alg}`` 的包装，歌曲在 ``song`` 里，而且那是
    **老格式**。
    """

    count = _limit(limit, 10)
    body = await client.request("/api/personalized/newsong", {"limit": count})
    items: list[dict[str, Any]] = []
    for entry in body.get("result") or []:
        if not isinstance(entry, dict):
            continue
        inner = entry.get("song")
        song: dict[str, Any] = inner if isinstance(inner, dict) else entry
        summary = song_summary(song)
        if entry.get("alg"):
            summary["reason"] = entry["alg"]
        items.append(summary)
    return {"items": items}
