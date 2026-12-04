# 开发

本仓库使用 [uv](https://docs.astral.sh/uv/) 管理环境，Python 3.10+。

## 环境

```bash
uv sync --group dev
```

## 检查

```bash
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv run pytest
```

测试是离线的，不访问真实接口；网络行为用替换 `request` / `_post_once` 的替身验证。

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

这会匿名请求搜索、歌曲详情和歌词，可能被 `-462` 风控挡住；失败时先换出口或稍后再试。
CI 不设置这个环境变量，所以 live 用例默认跳过。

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

`uv_build` 不支持 dynamic version，所以构建后端用 hatchling。这是用代码侧版本号的
代价：多一个成熟但相对重一点的构建后端。

## 发布

目前只发布 GitHub 仓库，不做 PyPI 发布。CI 在 push / pull request 时跑 lint、类型检查、
多 Python 版本的测试，以及 wheel / sdist 的构建与冒烟测试。
