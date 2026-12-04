# 协议与实现说明

这份文档记录 `citric-ncm` 依赖的接口行为与实现选择；面向想改这个库或排查接口问题的
读者。日常使用看 [使用指南](guide.md) 就够了。

## 请求构造

所有请求都是：

```text
POST https://music.163.com/weapi/<route>
Content-Type: application/x-www-form-urlencoded

params=<base64>&encSecKey=<hex>
```

`client.request("/api/foo")` 与 `client.request("/weapi/foo")` 都会发到 `/weapi/foo`。
明文 `/api/*` 的可用性按路由而异，而且会变，所以客户端不按路由猜，统一走加密通道。

请求还会带上：

- `Referer` / `Origin`：`https://music.163.com`
- cookie：构造时传入的，加上服务端此前下发的
- 表单里的 `csrf_token`：取自 cookie `__csrf`，没有就是空串；每次重试都重新取

TLS 指纹由 `curl-cffi` 的 `impersonate` 提供，默认跟随最新 `chrome`。网易对 TLS
指纹敏感，换成普通 HTTP 客户端可能触发风控。

## 参数加密

`encrypt(payload)` 做三步：

1. 明文 JSON 用固定密钥 `0CoJUm6Qyw8W8jud` 做 AES-128-CBC（IV
   `0102030405060708`），结果再做一次 Base64；
2. 上一步的 Base64 文本再用一个**随机 16 位密钥**（大小写字母 + 数字）做一次
   AES-128-CBC，得到 `params`；
3. 随机密钥**倒序**后做教科书式 RSA（无填充，`c = m^e mod n`），得到 `encSecKey`。

AES 使用 PKCS#7 补位，块对齐时补一整块。

### 两个必须保持的实现细节

**RSA 不能带填充。** `padding.PKCS1v15()` 会塞 11 字节随机填充，同样的明文每次得到
不同密文；服务端只做一次裸幂运算，解出来就是垃圾，表现为所有请求莫名失败。必须用
`pow(m, e, n)`，保证结果唯一。`tests/test_crypto.py` 有确定性测试盯住这条。

**`cryptography` 的 `Cipher` 不会自动补位。** 它是裸分组密码，PKCS#7 要手工做。

## 响应

网易回的是 `text/plain`，内容却是 JSON。客户端不看 `content-type`，直接尝试解析。

- 响应体不是 JSON 对象 -> `NcmResponseError`（404 基本是路由写错；5xx 可重试）；
- `code` 缺失、`200`、`201` -> 成功；
- 其它 `code` -> `NcmError`，错误码会翻译成人话（`-462` / `-460` / `-447` / `-110`）。

高层方法各自返回完整实体、列表、结果信封或带 `code` 的原始 body；条目本身是接口
返回的完整 dict，不做字段裁剪或文本截断。响应类型见 `citric_ncm.types`。

## 重试与节流

- **最小间隔**：默认两次请求开始间隔至少 0.8 秒（`min_request_interval`）。网易对频率
  敏感，不建议调到 0。
- **并发**：`max_concurrency` 控制同时在飞的请求数，默认 `1`。大于 `1` 时请求可以重叠，
  但开始时间仍按最小间隔排队；它不是用来批量轰炸接口的。
- **`-462` 风控**：默认最多重试 2 次，起始退避 3 秒，每次翻倍。它可能几秒就放行，
  也可能粘一阵；持续被拦时只能等或换出口。
- **网络层失败**（连接重置、超时、5xx）：默认最多重试 2 次，起始退避 1 秒。
- 风控额度与网络层额度分开计算，互不挤占。

## 接口路由

| 方法 | 路由 |
| --- | --- |
| `search.songs` / `search.albums` / `search.artists` / `search.playlists` / `search.mvs` / `search.podcasts` | `/api/cloudsearch/pc` |
| `search.default_keyword` | `/api/search/default/keyword/get` |
| `search.suggestions` | `/api/search/pc/suggest/keyword/get` |
| `search.charts` | `/api/search/pc/chart/list` |
| `song.get` | `/api/v3/song/detail` |
| `song.lyrics` | `/api/song/lyric` |
| `song.word_lyrics` | `/api/song/lyric/v1` |
| `song.chorus` | `/api/song/chorus` |
| `song.url` | `/api/song/enhance/player/url/v1` |
| `playlist.get` | `/api/v6/playlist/detail` + `/api/v3/song/detail` |
| `playlist.stats` | `/api/playlist/detail/dynamic` |
| `playlist.tags` | `/api/playlist/tags` |
| `album.get` | `/api/v1/album/<id>` |
| `album.stats` | `/api/album/detail/dynamic` |
| `artist.songs` | `/api/v2/artist/songs` |
| `artist.songs_legacy` | `/api/v1/artist/songs` |
| `comments.get` | `/api/v1/resource/hotcomments/<rid>`、`/api/v1/resource/comments/<rid>` |
| `comments.carousel` | `/api/comment/pc/song/mode/initial/carousel` |
| `toplists.get` | `/api/toplist` |
| `toplists.groups` | `/api/toplist/detail/v2` |
| `playlist.categories` | `/api/playlist/category/list` |
| `playlist.high_quality` | `/api/playlist/highquality/list` |
| `discovery.private_radio` | `/api/v1/radio/get` |
| `discovery.recent_plays` | `/api/pc/recent/listen/list` |
| `discovery.recommended_playlists` | `/api/personalized/playlist` |
| `discovery.new_songs` | `/api/personalized/newsong` |
| `podcast.get` | `/api/djradio/get` |
| `podcast.categories` | `/api/djradio/category/excludehot` |
| `podcast.programs` | `/api/dj/program/byradio` |
| `podcast.program` | `/api/dj/program/detail` |
| `auth.refresh` | `/api/login/token/refresh` |

表中的路由是 `request()` 的参数；实际请求统一发到 `/weapi/...`。

评论的 `rid` 前缀：歌 `R_SO_4_`、专辑 `R_AL_3_`、歌单 `A_PL_0_`、MV `R_MV_5_`、
电台节目 `A_DJ_1_`。

## 字段的新旧两套

不同路由给的字段名不一致，类型定义两套都认：

| 概念 | 新格式 | 老格式 |
| --- | --- | --- |
| 歌手 | `ar` | `artists` |
| 专辑 | `al` | `album` |
| 时长（毫秒） | `dt` | `duration` |

`/api/v3/song/detail` 用新格式；`/api/v1/artist/songs`、`/api/v2/artist/songs`
与推荐新歌用老格式。老格式的 `album` 还可能直接是专辑名字符串，而不是对象。

搜索结果也是按类型放在不同集合里：`songs`、`albums`、`artists`、`playlists`、`mvs`、
`djRadios`，计数分别在 `songCount`、`albumCount`、`djRadiosCount` 等字段。只读一个
集合会让其它类型的搜索静默返回空结果。

## cookie

cookie 只存在内存里，`client.cookies` 是 `curl_cffi.Cookies`：

- 构造时传入的 dict / `Cookies` / `CookieJar` / `(name, value)` 列表是起点；纯 dict
  和列表默认挂到 `.music.163.com`，带属性的对象原样保留；
- 响应里的 `Set-Cookie` 由底层的 `http.cookiejar.CookieJar` 维护，domain / path /
  secure / expires 属性不会丢；
- `client.cookie_snapshot()` 返回带属性的 jar 副本；需要 name/value 视图时用
  `get_dict()`，但那样会丢属性；
- 库本身不写磁盘。

优先级：`NcmClient(cookies=...)` > `NcmConfig(cookies=...)`。

## 163key

文件标签里的 `163 key(Don't modify):...` 用独立的固定密钥解密，和 `/weapi/` 请求加密
无关。格式与用法见 [163key](163key.md)。

## 已知边界

- 不含登录流程（扫码 / `eapi`）；需要登录态时由调用方自己获取 cookie 并传入。
- 不解析 LRC；`client.song.lyrics()` / `client.song.word_lyrics()` 只给原样文本。
- 不提供下载、缓存或批量抓取辅助；`max_concurrency` 只控制单次请求的并发上限。
- 付费 / 会员歌曲的播放直链需要登录态；匿名请求的 `url` 是 `None`。
