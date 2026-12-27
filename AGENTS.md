# AGENTS.md - fastapi-cbv

Instructions for AI coding agents and humans working in this repository.

## Project identity

| Item              | Value            |
| ----------------- | ---------------- |
| Distribution name | `fastapi-cbvs`   |
| Python import     | `fastapi_cbv`    |
| Source            | `src/fastapi_cbv/` |
| Tests             | `tests/`         |

## Setup

```bash
poetry install
```

## Build / quality checks

Run from the repository root (prefer `poetry run` if the venv is not active):

```bash
ruff check .
ruff format --check .
ty check
```

## Tests

```bash
pytest
```

With coverage (matches `[tool.coverage]` in `pyproject.toml`):

```bash
coverage run -m pytest
coverage report
```

## Documentation to read before behavioral changes

- [SPEC.md](SPEC.md) — behavior, DI rules, route binding rules, and edge cases.
- [REFERENCE.md](REFERENCE.md) — public DSL surface (`@cbv`, exceptions).
- [CONTRIBUTING.md](CONTRIBUTING.md) — setup, Conventional Commits, AAA in tests.

Update `SPEC.md` and `REFERENCE.md` whenever user-visible behavior or the public DSL changes.

## Design principles

- Keep the implementation flat, direct, and easy to read. Prefer explicit repetition over deep inheritance or speculative abstractions.
- Strict typing (`ty`, `py.typed`).
- Google-style docstrings with doctest examples on public APIs.
