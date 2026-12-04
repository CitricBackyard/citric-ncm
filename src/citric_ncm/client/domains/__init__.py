"""按资源领域划分的客户端 facade。"""

from __future__ import annotations

from .album import AlbumApi
from .artist import ArtistApi
from .auth import AuthApi
from .comments import CommentsApi
from .discovery import DiscoveryApi
from .playlist import PlaylistApi
from .podcast import PodcastApi
from .search import SearchApi
from .song import SongApi
from .toplists import ToplistsApi

__all__ = [
    "AlbumApi",
    "ArtistApi",
    "AuthApi",
    "CommentsApi",
    "DiscoveryApi",
    "PlaylistApi",
    "PodcastApi",
    "SearchApi",
    "SongApi",
    "ToplistsApi",
]
