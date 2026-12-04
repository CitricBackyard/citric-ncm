# 开发

本仓库使用 [uv](https://docs.astral.sh/uv/) 管理环境，Python 3.10+。

## 环境

```bash
uv sync --group dev
```

## 包结构

- `src/citric_ncm/client/`：`_core.py` 管传输、cookie、节流与重试；`_routes.py` 集中
  所有内部路由路径；`domains/` 按资源领域放 facade（song / album / artist / playlist /
  podcast / search / comments / toplists / discovery / auth），`__init__.py` 把它们
  组合成 `NcmClient`。
- `src/citric_ncm/types/`：按领域拆分响应类型（album / artist / auth / comments /
  discovery / playlist / podcast / search / song / toplists，共享实体在 `common`），
  `__init__.py` 负责统一再导出。
- 新增一组接口时优先放进对应领域的 facade 和类型模块，并把路径加到 `_routes.py`；
  避免继续把 `client/__init__.py` 堆大。

## 检查

```bash
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv run pytest
```

测试是离线的，不访问真实接口；网络行为通过替换 `request` / `_post_once`，以及
`cffi_requests.AsyncSession` 的替身来验证。

## 真实请求联测

默认全部离线。需要联测时跑全量（覆盖率门槛也保留）：

```bash
CITRIC_NCM_LIVE=1 uv run pytest
```

只跑 live 用例时记得关掉覆盖率门槛：

```bash
CITRIC_NCM_LIVE=1 uv run pytest tests/test_live.py --no-cov
```

Windows PowerShell：

```powershell
$env:CITRIC_NCM_LIVE='1'; uv run pytest
$env:CITRIC_NCM_LIVE='1'; uv run pytest tests/test_live.py --no-cov
```

这会匿名请求搜索、歌曲、歌单、专辑、榜单、推荐、播客与新版公开接口，可能被 `-462` 风控挡住；
失败时先换出口或稍后再试。CI 不设置这个环境变量，所以 live 用例默认跳过。

live 用例会把每个原始响应写到仓库根目录的 `samples/live-<UTC>/<test>/`，该目录已
gitignore。`manifest.json` 记录路由、URL、响应 `code` 与文件名；不记录请求体或 cookie。

## 构建

```bash
uv build
uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py
uv run --isolated --no-project --with dist/*.tar.gz tests/smoke_test.py
```

## 版本

版本号只写在 `src/citric_ncm/__init__.py` 的 `__version__`。`pyproject.toml` 用
`dynamic = ["version"]` + `[tool.hatch.version]` 从同一个文件读取，不再手写第二份。

`uv_build` 不支持 dynamic version，所以构建后端用 hatchling。
