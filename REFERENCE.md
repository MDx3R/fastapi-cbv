# REFERENCE - DSL surface (fastapi-cbv)

Catalog of the **public** DSL (everything is exported from `fastapi_cbv`):

- **Core**: `cbv`
- **Exceptions**: `FastAPICBVError`, `ConfigurationError`, `RegistrationError`

## Core

### `@cbv(*routers)`

Class decorator turning a class into a FastAPI Class-Based View bound to one or more standalone `APIRouter` instances. Returns the decorated class unchanged.

```python
cbv(*routers: APIRouter) -> Callable[[type[T]], type[T]]
```

- Finds all `APIRoute` and `APIWebSocketRoute` endpoints on `routers` defined on `cls` and binds `self` via `Depends(cls)`. Helper methods not registered on `routers` are left untouched.
- Include `routers` via `app.include_router(router)` after `@cbv(*routers)` decorates the class.
- Class-level FastAPI dependencies (`Depends`, `Security`, `Query`, `Path`, `Header`, `Cookie`, `Body`, `Form`, `File` — via defaults, `Annotated[...]`, or unannotated attributes) and built-in FastAPI/Starlette types (`Request`, `Response`, `WebSocket`, `HTTPConnection`, `BackgroundTasks`, `SecurityScopes`) are injected per request onto a fresh instance of `cls`.
- `ClassVar` and plain attributes without DI markers are ignored.

**Usage sketch:**

```python
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Path, Query
from fastapi_cbv import cbv

router = APIRouter(prefix="/analytics", tags=["analytics"])


@cbv(router)
class AnalyticsExportController:
    presenter: IXlsxPresenter = Depends()
    use_case: IExportUseCase = Depends()
    tenant_id: Annotated[int, Path(gt=0)]
    limit: Annotated[int, Query(ge=1, le=1000)] = 100

    @router.get("/{tenant_id}/export")
    async def export(self) -> dict[str, str]:
        data = await self.use_case.execute(self.tenant_id, self.limit)
        return {"file": self.presenter.render(data)}


app = FastAPI()
app.include_router(router)
```

## Errors

| Exception | When raised |
| --- | --- |
| `FastAPICBVError` | Base type for all `fastapi-cbv` errors. |
| `ConfigurationError` | No routers passed, non-`APIRouter` or `app.router` passed, custom `__init__`, or inheriting from another `@cbv` controller. |
| `RegistrationError` | Route method missing a regular `self` parameter or declaring positional-only parameters (`/`). |

---

For behavioral rules and edge cases, see [SPEC.md](SPEC.md).
