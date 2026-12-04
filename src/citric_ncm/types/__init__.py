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

from .album import AlbumResult, AlbumStatsResult
from .artist import ArtistSongsLegacyResult, ArtistSongsResult
from .auth import TokenRefreshResult
from .comments import (
    CarouselComment,
    CommentCarouselData,
    CommentCarouselResult,
    CommentsResult,
    CommentType,
)
from .common import (
    MV,
    Album,
    Artist,
    ArtistToplist,
    Comment,
    NewSongEntry,
    Playlist,
    Song,
    SongURL,
    Toplist,
    TrackId,
    User,
)
from .discovery import (
    PrivateRadioResult,
    RecentPlayResource,
    RecentPlaysData,
    RecentPlaysResult,
)
from .playlist import (
    HighQualityPlaylistsResult,
    PlaylistCategoriesResult,
    PlaylistResult,
    PlaylistStatsResult,
    PlaylistTag,
    PlaylistTagsResult,
)
from .podcast import (
    Podcast,
    PodcastCategoriesResult,
    PodcastCategory,
    PodcastProgram,
    PodcastProgramsResult,
    PodcastResult,
    ProgramResult,
)
from .search import (
    AlbumSearchResult,
    ArtistSearchResult,
    MVSearchResult,
    PlaylistSearchResult,
    PodcastSearchResult,
    SearchChartData,
    SearchChartItem,
    SearchChartsResult,
    SearchDefaultKeywordResult,
    SearchKeyword,
    SearchStyleKeyword,
    SearchSuggestItem,
    SearchSuggestResult,
    SongSearchResult,
)
from .song import ChorusSegment, Lyrics, SongChorusResult, WordLyrics
from .toplists import (
    ToplistGroup,
    ToplistGroupItem,
    ToplistGroupRank,
    ToplistGroupTrack,
    ToplistsGroupsResult,
    ToplistsResult,
)

__all__ = [
    "MV",
    "Album",
    "AlbumResult",
    "AlbumSearchResult",
    "AlbumStatsResult",
    "Artist",
    "ArtistSearchResult",
    "ArtistSongsLegacyResult",
    "ArtistSongsResult",
    "ArtistToplist",
    "CarouselComment",
    "ChorusSegment",
    "Comment",
    "CommentCarouselData",
    "CommentCarouselResult",
    "CommentType",
    "CommentsResult",
    "HighQualityPlaylistsResult",
    "Lyrics",
    "MVSearchResult",
    "NewSongEntry",
    "Playlist",
    "PlaylistCategoriesResult",
    "PlaylistResult",
    "PlaylistSearchResult",
    "PlaylistStatsResult",
    "PlaylistTag",
    "PlaylistTagsResult",
    "Podcast",
    "PodcastCategoriesResult",
    "PodcastCategory",
    "PodcastProgram",
    "PodcastProgramsResult",
    "PodcastResult",
    "PodcastSearchResult",
    "PrivateRadioResult",
    "ProgramResult",
    "RecentPlayResource",
    "RecentPlaysData",
    "RecentPlaysResult",
    "SearchChartData",
    "SearchChartItem",
    "SearchChartsResult",
    "SearchDefaultKeywordResult",
    "SearchKeyword",
    "SearchStyleKeyword",
    "SearchSuggestItem",
    "SearchSuggestResult",
    "Song",
    "SongChorusResult",
    "SongSearchResult",
    "SongURL",
    "TokenRefreshResult",
    "Toplist",
    "ToplistGroup",
    "ToplistGroupItem",
    "ToplistGroupRank",
    "ToplistGroupTrack",
    "ToplistsGroupsResult",
    "ToplistsResult",
    "TrackId",
    "User",
    "WordLyrics",
]
