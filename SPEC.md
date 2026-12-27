# SPEC - behavioral specification (fastapi-cbv)

This document describes **what** the library must do from a user's perspective. It does not prescribe internal implementation.

## Purpose

The library provides a typed `@cbv(*routers)` decorator for **FastAPI** that turns a class into a per-request dependency-injected controller working directly with native `APIRouter` instances.

## Core principles

1. **Native FastAPI routers** - routes are declared with standard `APIRouter` decorators (`@router.get`, `@router.post`, `@router.websocket`, etc.) with native typing, middleware, `route_class`, and OpenAPI behavior.
2. **Per-request dependency injection** - FastAPI resolves class-level dependencies on every incoming HTTP request or WebSocket connection onto a fresh controller instance. State is never shared across requests via `self`.
3. **Explicit DI without OpenAPI leaks** - `ClassVar` and plain class attributes without DI markers are left on the class and never exposed as request parameters.
4. **Helper isolation** - only route endpoints registered on the routers passed to `@cbv(*routers)` are bound; helper methods and descriptors remain untouched.
5. **Sync and async** - both `async def` and `def` endpoint methods are supported identically.
6. **Zero global state** - no global registries or monkey-patching of FastAPI classes.

## Class-Based View binding (`@cbv(*routers)`)

- `@cbv(*routers)` accepts one or more standalone `APIRouter` instances and returns the decorated class unchanged. Passing zero arguments, a non-`APIRouter`, or a router already bound to a `FastAPI` app (`app.router`) raises `ConfigurationError`.
- Attach routers via `app.include_router(router)` (or nested `parent.include_router(router)`) **after** `@cbv(*routers)` decorates the class.
- **DI field classification**:
  - `ClassVar` annotations are ignored.
  - Attributes carrying FastAPI DI markers (`Depends`, `Security`, `Query`, `Path`, `Header`, `Cookie`, `Body`, `Form`, `File`) as defaults, inside `Annotated[T, ...]` (including PEP 695 type aliases on Python 3.12+), or as unannotated class attributes are collected as keyword-only DI parameters.
  - Built-in FastAPI/Starlette types (`HTTPConnection`, `Request`, `WebSocket`, `Response`, `BackgroundTasks`, `SecurityScopes`, and subclasses) are collected without requiring `Depends(...)`.
  - Plain defaults alongside `Annotated` (for example `limit: Annotated[int, Query(ge=1)] = 20`) are preserved.
  - Plain attributes without DI markers are left untouched.
- **No custom `__init__`** - defining a custom `__init__` on a CBV controller raises `ConfigurationError`.
- **No `@cbv`-to-`@cbv` inheritance** - inheriting from plain mixins is supported; inheriting from another `@cbv` controller raises `ConfigurationError`.
- **Method binding**:
  - Every bound route method must accept `self` as a regular first parameter and must not use positional-only parameters (`/`), otherwise `RegistrationError` is raised.
  - `self` is bound via `Depends(cls)` and subsequent positional parameters become `KEYWORD_ONLY`.
  - Method metadata (`__name__`, `__qualname__`, `__doc__`, `__module__`, `__annotations__`) is preserved.

## Edge cases

- Mixed HTTP + WebSocket controllers declaring both `Request` and `WebSocket` skip attributes absent from the active request type instead of raising `KeyError`.
- Router-level `prefix`, `tags`, `dependencies`, `responses`, `route_class`, explicit `name=`, and route ordering are preserved natively by FastAPI without duplication.
- Passing `@cbv()`, a non-`APIRouter`, `app.router`, a custom `__init__`, or inheriting from another `@cbv` controller raises `ConfigurationError`.
- Binding a route method without a regular `self` parameter or with positional-only parameters raises `RegistrationError`.

## Non-goals

- No custom router abstraction duplicating `fastapi.APIRouter`.
- No direct `@app.get(...)` registration on `FastAPI()` (routes go through `APIRouter` + `include_router`).
- No method-name-to-HTTP-verb auto-routing.
