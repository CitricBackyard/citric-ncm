# 使用指南

`citric-ncm` 是 async-only 的客户端。一个 `NcmClient` 绑定一个事件循环，用完关掉会话
（`async with` 会自动关）。

## 高层接口

高层接口按领域挂在 `NcmClient` 上，每个领域共享同一个 transport。方法返回接口的完整
JSON 数据；各方法有自己的稳定顶层结构（完整实体、列表、结果信封或带 `code` 的原始
body），不承诺统一的 envelope。返回类型定义在
[`citric_ncm.types`](../src/citric_ncm/types/)。

| 调用 | 返回 | 说明 |
| --- | --- | --- |
| `await client.search.songs(keywords, *, limit=30, offset=0)` | `SongSearchResult` | 搜歌曲 |
| `await client.search.albums(keywords, *, limit=30, offset=0)` | `AlbumSearchResult` | 搜专辑 |
| `await client.search.artists(keywords, *, limit=30, offset=0)` | `ArtistSearchResult` | 搜歌手 |
| `await client.search.playlists(keywords, *, limit=30, offset=0)` | `PlaylistSearchResult` | 搜歌单 |
| `await client.search.mvs(keywords, *, limit=30, offset=0)` | `MVSearchResult` | 搜 MV |
| `await client.search.podcasts(keywords)` | `PodcastSearchResult` | 搜播客；固定返回 10 条，不分页 |
| `await client.search.charts()` | `SearchChartsResult` | 搜索页榜单入口与热词 |
| `await client.search.default_keyword()` | `SearchDefaultKeywordResult` | 搜索框默认词 / 热词 |
| `await client.search.suggestions(keyword)` | `SearchSuggestResult` | 搜索联想 |
| `await client.song.get(song_id)` | `Song` | 歌曲详情的原始条目 |
| `await client.song.lyrics(song_id)` | `Lyrics` | 经典 LRC，原样不解析 |
| `await client.song.word_lyrics(song_id)` | `WordLyrics` | 逐字歌词（v1），可能没有 yrc |
| `await client.song.chorus(song_id)` | `SongChorusResult` | 副歌时间段 |
| `await client.song.url(song_id, *, level="standard")` | `SongURL` | 播放直链；支持 standard / higher / exhigh / lossless / hires / jyeffect / sky / jymaster |
| `await client.playlist.get(playlist_id, *, track_limit=None, track_offset=0)` | `PlaylistResult` | 歌单元数据 + 完整曲目，按歌单顺序 |
| `await client.playlist.categories()` | `PlaylistCategoriesResult` | 歌单分类与推荐入口 |
| `await client.playlist.high_quality(*, category="全部", limit=30, last_timestamp=0)` | `HighQualityPlaylistsResult` | 精品歌单，`last_timestamp` 翻页 |
| `await client.playlist.tags()` | `PlaylistTagsResult` | 歌单标签与分类 |
| `await client.playlist.stats(playlist_id)` | `PlaylistStatsResult` | 歌单动态计数 |
| `await client.album.get(album_id, *, track_limit=None, track_offset=0)` | `AlbumResult` | 专辑元数据 + 完整歌曲 |
| `await client.album.stats(album_id)` | `AlbumStatsResult` | 专辑动态计数 |
| `await client.artist.songs(artist_id, *, limit=30, offset=0)` | `ArtistSongsResult` | 歌手作品（当前 v2 接口） |
| `await client.artist.songs_legacy(artist_id, *, limit=30, offset=0)` | `ArtistSongsLegacyResult` | 歌手作品的旧版 v1 接口 |
| `await client.comments.get(resource_id, *, resource_type="song", limit=20, offset=0)` | `CommentsResult` | 热评 + 按时间倒序的最新评论 |
| `await client.comments.carousel(song_id, *, cursor=1)` | `CommentCarouselResult` | 跨歌曲热门评论轮播，`cursor` 翻页 |
| `await client.toplists.get()` | `ToplistsResult` | 所有排行榜的原始响应 |
| `await client.toplists.groups()` | `ToplistsGroupsResult` | 按分类分组的榜单，含榜单曲目与排名 |
| `await client.discovery.private_radio(*, image_fm=True)` | `PrivateRadioResult` | 私人 FM 推荐 |
| `await client.discovery.recent_plays(*, limit=30)` | `RecentPlaysResult` | 最近播放，需要登录 cookie |
| `await client.discovery.recommended_playlists(*, limit=10)` | `list[Playlist]` | 推荐歌单 |
| `await client.discovery.new_songs(*, limit=10)` | `list[NewSongEntry]` | 推荐新歌 |
| `await client.podcast.get(podcast_id)` | `PodcastResult` | 播客电台详情 |
| `await client.podcast.categories()` | `PodcastCategoriesResult` | 播客分类 |
| `await client.podcast.programs(podcast_id, *, limit=30, offset=0, asc=False)` | `PodcastProgramsResult` | 电台节目列表 |
| `await client.podcast.program(program_id)` | `ProgramResult` | 单集节目详情 |
| `await client.auth.refresh()` | `TokenRefreshResult` | 续期 `MUSIC_U`，需要登录 cookie |
| `await client.request(route, data=None)` | `dict[str, Any]` | 任意 `/api/` 或 `/weapi/` 路由 |

- `track_limit=None` 表示从 `track_offset` 开始的全部曲目；`0` 只取元数据；正数是上限。
- `PlaylistResult.tracks_truncated` / `AlbumResult.songs_truncated` 表示当前页之后还有
  内容，配合 `track_offset` / `track_limit` 翻页；`PlaylistResult.track_offset` 和
  `AlbumResult.songs_offset` 记录本次起点。
- 歌单/专辑结果里的顶层 `tracks` / `songs` 是本次分页的规范结果；嵌套的
  `playlist["tracks"]` / `album["songs"]` 会被同步为同一页，不要另外从嵌套字段
  判断完整曲目。
- `song.url()` 的 `level` 会做白名单校验；服务端可能因账号/版权降级，返回条目里的
  `level` / `encodeType` 以服务端为准。不可用时 `url` 和部分字段会是 `None`。
- 歌单曲目按批取（每批 500 首），顺序按 `trackIds` 还原；已下架的曲目会跳过。
- `client.comments.get` 的 `resource_type` 会做 `strip().lower()`，拼写错误抛 `ValueError`。

## API 组织

公开接口按领域分 namespace：

```text
NcmClient
  song       get, lyrics, word_lyrics, chorus, url
  album      get, stats
  artist     songs, songs_legacy
  playlist   get, categories, high_quality, tags, stats
  podcast    get, categories, programs, program
  search     songs, albums, artists, playlists, mvs, podcasts,
             default_keyword, suggestions, charts
  comments   get, carousel
  toplists   get, groups
  discovery  private_radio, recent_plays,
             recommended_playlists, new_songs
  auth       refresh
```

`request`、`cookie_snapshot`、`close` 和 async context manager 留在 `NcmClient` 上。
领域对象不持有独立 session，关闭 client 即可释放全部资源。

命名约定：

- namespace 表示领域；
- `get` 读取该领域的主条目；
- 名词 / 复数表示子资源或集合（如 `lyrics`、`programs`、`categories`）；
- 集合型接口可以用描述性短语（如 `high_quality`、`recommended_playlists`）；
- 不用版本号做方法名，旧接口用 `legacy` 之类的语义名；
- 动作型接口单独命名（如 `auth.refresh`）。

## 类型

- 响应类型是 `TypedDict`，运行时仍是普通 `dict`，未列出的字段原样保留。
- 常用实体在 `citric_ncm.types`：`Song`、`Album`、`Artist`、`Playlist`、`Comment`、
  `MV`、`SongURL`、`NewSongEntry`、`Podcast`、`PodcastProgram`。
- `Lyrics` 与 `WordLyrics` 是 dataclass：前者对应 `/api/song/lyric`，后者对应
  `/api/song/lyric/v1`。歌词是原样文本；`WordLyrics.yrc` / `yrc_translation` 只有
  服务端提供逐字数据时才有值。两者的 `raw` 保留各自接口的原始响应。
- `NeteaseMetadata` 是 163key 元数据的 dataclass。
- 不做 pydantic 运行时校验。接口字段会变，硬校验容易把新增字段变成错误；需要时可以
  在外部用 `TypeAdapter` 包装同一套 TypedDict，或再加一个可选 extra。注意 pydantic
  校验 TypedDict 时会丢掉未声明字段；要保留完整数据，应把校验结果只当断言、仍返回原
  dict，或改用 `extra="allow"` 的模型。

## 配置

```python
from citric_ncm import NcmClient, NcmConfig

config = NcmConfig(timeout=15.0, min_request_interval=1.0, max_concurrency=2)
client = NcmClient(config)
```

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `impersonate` | `"chrome"` | `curl_cffi` 浏览器指纹；空串关闭伪装 |
| `timeout` | `20.0` | 单次请求超时（秒） |
| `min_request_interval` | `0.8` | 两次请求开始之间的最小间隔（秒） |
| `max_concurrency` | `1` | 同时在飞的请求数上限；默认串行 |
| `max_retries` | `2` | `-462` 风控重试次数 |
| `retry_backoff` | `3.0` | `-462` 退避起始值（秒），每次翻倍 |
| `transport_retries` | `2` | 网络层重试次数 |
| `transport_backoff` | `1.0` | 网络层退避起始值（秒），每次翻倍 |
| `cookies` | `{}` | 初始 cookie jar / dict / `(name, value)` 列表 |

配置在构造时校验；非法值立即抛 `ValueError` / `TypeError`。

## 错误

接口相关的失败都是 `NcmError` 家族，`except NcmError` 一处兜住，再按 `type` /
`retryable` 分流：

| 类型 | `type` | 什么时候 | `retryable` |
| --- | --- | --- | --- |
| `NcmError` | `api` | 接口回了 JSON，但 `code` 不是成功（`-462` / `-460` / `-110` 等，已翻成人话） | 只有 `-462` 是 |
| `NcmTransportError` | `transport` | 连接重置、超时、DNS 失败 | 是 |
| `NcmResponseError` | `response` | 回的不是 JSON 对象；404 多为路由写错 | 5xx 是 |
| `NcmNotFoundError` | `not_found` | 歌曲 / 歌单 / 专辑不存在（同时是 `LookupError`） | 否 |

客户端自己已经按配置重试过 `-462` 与网络层失败，两份额度分开算。参数写错（负的
`limit` / `offset` / `track_limit`）仍然抛 `ValueError` 或 `TypeError`。

## cookie 与登录

cookie 只存在于内存里。`client.cookies` 是 `curl_cffi.Cookies`，底层是
`http.cookiejar.CookieJar`，会保留 domain / path / secure / expires 等属性。
构造时可以直接传 dict，也可以传 `Cookies`、`CookieJar` 或 `(name, value)` 列表。
纯 dict / 列表会挂到默认域 `.music.163.com`；带属性的对象原样保留。服务端下发的
`Set-Cookie` 由底层 jar 自动维护。需要持久化时取一份带属性的副本：

```python
import asyncio

from citric_ncm import NcmClient


async def main() -> None:
    client = NcmClient(cookies={"MUSIC_U": "...", "__csrf": "..."})
    async with client:
        await client.song.url(1)

    saved = client.cookie_snapshot()  # Cookies 副本，属性保留
    print(sorted(saved))  # 只打印名字，不打印值
    print(saved.get_dict())  # 需要 name/value 视图时；会丢属性


asyncio.run(main())
```

优先级：`NcmClient(cookies=...)` > `NcmConfig(cookies=...)`。库不读取也不写入任何
用户目录；`__csrf` 会自动塞进每次请求的 `csrf_token`。

客户端不会主动续期 `MUSIC_U`；登录态需要续期时调用 `client.auth.refresh()`：它会补上
缺失的 `os=pc` / `appver=2.10.13`，以 route `/api/login/token/refresh` 调用
`/weapi/login/token/refresh`，并把新的 `MUSIC_U` / `__csrf` 写回同一个 cookie jar。
没有登录 cookie 或登录态失效时，接口会返回 301，错误信息会明确提示需要重新登录。

匿名态下搜索、详情、歌词、歌单、专辑、评论、排行榜、播客与节目通常可用；个别资源仍可能受风控、
账号状态或版权策略影响。付费 / 会员歌曲的直链通常需要登录态，匿名请求的 `url` 可能是
`None`，也可能因资源下架返回不可用条目。

## 注意事项

- **`-462` 风控**：可能几秒就放行，也可能粘一阵。客户端会指数退避重试；持续被拦时
  只能等或换网络出口。
- **`-460`**：网易判定"作弊"，多为非中国大陆出口 IP。
- **响应是 `text/plain` 但内容是 JSON**：客户端不看 `content-type`，直接解析。
- **TLS 指纹**：网易对指纹敏感，所以依赖 `curl-cffi` 伪装浏览器；不要换成普通的
  `requests` / `aiohttp`，否则可能被风控。
- **Windows 事件循环**：默认 Proactor 事件循环下 `curl-cffi` 会打一条
  `CurlCffiWarning`（它会自动注册 selector 线程），功能不受影响；要消除警告可以在程序
  入口设置 `asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())`。
- **不要跨线程 / 跨 `asyncio.run` 复用同一个 `NcmClient`**；用完关掉会话。
- **163key**：只做文件标签元数据解密，不解析 NCM 容器；见 [163key](163key.md)。
