![Checks](https://github.com/MDx3R/fastapi-cbv/actions/workflows/ci.yml/badge.svg)
![PyPI](https://img.shields.io/pypi/v/fastapi-cbvs.svg)
![Python 3.11+](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

# fastapi-cbv

**Typed Class-Based Views for FastAPI**. Works directly with native `APIRouter` instances, including multi-router controllers and support for native annotation-based FastAPI DI.

Public API and behavioral rules are documented in [REFERENCE.md](REFERENCE.md) and [SPEC.md](SPEC.md).

## Installation

```bash
pip install fastapi-cbvs
```

_fastapi-cbv_ requires Python 3.11+ and FastAPI 0.165+.

## Usage

Normally you repeat shared dependencies on every endpoint:

```python
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/{tenant_id}/export/chats")
async def export_chats(
    tenant_id: int,
    limit: int = 100,
    presenter: IXlsxPresenter = Depends(),
    use_case: IExportChatsUseCase = Depends(),
) -> StreamingResponse:
    rows = await use_case.execute(tenant_id=tenant_id, limit=limit)
    return StreamingResponse(presenter.render(rows))


@router.get("/{tenant_id}/export/messages")
async def export_messages(
    tenant_id: int,
    limit: int = 100,
    presenter: IXlsxPresenter = Depends(),
    use_case: IExportMessagesUseCase = Depends(),
) -> StreamingResponse:
    rows = await use_case.execute(tenant_id=tenant_id, limit=limit)
    return StreamingResponse(presenter.render(rows))
```

Here's how **fastapi-cbv** cleans it up:

```python
from typing import Annotated, ClassVar

from fastapi import APIRouter, Depends, FastAPI, Path, Query
from fastapi.responses import StreamingResponse
from fastapi_cbv import cbv

router = APIRouter(prefix="/analytics", tags=["analytics"])


@cbv(router)
class AnalyticsExportController:
    presenter: IXlsxPresenter = Depends()
    export_chats_use_case: IExportChatsUseCase = Depends()
    export_messages_use_case: IExportMessagesUseCase = Depends()
    tenant_id: Annotated[int, Path(gt=0)]
    limit: Annotated[int, Query(ge=1, le=10_000)] = 100

    # Plain attributes and ClassVar stay on the class and never leak into OpenAPI
    MEDIA_TYPE: ClassVar[str] = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    @router.get("/{tenant_id}/export/chats")
    async def export_chats(self) -> StreamingResponse:
        rows = await self.export_chats_use_case.execute(
            tenant_id=self.tenant_id,
            limit=self.limit,
        )
        return StreamingResponse(
            self.presenter.render(rows),
            media_type=self.MEDIA_TYPE,
        )

    @router.get("/{tenant_id}/export/messages")
    async def export_messages(self) -> StreamingResponse:
        rows = await self.export_messages_use_case.execute(
            tenant_id=self.tenant_id,
            limit=self.limit,
        )
        return StreamingResponse(
            self.presenter.render(rows),
            media_type=self.MEDIA_TYPE,
        )


app = FastAPI()
app.include_router(router)
```

One controller can span multiple routers, including HTTP and WebSocket routes:

```python
from fastapi import APIRouter, Depends, FastAPI, WebSocket
from fastapi_cbv import cbv

http_router = APIRouter(prefix="/v1/chats", tags=["chats"])
ws_router = APIRouter(prefix="/ws/chats")


@cbv(http_router, ws_router)
class ChatController:
    chat_service: IChatService = Depends()
    websocket: WebSocket

    @http_router.get("/{chat_id}")
    async def get_chat(self, chat_id: int) -> ChatDTO:
        return await self.chat_service.get(chat_id)

    @ws_router.websocket("/{chat_id}")
    async def stream_chat(self, chat_id: int) -> None:
        await self.websocket.accept()
        async for msg in self.chat_service.subscribe(chat_id):
            await self.websocket.send_json(msg)


app = FastAPI()
app.include_router(http_router)
app.include_router(ws_router)
```

Shared dependencies can be extracted into plain mixins:

```python
class TenantMixin:
    user: Annotated[User, Depends(get_current_user)]
    tenant_id: Annotated[int, Path(gt=0)]


@cbv(router)
class ReportsController(TenantMixin):
    repo: IReportRepository = Depends()

    @router.get("/{tenant_id}/reports")
    async def list_reports(self) -> list[ReportDTO]:
        return await self.repo.list_for_tenant(self.tenant_id, self.user)
```

## Limitations & non-goals

- **Include routers after `@cbv`.** Declare routes on standalone `APIRouter` instances and call `app.include_router(router)` after `@cbv(*routers)` decorates the class. Direct `@app.get(...)` / `@cbv(app.router)` is not supported.
- **No custom `__init__`.** Declare dependencies as class attributes; defining `__init__` raises `ConfigurationError`.
- **No `@cbv`-to-`@cbv` inheritance.** Inherit from plain mixins instead.
- **No custom router wrapper.** The library works with native `fastapi.APIRouter` directly.

## Development

```bash
poetry install
ruff check .
ruff format --check .
ty check
pytest
coverage run -m pytest
coverage report
```

See **[CONTRIBUTING.md](CONTRIBUTING.md)** for setup, commits, and tests. Agents follow **[AGENTS.md](AGENTS.md)**.

## License

MIT
