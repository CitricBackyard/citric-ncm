# citric-ncm

网易云音乐 web API 的异步 Python 客户端。纯 Python 实现 `/weapi/` 参数加密，返回完整
JSON 数据并用 TypedDict 标注类型；cookie 只在内存里，不读写配置文件或用户目录。

- Python 3.10+
- 运行时依赖只有 `cryptography` 与 `curl-cffi`
- 请求节流、`-462` 风控退避、网络层重试
- 支持文件标签里的 `163 key(Don't modify):` 元数据解密

## 安装

从源码：

```bash
git clone <repository-url>
cd citric-ncm
uv sync
```

作为项目依赖：

```bash
uv add "citric-ncm @ git+https://github.com/<owner>/citric-ncm.git"
# 或
pip install "git+https://github.com/<owner>/citric-ncm.git"
```

## 快速上手

```python
import asyncio

from citric_ncm import NcmClient


async def main() -> None:
    async with NcmClient() as client:
        result = await client.search("罗小黑", type="song", limit=3)
        print(result["total"], [song["name"] for song in result["items"]])

        song = await client.song(33891982)
        print(song["name"], [artist["name"] for artist in song["ar"]])

        lyrics = await client.lyrics(33891982)
        print((lyrics.lrc or "")[:80])

        playlist = await client.playlist(24381616, track_limit=5)
        print(playlist["playlist"]["name"], len(playlist["tracks"]))


asyncio.run(main())
```

需要接口的完整原始响应时，直接用 `await client.request("/api/...", data)`。

## 文档

- [使用指南](docs/guide.md)：方法、配置、错误、cookie 与注意事项
- [协议说明](docs/protocol.md)：`/weapi/`、路由、字段与重试
- [163key](docs/163key.md)：文件标签元数据解密
- [开发](docs/development.md)：本地检查与构建

## 许可证

MIT，见 [LICENSE](LICENSE)。
