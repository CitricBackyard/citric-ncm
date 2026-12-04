"""内部路由表。

这里只收拢路径，不暴露 payload schema，也不作为公开 API。领域方法自行负责
参数校验和 payload 形状。
"""

from __future__ import annotations

ALBUM_DETAIL = "/api/v1/album/{album_id}"
ALBUM_DYNAMIC = "/api/album/detail/dynamic"

ARTIST_SONGS = "/api/v2/artist/songs"
ARTIST_SONGS_LEGACY = "/api/v1/artist/songs"

AUTH_TOKEN_REFRESH = "/api/login/token/refresh"

COMMENTS_CAROUSEL = "/api/comment/pc/song/mode/initial/carousel"
COMMENTS_HOT = "/api/v1/resource/hotcomments/{rid}"
COMMENTS_LATEST = "/api/v1/resource/comments/{rid}"

DISCOVERY_PRIVATE_RADIO = "/api/v1/radio/get"
DISCOVERY_RECENT_PLAYS = "/api/pc/recent/listen/list"
DISCOVERY_RECOMMENDED_PLAYLISTS = "/api/personalized/playlist"
DISCOVERY_NEW_SONGS = "/api/personalized/newsong"

PLAYLIST_DETAIL = "/api/v6/playlist/detail"
PLAYLIST_TAGS = "/api/playlist/tags"
PLAYLIST_DYNAMIC = "/api/playlist/detail/dynamic"
PLAYLIST_CATEGORIES = "/api/playlist/category/list"
PLAYLIST_HIGH_QUALITY = "/api/playlist/highquality/list"

PODCAST_DETAIL = "/api/djradio/get"
PODCAST_CATEGORIES = "/api/djradio/category/excludehot"
PODCAST_PROGRAMS = "/api/dj/program/byradio"
PODCAST_PROGRAM = "/api/dj/program/detail"

SEARCH_CLOUD = "/api/cloudsearch/pc"
SEARCH_DEFAULT_KEYWORD = "/api/search/default/keyword/get"
SEARCH_SUGGESTIONS = "/api/search/pc/suggest/keyword/get"
SEARCH_CHARTS = "/api/search/pc/chart/list"

SONG_DETAIL = "/api/v3/song/detail"
SONG_LYRICS = "/api/song/lyric"
SONG_WORD_LYRICS = "/api/song/lyric/v1"
SONG_CHORUS = "/api/song/chorus"
SONG_URL = "/api/song/enhance/player/url/v1"

TOPLISTS = "/api/toplist"
TOPLISTS_GROUPS = "/api/toplist/detail/v2"
