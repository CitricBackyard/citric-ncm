"""公开导出与版本号。"""

from __future__ import annotations

from importlib.metadata import version

import citric_ncm
from citric_ncm import (
    KEY_163_PREFIX,
    Lyrics,
    NcmClient,
    NcmConfig,
    NcmError,
    NcmNotFoundError,
    NcmResponseError,
    NcmTransportError,
    NeteaseMetadata,
    WordLyrics,
    decrypt_163_key,
    encrypt,
)


def test_version_matches_installed_metadata() -> None:
    assert citric_ncm.__version__ == version("citric-ncm")


def test_every_exported_name_exists() -> None:
    for name in citric_ncm.__all__:
        assert getattr(citric_ncm, name) is not None


def test_client_exposes_domain_namespaces() -> None:
    client = NcmClient()

    for name in (
        "song",
        "album",
        "artist",
        "playlist",
        "podcast",
        "search",
        "comments",
        "toplists",
        "discovery",
        "auth",
    ):
        assert hasattr(client, name), name
        assert isinstance(getattr(NcmClient, name), property), name

    assert callable(client.song.get)
    assert callable(client.search.podcasts)
    assert callable(client.podcast.programs)
    assert callable(client.auth.refresh)
    assert not [name for name in dir(client) if name.startswith("get_")]
    assert not callable(client.search)


def test_types_module_is_exported() -> None:
    assert citric_ncm.types is not None
    assert citric_ncm.types.Song is not None
    assert citric_ncm.types.ArtistSongsLegacyResult is not None
    assert citric_ncm.types.ArtistSongsResult is not None
    assert citric_ncm.types.SearchDefaultKeywordResult is not None
    assert citric_ncm.types.SearchSuggestResult is not None
    assert citric_ncm.types.ToplistsGroupsResult is not None
    assert citric_ncm.types.PlaylistCategoriesResult is not None
    assert citric_ncm.types.HighQualityPlaylistsResult is not None
    assert citric_ncm.types.PrivateRadioResult is not None
    assert citric_ncm.types.RecentPlaysResult is not None
    assert citric_ncm.types.Podcast is not None
    assert citric_ncm.types.PodcastProgram is not None
    assert citric_ncm.types.SongChorusResult is not None
    assert citric_ncm.types.CommentCarouselResult is not None
    assert citric_ncm.types.CarouselComment is not None
    assert citric_ncm.types.PlaylistTagsResult is not None
    assert citric_ncm.types.PlaylistStatsResult is not None
    assert citric_ncm.types.AlbumStatsResult is not None
    assert citric_ncm.types.SearchChartsResult is not None


def test_error_hierarchy_uses_type_not_kind() -> None:
    assert issubclass(NcmTransportError, NcmError)
    assert issubclass(NcmResponseError, NcmError)
    assert issubclass(NcmNotFoundError, NcmError)
    assert issubclass(NcmNotFoundError, LookupError)
    assert NcmTransportError.type == "transport"
    assert not hasattr(NcmError, "kind")
    assert "login" in str(NcmError("/api/login/token/refresh", 301)).lower()


def test_core_types_are_importable() -> None:
    assert NcmClient.__name__ == "NcmClient"
    assert NcmConfig.__name__ == "NcmConfig"
    assert callable(encrypt)
    assert callable(decrypt_163_key)
    assert KEY_163_PREFIX == "163 key(Don't modify):"
    assert Lyrics.__name__ == "Lyrics"
    assert WordLyrics.__name__ == "WordLyrics"
    assert NeteaseMetadata.__name__ == "NeteaseMetadata"
