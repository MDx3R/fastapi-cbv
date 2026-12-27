# Changelog

All notable changes to this project are documented in this file.

## [0.1.0] - 2026-12-27

First release: typed Class-Based Views (`@cbv`) for FastAPI 0.165+.

- `@cbv(*routers)` decorator working with one or more native `APIRouter` instances (HTTP and WebSocket) via `app.include_router(router)`, leaving helper methods untouched.
- Per-request dependency injection for FastAPI markers (`Depends`, `Security`, `Query`, `Path`, `Header`, `Cookie`, `Body`, `Form`, `File`, `Annotated[...]`, PEP 695 type aliases, and unannotated markers) and built-in FastAPI/Starlette types (`Request`, `Response`, `WebSocket`, `HTTPConnection`, `BackgroundTasks`, `SecurityScopes`).
- Explicit DI filtering keeping `ClassVar` and plain attributes out of OpenAPI.
- Strict typing (`ty`, `py.typed`), Python 3.11–3.15, FastAPI `>=0.165.0,<1.0.0`.
