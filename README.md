# fastapi-cbv

![Checks](https://github.com/MDx3R/fastapi-cbv/actions/workflows/ci.yml/badge.svg)
![PyPI](https://img.shields.io/pypi/v/fastapi-cbv.svg)
![Python 3.11+](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

Clean, strictly typed **Class-Based Views** (`@cbv`) for **FastAPI**.

Works directly with native FastAPI `APIRouter` and `FastAPI` applications — including multi-router controllers, WebSockets, custom `route_class`, and interface-based DI — with per-request dependency injection and zero extra router abstraction.

Full API and behavioral documentation live in [REFERENCE.md](REFERENCE.md) and [SPEC.md](SPEC.md).

## Installation

```bash
pip install fastapi-cbv
```

Requires Python 3.11+ and FastAPI 0.115+.

## Development

```bash
poetry install
poetry run ruff check .
poetry run ruff format --check .
poetry run mypy src tests
poetry run coverage run -m pytest
poetry run coverage report
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.

## License

MIT — see [LICENSE](LICENSE).
