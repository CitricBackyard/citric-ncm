# Contributing

Thanks for taking the time to improve `citric-ncm`.

## Development setup

The project uses [uv](https://docs.astral.sh/uv/) and requires Python 3.10+.

```bash
git clone <repository-url>
cd citric-ncm
uv sync --group dev
```

## Checks

Run these before opening a pull request:

```bash
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv run pytest
uv build
```

The test suite is offline by design; it must not call the real API. Network
behaviour is covered by unit tests with stub transports instead.

## Style

- Code, comments and docstrings follow the existing conventions (Chinese
  docstrings, English exception messages).
- Ruff handles formatting and linting; ty is the only type checker.
- Keep the public surface typed. New public names need to be re-exported from
  `citric_ncm/__init__.py` only when they are part of the intended API.
- Update `CHANGELOG.md` for user-visible changes.
- Write commit messages in Conventional Commits style, one logical change per
  commit.

## Security

- Never commit cookies, tokens or credentials. Tests use synthetic values only.
- Do not paste real login cookies into issues, pull requests or discussion
  threads.
- The library intentionally does not persist cookies; keep it that way unless a
  design discussion says otherwise.

## Release

1. Bump `version` in `pyproject.toml` and `__version__` in
   `src/citric_ncm/__init__.py` to the same value.
2. Move the `CHANGELOG.md` entries from Unreleased into the new version.
3. Commit the release, then create and push a tag such as `v0.2.0`.
4. The `Release` workflow refuses a tag that does not match the version,
   builds the distributions, smoke-tests the wheel and sdist, and publishes
   to PyPI through trusted publishing.

Publishing expects a PyPI trusted publisher configured for this repository and
the `pypi` environment in GitHub.
