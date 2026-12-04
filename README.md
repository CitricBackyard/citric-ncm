# citric-ncm

网易云音乐 web API 的异步 Python 客户端。加密与协议实现是纯 Python，不依赖任何框架，
也不带配置系统：装上、传入 cookie、发请求。库本身不读配置文件，不写用户目录。

- Python 3.10+，完整类型标注（`py.typed`）
- 运行时依赖只有 `cryptography`、`curl-cffi` 与 `tzdata`
- 统一走 `/weapi/` 加密通道，自动处理请求节流、`-462` 风控退避与网络层重试
- 兼容接口的新旧字段名（`ar`/`artists`、`al`/`album`、`dt`/`duration`）
- 提供原样 LRC 与逐字歌词，不内置 LRC 解析器

## 安装

```bash
pip install citric-ncm
```

```bash
uv add citric-ncm
```

## 快速上手

```python
import asyncio

from citric_ncm import NcmClient, tools


async def main() -> None:
    async with NcmClient() as client:
        result = await tools.search(client, keywords="罗小黑", limit=3)
        print(result["total"], [item["name"] for item in result["items"]])

        song = await tools.song_detail(client, song_id=33891982)
        print(song["name"], song["artists"], song["duration"])

        lyrics = await tools.raw_lyrics(client, song_id=33891982)
        print((lyrics["lrc"] or "")[:80])

        playlist = await tools.playlist_detail(
            client, playlist_id=24381616, track_limit=5
        )
        print(playlist["name"], playlist["track_count"])


asyncio.run(main())
```

## 直接请求原始接口

`tools` 里的函数返回的是裁过的字典；需要完整响应时直接调 `NcmClient.request`：

```python
import asyncio

from citric_ncm import NcmClient


async def main() -> None:
    async with NcmClient() as client:
        body = await client.request(
            "/api/v3/song/detail",
            {"c": '[{"id": 33891982}]'},
        )
        print(body["songs"][0]["name"])


asyncio.run(main())
```

`/api/...` 与 `/weapi/...` 两种写法都认，客户端会统一发到 `/weapi/...`。

## 提供的东西

| 函数 | 作用 |
| --- | --- |
| `tools.search` | 搜单曲 / 专辑 / 歌手 / 歌单 / MV |
| `tools.song_detail` | 歌曲详情 |
| `tools.raw_lyrics` | 原样 LRC（原文 / 译文 / 罗马音），不解析不截断；`word_by_word=True` 再加 `yrc`（多一个请求） |
| `tools.song_url` | 播放直链 |
| `tools.playlist_detail` | 歌单详情 + 曲目（两步请求，按歌单顺序还原） |
| `tools.album_detail` | 专辑详情 + 曲目（带专辑内次序 `position`，有时带音轨号 `track_no` / 碟号 `disc`） |
| `tools.artist_songs` | 歌手作品 |
| `tools.comments` | 评论（热门 + 最新） |
| `tools.toplists` | 所有排行榜 |
| `tools.recommended_playlists` | 推荐歌单 |
| `tools.new_songs` | 推荐新歌 |

另外还导出 `NcmClient`、`NcmConfig`、`NcmError` 家族与底层的 `encrypt`。投影函数
`song_summary` / `album_summary` / `artist_summary` / `playlist_summary` / `mv_summary` /
`comment_summary` 也可以单独使用（对原始 JSON 做同样的裁剪）；`SEARCH_TYPES` 与
`COMMENT_KINDS` 是对应接口的常量映射。

`track_limit` 在歌单与专辑上同一套约定：`None` 走默认（歌单是配置里的
`max_playlist_tracks`，专辑是全部），`0` 只要元信息不列曲目，正数是上限，负数报
`ValueError`。

## 错误

接口相关的失败都是 `NcmError` 家族，`except NcmError` 一处兜住，再按 `kind` /
`retryable` 分流：

| 类型 | `kind` | 什么时候 | `retryable` |
| --- | --- | --- | --- |
| `NcmError` | `api` | 接口回了 JSON，但 `code` 不是成功（`-462` / `-460` / `-110` 等，已翻成人话） | 只有 `-462` 是 |
| `NcmTransportError` | `transport` | 连接重置、超时、DNS 失败 | 是 |
| `NcmResponseError` | `response` | 回的不是 JSON 对象；404 多为路由写错 | 5xx 是 |
| `NcmNotFoundError` | `not_found` | 歌 / 歌单 / 专辑不存在（同时是 `LookupError`） | 否 |

客户端自己已经按配置重试过 `-462`（`max_retries` / `retry_backoff`）与网络层失败
（`transport_retries` / `transport_backoff`），两份额度分开算。参数写错（不认识的
`type` / `kind`、负的 `track_limit`）仍然抛 `ValueError`。

## 配置

```python
from citric_ncm import NcmClient, NcmConfig

config = NcmConfig(
    timeout=15.0,
    min_request_interval=1.0,
    display_timezone="utc",
)
client = NcmClient(config)
```

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `default_limit` | `10` | 搜索默认条数 |
| `max_desc_chars` | `120` | 歌单简介截断长度；`0` 不截断 |
| `max_playlist_tracks` | `100` | 歌单曲目最多列几首；`0` 只取元信息 |
| `default_comment_limit` | `20` | 评论默认条数 |
| `display_timezone` | `"local"` | 日期字段时区：`local` / `utc` / IANA 名 |
| `impersonate` | `"chrome"` | `curl_cffi` 浏览器指纹；空串关闭伪装 |
| `timeout` | `20.0` | 单次请求超时（秒） |
| `min_request_interval` | `0.8` | 两次请求的最小间隔（秒） |
| `max_retries` | `2` | `-462` 风控重试次数 |
| `retry_backoff` | `3.0` | `-462` 退避起始值（秒），每次翻倍 |
| `transport_retries` | `2` | 网络层重试次数 |
| `transport_backoff` | `1.0` | 网络层退避起始值（秒），每次翻倍 |
| `cookies` | `{}` | 初始 cookie |

配置在构造时校验；非法值立即抛 `ValueError` / `TypeError`。

## cookie 与登录

cookie 只存在于内存里。构造时传入，服务端下发的新字段（尤其 `NMTID`）会自动合并进
`client.cookies`；需要持久化时取一份副本自己保存：

```python
import asyncio

from citric_ncm import NcmClient, tools


async def fetch() -> None:
    client = NcmClient(cookies={"MUSIC_U": "...", "__csrf": "..."})
    async with client:
        await tools.song_url(client, song_id=1)

    saved = client.cookie_snapshot()  # 由调用方自己保管
    print(sorted(saved))


asyncio.run(fetch())
```

优先级：`NcmClient(cookies=...)` > `NcmConfig(cookies=...)`。库不读取也不写入任何
用户目录；`__csrf` 会自动塞进每次请求的 `csrf_token`。

搜索、详情、歌词、歌单、专辑、评论、排行榜在匿名态下通常可用；个别资源仍可能受风控
或版权策略影响。付费 / 会员歌曲的直链需要登录态，匿名请求会得到 `code=-110`，属于
接口正常行为。

## 注意事项

- **`-462` 风控**：可能几秒就放行，也可能粘一阵。客户端会指数退避重试；持续被拦时
  只能等或换网络出口。
- **`-460`**：网易判定"作弊"，多为非中国大陆出口 IP。
- **`fee != 0` 的歌匿名拿不到直链**：`tools.song_url` 返回 `available=False` 并说明原因。
- **响应是 `text/plain` 但内容是 JSON**：客户端不看 `content-type`，直接解析。
- **TLS 指纹**：网易对指纹敏感，所以依赖 `curl-cffi` 伪装浏览器；不要换成普通的
  `requests` / `aiohttp`，否则可能被风控。
- **时区**：接口给的是 UTC 时间戳，日期字段按 `display_timezone` 渲染；需要可复现的
  结果时显式写 `utc`。
- **歌词**：`raw_lyrics` 只给原样 LRC；解析时间轴请自行选择 LRC 解析器。
- **Windows 事件循环**：默认 Proactor 事件循环下 `curl-cffi` 会打一条
  `CurlCffiWarning`（它会自动注册 selector 线程），功能不受影响；要消除警告可以在程序
  入口设置 `asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())`。
- **一个客户端绑定一个事件循环**：不要跨线程或跨 `asyncio.run` 复用同一个 `NcmClient`；
  用完关掉会话（上下文管理器会自动关）。
- 协议细节、路由与已知边界见 [docs/protocol.md](docs/protocol.md)。

## 开发

```bash
uv sync --group dev

uv run pytest
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv build
```

发布流程见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

MIT，见 [LICENSE](LICENSE)。
