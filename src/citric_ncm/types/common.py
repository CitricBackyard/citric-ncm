"""共享的 NetEase 响应条目类型。"""

from __future__ import annotations

from typing import Any, TypedDict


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
    name: str | None
    artists: list[Artist]
    ar: list[Artist]
    size: int
    publishTime: int
    company: str | None
    picUrl: str
    blurPicUrl: str | None
    description: str
    subType: str | None
    type: str | None
    songs: list[Song] | None


class Song(TypedDict, total=False):
    id: int
    name: str
    ar: list[Artist] | None
    artists: list[Artist | str] | None
    al: Album | None
    album: Album | str | None
    dt: int | None
    duration: int | None
    fee: int
    mv: int
    no: int
    cd: str
    alia: list[str] | None
    tns: list[str] | None
    pop: int | float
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
    description: str | None
    trackIds: list[TrackId] | None
    tracks: list[Song] | None
    updateTime: int
    createTime: int
    tags: list[str] | None
    subscribed: bool | None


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
    md5: str | None
    code: int
    expi: int
    type: str | None
    gain: float
    peak: float | None
    fee: int
    uf: int | None
    payed: int
    flag: int
    canExtend: bool
    freeTrialInfo: dict[str, Any] | None
    level: str | None
    encodeType: str | None
    time: int


class NewSongEntry(TypedDict, total=False):
    id: int
    name: str
    song: Song
    alg: str
    picUrl: str
