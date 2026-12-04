"""网易云 web 接口客户端。

所有请求都走 ``/weapi/`` 加密通道（见 :mod:`citric_ncm.crypto`）：明文 ``/api/`` 能不能用
按路由而异，而加密通道上同名功能都正常，所以统一走加密通道，不按路由猜。

客户端只做 HTTP 与编排，不读配置文件、不写用户目录。``client.cookies`` 是一个
``curl_cffi.Cookies`` jar：构造时可传入带属性的 cookie，之后服务端下发的
``Set-Cookie`` 由 curl 按 domain/path/expiry 维护；需要持久化时用
:meth:`NcmClient.cookie_snapshot` 取一份带属性的副本。

高层接口按领域挂在 ``NcmClient`` 上，例如 ``client.song.get()``、
``client.search.songs()``、``client.podcast.programs()``。领域 facade 共享同一个
transport，不各自持有 session。
"""

from __future__ import annotations

from curl_cffi.requests.cookies import CookieTypes

from ..config import NcmConfig
from ..errors import NcmError, NcmNotFoundError, NcmResponseError, NcmTransportError
from ._core import _ClientCore
from ._helpers import DOMAIN
from .domains import (
    AlbumApi,
    ArtistApi,
    AuthApi,
    CommentsApi,
    DiscoveryApi,
    PlaylistApi,
    PodcastApi,
    SearchApi,
    SongApi,
    ToplistsApi,
)

__all__ = [
    "DOMAIN",
    "NcmClient",
    "NcmError",
    "NcmNotFoundError",
    "NcmResponseError",
    "NcmTransportError",
]


class NcmClient(_ClientCore):
    """带节流和风控退避的异步客户端。

    - **节流**：接口本身没有限速，而网易对频率敏感，所以统一套一层最小间隔。
    - **退避**：``-462`` 是风控，可能一闪而过也可能粘一阵，按指数退避再来一两次；
      网络层失败另有一份额度，两者不互相挤占。
    - **cookie**：``client.cookies`` 是带属性的内存 jar，session 与 client 共享；服务端
      下发的 ``Set-Cookie`` 由 curl 按 domain/path/expiry 维护。

    领域入口：

    - ``client.song``：详情、歌词、播放地址
    - ``client.album``：专辑
    - ``client.artist``：歌手作品
    - ``client.playlist``：歌单、分类、精品歌单
    - ``client.podcast``：播客、节目
    - ``client.search``：各类搜索
    - ``client.comments``：跨资源评论
    - ``client.toplists``：榜单
    - ``client.discovery``：推荐与发现
    - ``client.auth``：登录态续期

    可以当异步上下文管理器用：``async with NcmClient(config) as client: ...``，
    退出时关掉会话。

    :param config: 配置；不传就用默认值。
    :param cookies: 初始 cookie，优先级高于 ``config.cookies``。
    """

    song: SongApi
    album: AlbumApi
    artist: ArtistApi
    playlist: PlaylistApi
    podcast: PodcastApi
    search: SearchApi
    comments: CommentsApi
    toplists: ToplistsApi
    discovery: DiscoveryApi
    auth: AuthApi

    def __init__(
        self,
        config: NcmConfig | None = None,
        *,
        cookies: CookieTypes | None = None,
    ) -> None:
        super().__init__(config, cookies=cookies)
        self._song = SongApi(self)
        self._album = AlbumApi(self)
        self._artist = ArtistApi(self)
        self._playlist = PlaylistApi(self)
        self._podcast = PodcastApi(self)
        self._search = SearchApi(self)
        self._comments = CommentsApi(self)
        self._toplists = ToplistsApi(self)
        self._discovery = DiscoveryApi(self)
        self._auth = AuthApi(self)

    @property
    def song(self) -> SongApi:
        """Songs: details, lyrics, chorus and playback URLs."""
        return self._song

    @property
    def album(self) -> AlbumApi:
        """Albums and album stats."""
        return self._album

    @property
    def artist(self) -> ArtistApi:
        """Artist songs."""
        return self._artist

    @property
    def playlist(self) -> PlaylistApi:
        """Playlists, categories, tags and stats."""
        return self._playlist

    @property
    def podcast(self) -> PodcastApi:
        """Podcasts/radios and programs."""
        return self._podcast

    @property
    def search(self) -> SearchApi:
        """Search methods."""
        return self._search

    @property
    def comments(self) -> CommentsApi:
        """Comments and carousel."""
        return self._comments

    @property
    def toplists(self) -> ToplistsApi:
        """Toplist payloads."""
        return self._toplists

    @property
    def discovery(self) -> DiscoveryApi:
        """Recommendations and discovery."""
        return self._discovery

    @property
    def auth(self) -> AuthApi:
        """Login-session refresh."""
        return self._auth

    async def __aenter__(self) -> NcmClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.close()
