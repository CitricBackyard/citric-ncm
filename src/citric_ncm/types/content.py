"""歌曲、歌单、评论与榜单相关类型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TypedDict

from .common import Album, ArtistToplist, Comment, Playlist, Song, Toplist

#: ``get_comments(type=...)`` 认的值。
CommentType = Literal["song", "album", "playlist", "mv", "program"]


class PlaylistResult(TypedDict):
    """``get_playlist()`` 的返回：歌单元数据 + 按歌单顺序排列的完整歌曲。"""

    playlist: Playlist
    tracks: list[Song]
    track_offset: int
    tracks_truncated: bool


class AlbumResult(TypedDict):
    """``get_album()`` 的返回：专辑元数据 + 完整歌曲。"""

    album: Album
    songs: list[Song]
    songs_truncated: bool


class ArtistSongsResult(TypedDict, total=False):
    """``get_artist_songs()`` 的返回。"""

    songs: list[Song]
    total: int
    more: bool
    code: int


class ArtistSongsV2Result(TypedDict, total=False):
    """``get_artist_songs_v2()`` 的返回。"""

    songs: list[Song]
    total: int
    more: bool
    code: int


class CommentsResult(TypedDict):
    """``get_comments()`` 的返回：热评与按时间倒序的最新评论。"""

    type: CommentType
    resource_id: int | str
    total: int | None
    offset: int
    more: bool | None
    hot: list[Comment]
    latest: list[Comment]


class ToplistsResult(TypedDict, total=False):
    """``get_toplists()`` 的返回。"""

    list: list[Toplist]
    artistToplist: ArtistToplist
    code: int


class ToplistV2Track(TypedDict, total=False):
    first: str
    second: str


class ToplistV2Rank(TypedDict, total=False):
    trackId: int
    itemId: int | None
    itemName: str | None
    rank: int
    lastRank: int
    songName: str
    artistName: str
    coverImgUrl: str


class ToplistV2Item(TypedDict, total=False):
    name: str
    nameShowStyle: str
    updateFrequency: str
    coverUrl: str
    targetUrl: str | None
    frontTargetUrl: str | None
    coverImgId: int
    targetType: str
    id: int
    logName: str | None
    tracks: list[ToplistV2Track]
    trackRankList: list[ToplistV2Rank]


class ToplistV2Group(TypedDict, total=False):
    name: str
    categoryCode: str
    displayType: str
    frontDisplayType: str
    targetUrl: str | None
    list: list[ToplistV2Item]


class ToplistsV2Result(TypedDict, total=False):
    """``get_toplists_v2()`` 的返回。"""

    code: int
    msg: str
    message: str
    data: list[ToplistV2Group]


class PlaylistCategoriesResult(TypedDict, total=False):
    """``get_playlist_categories()`` 的返回。"""

    code: int
    banners: list[dict[str, Any]]
    playlists: list[Playlist]
    playlistIds: list[int]
    highQuality: dict[str, Any]
    algMap: dict[str, Any]


class HighQualityPlaylistsResult(TypedDict, total=False):
    """``get_highquality_playlists()`` 的返回。"""

    code: int
    playlists: list[Playlist]
    more: bool
    lasttime: int
    total: int


class PrivateRadioResult(TypedDict, total=False):
    """``get_private_radio()`` 的返回。"""

    code: int
    data: list[Song]
    tag: str
    popAdjust: bool
    extTransMap: dict[str, Any]


class RecentPlayResource(TypedDict, total=False):
    id: int | str
    name: str
    type: str
    picUrl: str
    playCount: int
    trackCount: int


class RecentPlaysData(TypedDict, total=False):
    title: str | None
    resources: list[RecentPlayResource] | None


class RecentPlaysResult(TypedDict, total=False):
    """``get_recent_plays()`` 的返回。"""

    code: int
    data: RecentPlaysData
    message: str


@dataclass(frozen=True, slots=True)
class Lyrics:
    """歌词：原样 LRC 文本，不解析、不截断。

    ``yrc`` / ``yrc_translation`` 只有 ``word_by_word=True`` 时才有值。
    ``raw`` / ``raw_v1`` 保留接口的原始响应，需要其它字段时直接用它们。
    """

    id: int | str
    lrc: str | None
    translation: str | None
    romaji: str | None
    yrc: str | None = None
    yrc_translation: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)
    raw_v1: dict[str, Any] | None = field(default=None, repr=False, compare=False)
