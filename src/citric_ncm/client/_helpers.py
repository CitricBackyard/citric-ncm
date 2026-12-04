"""客户端内部共用的小工具与协议常量。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, NamedTuple, TypeVar

#: 接口基址。
DOMAIN = "https://music.163.com"

#: 纯 name/value cookie 默认挂到的域；带属性的 jar 不受影响。
COOKIE_DOMAIN = ".music.163.com"

#: ``request()`` 认的路由前缀：两种都剥掉，再统一拼成 ``/weapi/...``。
_ROUTE_PREFIXES = ("weapi/", "api/")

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
    "podcast": _SearchSpec(1009, "djRadios", "djRadiosCount"),
}

#: 评论资源类型 -> rid 前缀。
_COMMENT_TYPES: dict[str, str] = {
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


def _normalise_type(value: str, allowed: Mapping[str, object], *, name: str = "type") -> str:
    """去掉首尾空白并转小写，不在 ``allowed`` 里就抛 ``ValueError``。"""

    key = (value or "").strip().lower()
    if key not in allowed:
        raise ValueError(f"{name} must be one of {' / '.join(allowed)}, got {value!r}")
    return key


def _dict_entries(body: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    """取响应里某个列表字段中的 dict 元素；字段缺失或不是列表时返回空列表。"""

    value = body.get(key)
    if not isinstance(value, list):
        return []
    return [entry for entry in value if isinstance(entry, dict)]


_T = TypeVar("_T")


def _page(items: list[_T], *, limit: int | None, offset: int) -> tuple[list[_T], bool]:
    """按 ``limit`` / ``offset`` 切片，并返回"当前页之后还有内容"。"""

    selected = items[offset:] if limit is None else items[offset : offset + limit]
    return selected, offset + len(selected) < len(items)


def _numeric_id(value: int | str, *, name: str) -> int:
    """把 id 统一成 int；拒绝浮点、布尔和其他非数字类型。"""

    if isinstance(value, bool):
        raise TypeError(f"{name} must be an int or numeric string, got bool")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        digits = text[1:] if text[:1] in {"+", "-"} else text
        if digits and digits.isascii() and digits.isdigit():
            return int(text)
        raise ValueError(f"{name} must be an integer, got {value!r}")
    raise TypeError(f"{name} must be an int or numeric string, got {type(value).__name__}")


def _lyric_text(body: dict[str, Any], key: str) -> str | None:
    block = body.get(key)
    text = block.get("lyric") if isinstance(block, dict) else None
    return text if isinstance(text, str) and text.strip() else None
