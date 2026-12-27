# Contributing

## Setup

---

```bash
poetry install
pre-commit install
```

Use `poetry run …` unless the Poetry env is already active.

## Checks

---

From the repository root:

```bash
ruff check .
ruff format --check .
mypy src tests
pytest
coverage run -m pytest
coverage report
```

Optional: `pre-commit run --all-files`, `pyright`.

## Commits

---

[Conventional Commits](https://www.conventionalcommits.org/): `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `build`, `style`.

## Tests

---

Add or update tests next to the change:

- `tests/test_di.py` — unit tests for `DependencyBinder`.
- `tests/test_cbv.py` — integration tests for `@cbv` with `FastAPI` and `APIRouter`.
- `tests/test_websocket.py` — integration tests for WebSocket routes in `@cbv`.
- `tests/test_openapi.py` — OpenAPI schema verification tests.
- `tests/test_smoke.py` — package smoke test.

**AAA** (`# Arrange`, `# Act`, `# Assert`) is for multi-step tests:

- Every heading has a body. Do not leave an empty section.
- Split a fused assert: call under `# Act`, comparison under `# Assert`.
- Short predicate tests stay as plain `assert`s. No AAA headings.

## Docs

---

User-visible behavior or public DSL changes need [SPEC.md](SPEC.md) and [REFERENCE.md](REFERENCE.md) in the same change. README examples must stay consistent with those two.
