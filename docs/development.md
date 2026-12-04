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

## 构建

```bash
uv build
uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py
uv run --isolated --no-project --with dist/*.tar.gz tests/smoke_test.py
```

## 版本

版本号只写在 `pyproject.toml` 的 `[project].version`。运行时的
`citric_ncm.__version__` 通过 `importlib.metadata.version("citric-ncm")` 读取，源码里
不再有第二份版本常量。因为依赖安装后的元数据，开发时请先 `uv sync`。

## 发布

目前只发布 GitHub 仓库，不做 PyPI 发布。CI 在 push / pull request 时跑 lint、类型检查、
多 Python 版本的测试，以及 wheel / sdist 的构建与冒烟测试。
