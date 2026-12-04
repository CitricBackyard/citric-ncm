"""公开的 JSON 响应类型。

NetEase 的接口返回 JSON，字段会随路由与客户端版本变化。这里用 :class:`typing.TypedDict`
描述**已知字段**：运行时仍是普通 ``dict``，未列出的字段原样保留。类型标注服务于编辑器
和类型检查器，不做运行时校验。

如果确实需要运行时检查，可以再加一个可选的 pydantic extra，用 ``TypeAdapter`` 直接
复用这些 TypedDict，而不是维护第二套模型。注意 pydantic 校验 TypedDict 时会丢掉
未声明字段；若要保留完整数据，应把校验结果只当断言、仍然返回原 dict，或改用
``extra="allow"`` 的模型。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TypedDict

__all__ = [
    "MV",
    "Album",
    "AlbumResult",
    "AlbumSearchResult",
    "Artist",
    "ArtistSearchResult",
    "ArtistSongsResult",
    "ArtistToplist",
    "Comment",
    "CommentType",
    "CommentsResult",
    "Lyrics",
    "MVSearchResult",
    "NewSongEntry",
    "Playlist",
    "PlaylistResult",
    "PlaylistSearchResult",
    "SearchResult",
    "SearchType",
    "Song",
    "SongSearchResult",
    "SongURL",
    "Toplist",
    "ToplistsResult",
    "TrackId",
    "User",
]

#: ``search(type=...)`` 认的值。
SearchType = Literal["song", "album", "artist", "playlist", "mv"]

#: ``comments(type=...)`` 认的值。
CommentType = Literal["song", "album", "playlist", "mv", "program"]


class Artist(TypedDict, total=False):
    id: int
    name: str
    alias: list[str] | None
    trans: str | None
    albumSize: int
    musicSize: int
    mvSize: int
    picUrl: str
    img1v1Url: str


class Album(TypedDict, total=False):
    id: int
    name: str
    artists: list[Artist]
    ar: list[Artist]
    size: int
    publishTime: int
    company: str
    picUrl: str
    blurPicUrl: str
    description: str
    subType: str
    type: str


class Song(TypedDict, total=False):
    id: int
    name: str
    ar: list[Artist]
    artists: list[Artist | str]
    al: Album
    album: Album | str
    dt: int
    duration: int
    fee: int
    mv: int
    no: int
    cd: str
    alia: list[str] | None
    tns: list[str] | None
    pop: int
    st: int
    rt: str | None
    publishTime: int
    copyright: int
    djId: int
    mst: int
    cp: int


class User(TypedDict, total=False):
    userId: int
    id: int
    nickname: str
    avatarUrl: str
    signature: str


class TrackId(TypedDict):
    id: int


class ArtistToplist(TypedDict, total=False):
    name: str
    coverUrl: str
    artists: list[Artist]
    position: int
    updateFrequency: str


class Playlist(TypedDict, total=False):
    id: int
    name: str
    creator: User | None
    trackCount: int
    playCount: int | float
    subscribedCount: int
    commentCount: int
    coverImgUrl: str
    picUrl: str
    description: str
    trackIds: list[TrackId] | None
    tracks: list[Song] | None
    updateTime: int
    createTime: int
    tags: list[str] | None
    subscribed: bool


class MV(TypedDict, total=False):
    id: int
    name: str
    artistName: str
    artistId: int
    duration: int
    playCount: int
    cover: str
    desc: str
    publishTime: str


class Comment(TypedDict, total=False):
    commentId: int
    user: User | None
    content: str
    time: int
    timeStr: str
    likedCount: int
    liked: bool
    beReplied: list[dict[str, Any]] | None
    parentCommentId: int
    replyCount: int


class Toplist(Playlist, total=False):
    updateFrequency: str


class SongURL(TypedDict, total=False):
    id: int
    url: str | None
    br: int
    size: int
    md5: str
    code: int
    expi: int
    type: str
    gain: float
    peak: float
    fee: int
    uf: int
    payed: int
    flag: int
    canExtend: bool
    freeTrialInfo: dict[str, Any] | None
    level: str
    encodeType: str
    time: int


class NewSongEntry(TypedDict, total=False):
    id: int
    name: str
    song: Song
    alg: str
    picUrl: str


class SongSearchResult(TypedDict):
    type: Literal["song"]
    keywords: str
    total: int | None
    items: list[Song]


class AlbumSearchResult(TypedDict):
    type: Literal["album"]
    keywords: str
    total: int | None
    items: list[Album]


class ArtistSearchResult(TypedDict):
    type: Literal["artist"]
    keywords: str
    total: int | None
    items: list[Artist]


class PlaylistSearchResult(TypedDict):
    type: Literal["playlist"]
    keywords: str
    total: int | None
    items: list[Playlist]


class MVSearchResult(TypedDict):
    type: Literal["mv"]
    keywords: str
    total: int | None
    items: list[MV]


#: ``search`` 的返回联合。
SearchResult = (
    SongSearchResult | AlbumSearchResult | ArtistSearchResult | PlaylistSearchResult | MVSearchResult
)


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
