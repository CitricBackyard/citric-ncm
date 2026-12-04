"""网易云 web 接口客户端。

所有请求都走 ``/weapi/`` 加密通道（见 :mod:`citric_ncm.crypto`）：明文 ``/api/`` 能不能用
按路由而异，而加密通道上同名功能都正常，所以统一走加密通道，不按路由猜。

客户端只做 HTTP 与编排，不读配置文件、不写用户目录。cookie 是内存里的一份字典：
构造时传入，之后服务端下发的新字段会被合并进来；需要持久化的调用方在请求结束后
用 :meth:`NcmClient.cookie_snapshot` 取走即可。

高层方法返回接口的完整 JSON 数据，只是把嵌套过深的外层结构整理成稳定的信封
（例如 ``playlist()`` 返回歌单元数据与完整曲目列表）。返回类型见
:mod:`citric_ncm.types`。
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Mapping
from typing import Any, Literal, NamedTuple, cast, overload

from curl_cffi import requests as cffi_requests
from curl_cffi.requests.exceptions import RequestException

from . import crypto
from ._pacing import PacingLimiter
from .config import NcmConfig
from .errors import NcmError, NcmNotFoundError, NcmResponseError, NcmTransportError
from .types import (
    Album,
    AlbumResult,
    AlbumSearchResult,
    ArtistSearchResult,
    ArtistSongsResult,
    CommentsResult,
    CommentType,
    Lyrics,
    MVSearchResult,
    NewSongEntry,
    Playlist,
    PlaylistResult,
    PlaylistSearchResult,
    SearchResult,
    SearchType,
    Song,
    SongSearchResult,
    SongURL,
    ToplistsResult,
)

logger = logging.getLogger(__name__)

__all__ = [
    "COMMENT_TYPES",
    "DOMAIN",
    "SEARCH_TYPES",
    "NcmClient",
    "NcmError",
    "NcmNotFoundError",
    "NcmResponseError",
    "NcmTransportError",
]

#: 接口基址。
DOMAIN = "https://music.163.com"

#: ``request()`` 认的路由前缀：两种都剥掉，再统一拼成 ``/weapi/...``。
_ROUTE_PREFIXES = ("weapi/", "api/")

#: ``Set-Cookie`` 的属性名，不是 cookie 本身。
#: cookie jar 会把 ``PATH`` / ``DOMAIN`` 之类当成键暴露出来，不排掉就会在后续请求里
#: 被当成 cookie 发回去。
_COOKIE_ATTRIBUTES = {
    "PATH",
    "DOMAIN",
    "EXPIRES",
    "MAX-AGE",
    "SECURE",
    "HTTPONLY",
    "SAMESITE",
    "VERSION",
    "COMMENT",
    "PATH_IS_DEFAULT",
    "SECURE_IS_DEFAULT",
}

#: ``song/detail`` 单次最多取多少首。歌单可能有上千首，按批取。
_SONG_BATCH = 500


class _SearchSpec(NamedTuple):
    """一种搜索类型对应的接口值、结果集合与计数字段。"""

    type_value: int
    collection: str
    count_field: str


#: 搜歌手时结果在 ``artists`` / ``artistCount``，只读 ``songs`` 会得到空列表。
_SEARCH_SPECS: dict[str, _SearchSpec] = {
    "song": _SearchSpec(1, "songs", "songCount"),
    "album": _SearchSpec(10, "albums", "albumCount"),
    "artist": _SearchSpec(100, "artists", "artistCount"),
    "playlist": _SearchSpec(1000, "playlists", "playlistCount"),
    "mv": _SearchSpec(1004, "mvs", "mvCount"),
}

#: 搜索类型名 -> 接口的 ``type`` 值。
SEARCH_TYPES: dict[str, int] = {key: spec.type_value for key, spec in _SEARCH_SPECS.items()}

#: 评论资源类型 -> rid 前缀。
COMMENT_TYPES: dict[str, str] = {
    "song": "R_SO_4_{id}",
    "album": "R_AL_3_{id}",
    "playlist": "A_PL_0_{id}",
    "mv": "R_MV_5_{id}",
    "program": "A_DJ_1_{id}",
}


def _route_path(route: str) -> str:
    """``/api/x`` / ``/weapi/x`` / ``api/x`` -> ``x``。"""

    path = route.strip().lstrip("/")
    for prefix in _ROUTE_PREFIXES:
        if path.startswith(prefix):
            return path[len(prefix) :]
    return path


def _backoff(base: float, total: int, left: int) -> float:
    """第 ``total - left`` 次重试的等待时间：``base`` 起，每次翻倍。"""

    return base * (2 ** (total - left - 1))


def _require_int(value: object, *, name: str, minimum: int) -> int:
    """要求 ``value`` 是整数且 ``>= minimum``，返回它。"""

    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def _limit(value: int | None, default: int, *, name: str = "limit") -> int:
    """``None`` -> 默认值；其余必须是正整数。"""

    if value is None:
        return default
    return _require_int(value, name=name, minimum=1)


def _offset(value: int, *, name: str = "offset") -> int:
    """偏移量必须是非负整数。"""

    return _require_int(value, name=name, minimum=0)


def _track_limit(value: int | None) -> int | None:
    """``None`` -> 全部；``0`` -> 不取；正数 -> 上限。"""

    if value is None:
        return None
    return _require_int(value, name="track_limit", minimum=0)


def _lyric_text(body: dict[str, Any], key: str) -> str | None:
    block = body.get(key)
    text = block.get("lyric") if isinstance(block, dict) else None
    return text if isinstance(text, str) and text.strip() else None


class NcmClient:
    """带节流和风控退避的异步客户端。

    - **节流**：接口本身没有限速，而网易对频率敏感，所以统一套一层最小间隔。
    - **退避**：``-462`` 是风控，可能一闪而过也可能粘一阵，按指数退避再来一两次；
      网络层失败另有一份额度，两者不互相挤占。
    - **cookie**：服务端下发的字段（尤其 ``NMTID``）会留在内存里，后续请求带上。

    可以当异步上下文管理器用：``async with NcmClient(config) as client: ...``，
    退出时关掉会话。

    :param config: 配置；不传就用默认值。
    :param cookies: 初始 cookie，优先级高于 ``config.cookies``。
    """

    def __init__(
        self,
        config: NcmConfig | None = None,
        *,
        cookies: Mapping[str, str] | None = None,
    ) -> None:
        self.config = config if config is not None else NcmConfig()
        # 优先级：显式传入 > 配置里的 cookies
        self.cookies: dict[str, str] = {
            **{str(k): str(v) for k, v in self.config.cookies.items()},
            **{str(k): str(v) for k, v in (cookies or {}).items()},
        }
        self._limiter = PacingLimiter(self.config.min_request_interval, max_concurrency=1)
        self._session: cffi_requests.AsyncSession | None = None

    def __repr__(self) -> str:
        return f"{type(self).__name__}(timeout={self.config.timeout!r}, cookies={sorted(self.cookies)!r})"

    def cookie_snapshot(self) -> dict[str, str]:
        """返回当前 cookie 的副本，适合交给调用方自己持久化。"""

        return dict(self.cookies)

    # ---- 会话 ------------------------------------------------------------ #

    def _ensure_session(self) -> cffi_requests.AsyncSession:
        if self._session is None:
            # impersonate 打开浏览器 TLS 指纹；网易对指纹敏感，默认必须伪装。
            self._session = cffi_requests.AsyncSession(
                timeout=self.config.timeout,
                impersonate=self.config.impersonate or None,
                headers={"Referer": DOMAIN, "Origin": DOMAIN},
            )
        return self._session

    async def __aenter__(self) -> NcmClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.close()

    async def close(self) -> None:
        """关掉底层会话；重复调用是安全的。"""

        session, self._session = self._session, None
        if session is not None:
            await self._close_session(session)

    async def _close_session(self, session: cffi_requests.AsyncSession) -> None:
        """关掉底层会话（测试可以覆盖这个方法）。"""

        try:
            await session.close()
        except Exception as exc:  # pragma: no cover - 关闭失败不该盖住真正的错误
            logger.debug("failed to close the NCM session: %s", exc)

    @property
    def _csrf(self) -> str:
        return self.cookies.get("__csrf", "")

    def _absorb_cookies(self, response: Any) -> None:
        """收下响应里的 ``Set-Cookie``（``NMTID`` 就靠这个传下去）。"""

        jar = getattr(response, "cookies", None)
        if jar is None:
            return
        try:
            items = jar.items() if hasattr(jar, "items") else []
        except Exception:  # pragma: no cover - 不同版本的 cookie jar 行为不一致
            return

        for name, value in items:
            name, value = str(name), str(value)
            if not name or not value or name.upper() in _COOKIE_ATTRIBUTES:
                continue
            self.cookies[name] = value

    # ---- 底层请求 -------------------------------------------------------- #

    async def request(self, route: str, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """发一个 weapi 请求，返回响应 body（JSON 对象）。

        ``route`` 写接口路径，``/api/song/lyric`` 与 ``/weapi/song/lyric`` 都认，统一发到
        ``/weapi/song/lyric``。高层方法都建在这个方法上；需要接口的完整原始响应时直接
        用它。

        失败一律抛 :class:`NcmError` 家族：业务错误、网络层失败
        （:class:`NcmTransportError`）、非 JSON 响应（:class:`NcmResponseError`）。
        ``-462`` 风控与网络层失败会按配置退避重试，额度分开算
        （``max_retries`` / ``transport_retries``）。
        """

        url = f"{DOMAIN}/weapi/{_route_path(route)}"
        payload = dict(data or {})

        # 风控（-462）与传输层失败各有一份重试额度：-462 可能粘一阵，要退避得久；
        # 连接抖动则是一过性的，短退避就够，两者不该互相挤占次数。
        risk_left = self.config.max_retries
        transport_left = self.config.transport_retries
        while True:
            # 每次尝试都重新取 csrf：响应里的 Set-Cookie 可能已经换了一个。
            payload["csrf_token"] = self._csrf
            try:
                async with self._limiter:
                    body = await self._post_once(url, route, payload)
            except NcmError as exc:
                if not exc.retryable or transport_left <= 0:
                    raise
                transport_left -= 1
                delay = _backoff(
                    self.config.transport_backoff,
                    self.config.transport_retries,
                    transport_left,
                )
                logger.debug("%s failed at the transport layer, retrying in %.1fs", route, delay)
            else:
                code = body.get("code")
                if code in (200, 201) or code is None:
                    return body
                error = NcmError(route, code, str(body.get("message") or body.get("msg") or ""))
                if not error.retryable or risk_left <= 0:
                    raise error
                risk_left -= 1
                delay = _backoff(self.config.retry_backoff, self.config.max_retries, risk_left)
                logger.debug("route %s returned %s, retrying in %.1fs", route, code, delay)
            await asyncio.sleep(delay)

    async def _post_once(self, url: str, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        session = self._ensure_session()
        try:
            response = await session.post(
                url,
                data=crypto.encrypt(payload),
                cookies=dict(self.cookies),
            )
        except RequestException as exc:
            raise NcmTransportError(route, None, str(exc)) from exc

        self._absorb_cookies(response)

        # 网易回的是 text/plain，不能按 content-type 判断，直接试着解析。
        status = getattr(response, "status_code", None)
        try:
            body = response.json()
        except Exception as exc:
            snippet = (response.text or "")[:200]
            raise NcmResponseError(route, status, f"response starts with: {snippet!r}") from exc

        if not isinstance(body, dict):
            raise NcmResponseError(route, status, f"got a {type(body).__name__}")
        return body

    # ---- 搜索 ------------------------------------------------------------ #

    @overload
    async def search(
        self,
        keywords: str,
        *,
        type: Literal["song"] = "song",
        limit: int = 30,
        offset: int = 0,
    ) -> SongSearchResult: ...

    @overload
    async def search(
        self,
        keywords: str,
        *,
        type: Literal["album"],
        limit: int = 30,
        offset: int = 0,
    ) -> AlbumSearchResult: ...

    @overload
    async def search(
        self,
        keywords: str,
        *,
        type: Literal["artist"],
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSearchResult: ...

    @overload
    async def search(
        self,
        keywords: str,
        *,
        type: Literal["playlist"],
        limit: int = 30,
        offset: int = 0,
    ) -> PlaylistSearchResult: ...

    @overload
    async def search(
        self,
        keywords: str,
        *,
        type: Literal["mv"],
        limit: int = 30,
        offset: int = 0,
    ) -> MVSearchResult: ...

    async def search(
        self,
        keywords: str,
        *,
        type: SearchType = "song",
        limit: int = 30,
        offset: int = 0,
    ) -> SearchResult:
        """搜索歌曲 / 专辑 / 歌手 / 歌单 / MV，返回完整条目。"""

        type_key = (type or "song").strip().lower()
        spec = _SEARCH_SPECS.get(type_key)
        if spec is None:
            raise ValueError(f"type must be one of {' / '.join(_SEARCH_SPECS)}, got {type!r}")

        count = _limit(limit, 30)
        start = _offset(offset)
        body = await self.request(
            "/api/cloudsearch/pc",
            {
                "s": keywords,
                "type": spec.type_value,
                "limit": count,
                "offset": start,
                "total": True,
            },
        )

        result = body.get("result") or {}
        items = [entry for entry in (result.get(spec.collection) or []) if isinstance(entry, dict)]
        return cast(
            "SearchResult",
            {
                "type": type_key,
                "keywords": keywords,
                "total": result.get(spec.count_field),
                "items": items,
            },
        )

    # ---- 歌曲 ------------------------------------------------------------ #

    async def song(self, song_id: int | str) -> Song:
        """歌曲详情（完整原始条目）。"""

        route = "/api/v3/song/detail"
        body = await self.request(route, {"c": json.dumps([{"id": int(song_id)}])})
        songs = [entry for entry in (body.get("songs") or []) if isinstance(entry, dict)]
        if not songs:
            raise NcmNotFoundError(route, message=f"song {song_id} not found")
        return cast("Song", songs[0])

    async def lyrics(self, song_id: int | str, *, word_by_word: bool = False) -> Lyrics:
        """原样 LRC 文本，不解析、不截断。

        ``word_by_word=True`` 时多打一次 ``/api/song/lyric/v1``，额外返回逐字歌词
        ``yrc`` 与 ``yrc_translation``。``lrc`` 仍取老接口。
        """

        body = await self.request(
            "/api/song/lyric", {"id": str(song_id), "lv": -1, "kv": -1, "tv": -1, "rv": -1}
        )
        yrc = None
        yrc_translation = None
        if word_by_word:
            v1 = await self.request(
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
            yrc = _lyric_text(v1, "yrc")
            yrc_translation = _lyric_text(v1, "ytlrc")

        return Lyrics(
            id=song_id,
            lrc=_lyric_text(body, "lrc"),
            translation=_lyric_text(body, "tlyric"),
            romaji=_lyric_text(body, "romalrc"),
            yrc=yrc,
            yrc_translation=yrc_translation,
        )

    async def song_url(self, song_id: int | str, *, level: str = "standard") -> SongURL:
        """播放直链（返回 ``data[0]`` 的完整条目）。

        能拿到哪一档取决于账号与歌曲的 ``fee``。``fee`` 非 0 的歌在匿名态下
        ``url`` 是 ``None``，这是接口的正常行为。
        """

        route = "/api/song/enhance/player/url/v1"
        body = await self.request(
            route,
            {"ids": f"[{int(song_id)}]", "level": level, "encodeType": "flac"},
        )
        data = body.get("data")
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            raise NcmResponseError(route, None, "response contains no data entry")
        return cast("SongURL", data[0])

    # ---- 歌单 / 专辑 ----------------------------------------------------- #

    async def playlist(
        self,
        playlist_id: int | str,
        *,
        track_limit: int | None = None,
        track_offset: int = 0,
    ) -> PlaylistResult:
        """歌单详情与完整曲目。

        ``track_limit=None`` 取从 ``track_offset`` 开始的全部曲目；``0`` 只取歌单元数据；
        正数是上限。曲目按歌单顺序返回。
        """

        limit = _track_limit(track_limit)
        offset = _offset(track_offset, name="track_offset")
        route = "/api/v6/playlist/detail"
        body = await self.request(route, {"id": str(playlist_id), "n": 100000, "s": 8})
        playlist = body.get("playlist")
        if not isinstance(playlist, dict) or not (playlist.get("id") or playlist.get("name")):
            raise NcmNotFoundError(route, message=f"playlist {playlist_id} not found")

        track_ids: list[int] = []
        for entry in playlist.get("trackIds") or []:
            if isinstance(entry, dict):
                raw_id = entry.get("id")
                if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                    track_ids.append(raw_id)
        picked = track_ids[offset:] if limit is None else track_ids[offset : offset + limit]
        tracks = await self._songs_by_id(picked)
        return {
            "playlist": cast("Playlist", playlist),
            "tracks": tracks,
            "track_offset": offset,
            "tracks_truncated": offset + len(picked) < len(track_ids),
        }

    async def album(
        self,
        album_id: int | str,
        *,
        track_limit: int | None = None,
        track_offset: int = 0,
    ) -> AlbumResult:
        """专辑详情与完整歌曲。``track_limit`` / ``track_offset`` 语义同 :meth:`playlist`。"""

        limit = _track_limit(track_limit)
        offset = _offset(track_offset, name="track_offset")
        route = f"/api/v1/album/{int(album_id)}"
        body = await self.request(route, {})
        album = body.get("album")
        if not isinstance(album, dict) or not (album.get("id") or album.get("name")):
            raise NcmNotFoundError(route, message=f"album {album_id} not found")

        songs = [entry for entry in (body.get("songs") or []) if isinstance(entry, dict)]
        selected = songs[offset:] if limit is None else songs[offset : offset + limit]
        return {
            "album": cast("Album", album),
            "songs": cast("list[Song]", selected),
            "songs_truncated": offset + len(selected) < len(songs),
        }

    async def _songs_by_id(self, song_ids: list[int]) -> list[Song]:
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
            for entry in body.get("songs") or []:
                if isinstance(entry, dict):
                    raw_id = entry.get("id")
                    if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                        by_id[raw_id] = cast("Song", entry)
        return [by_id[song_id] for song_id in song_ids if song_id in by_id]

    # ---- 歌手 / 评论 ----------------------------------------------------- #

    async def artist_songs(
        self,
        artist_id: int | str,
        *,
        limit: int = 30,
        offset: int = 0,
    ) -> ArtistSongsResult:
        """歌手作品（接口原始响应）。"""

        count = _limit(limit, 30)
        start = _offset(offset)
        body = await self.request(
            "/api/v1/artist/songs",
            {"id": str(artist_id), "limit": count, "offset": start},
        )
        return cast("ArtistSongsResult", body)

    async def comments(
        self,
        resource_id: int | str,
        *,
        type: CommentType = "song",
        limit: int = 20,
        offset: int = 0,
    ) -> CommentsResult:
        """评论：热评与按时间倒序的最新评论。"""

        type_key = (type or "song").strip().lower()
        template = COMMENT_TYPES.get(type_key)
        if template is None:
            raise ValueError(f"type must be one of {' / '.join(COMMENT_TYPES)}, got {type!r}")

        numeric_id = int(resource_id)
        rid = template.format(id=numeric_id)
        count = _limit(limit, 20)
        start = _offset(offset)

        hot_body = await self.request(
            f"/api/v1/resource/hotcomments/{rid}",
            {"rid": numeric_id, "limit": count, "offset": start},
        )
        latest_body = await self.request(
            f"/api/v1/resource/comments/{rid}",
            {"rid": numeric_id, "limit": count, "offset": start},
        )
        hot = [entry for entry in (hot_body.get("hotComments") or []) if isinstance(entry, dict)]
        latest = [entry for entry in (latest_body.get("comments") or []) if isinstance(entry, dict)]
        return cast(
            "CommentsResult",
            {
                "type": type_key,
                "resource_id": resource_id,
                "total": latest_body.get("total") or hot_body.get("total"),
                "offset": start,
                "more": latest_body.get("more"),
                "hot": hot,
                "latest": latest,
            },
        )

    # ---- 发现 ------------------------------------------------------------ #

    async def toplists(self) -> ToplistsResult:
        """所有排行榜（接口原始响应）。"""

        body = await self.request("/api/toplist", {})
        return cast("ToplistsResult", body)

    async def recommended_playlists(self, *, limit: int = 10) -> list[Playlist]:
        """推荐歌单。"""

        count = _limit(limit, 10)
        body = await self.request("/api/personalized/playlist", {"limit": count, "total": True, "n": 1000})
        return [cast("Playlist", entry) for entry in (body.get("result") or []) if isinstance(entry, dict)]

    async def new_songs(self, *, limit: int = 10) -> list[NewSongEntry]:
        """推荐新歌。"""

        count = _limit(limit, 10)
        body = await self.request("/api/personalized/newsong", {"limit": count})
        return [
            cast("NewSongEntry", entry) for entry in (body.get("result") or []) if isinstance(entry, dict)
        ]
