"""Integration tests for @cbv(*routers) with native FastAPI APIRouter."""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Annotated, Any, ClassVar, Protocol
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Cookie,
    Depends,
    FastAPI,
    Header,
    Path,
    Query,
    Request,
    Response,
    Security,
)
from fastapi.responses import PlainTextResponse
from fastapi.routing import APIRoute
from fastapi.security import SecurityScopes
from fastapi.testclient import TestClient
from pydantic import BaseModel

from fastapi_cbv import ConfigurationError, RegistrationError, cbv


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Coroutine


class IExportUseCase(Protocol):
    async def execute(self, tenant_id: int, limit: int) -> str: ...


class ItemPayload(BaseModel):
    name: str


def _get_principal(
    scopes: SecurityScopes,
    x_user: Annotated[str, Header()],
) -> str:
    return f"{x_user}:{'/'.join(scopes.scopes)}"


# ---------------------------------------------------------------------------
# Core CBV Execution & DI
# ---------------------------------------------------------------------------


class TestCBVExecution:
    def test_per_request_isolation_sync_async_helpers_and_yield_deps(self) -> None:
        # Arrange
        instances: list[object] = []
        cleaned: list[bool] = []
        bg_events: list[str] = []

        async def get_tag() -> AsyncIterator[str]:
            yield "v1"
            cleaned.append(True)

        router = APIRouter(prefix="/items", tags=["items"])

        @cbv(router)
        class ItemController:
            tag: str = Depends(get_tag)
            request: Request
            response: Response
            background_tasks: BackgroundTasks
            PLAIN_CONST: ClassVar[str] = "const"
            plain_attr: str = "helper"

            @router.get("/async/{item_id}")
            async def get_async(self, item_id: int) -> dict[str, Any]:
                instances.append(self)
                self.response.headers["x-cbv"] = self.PLAIN_CONST
                self.background_tasks.add_task(bg_events.append, f"seen:{item_id}")
                return {
                    "id": item_id,
                    "tag": self.tag,
                    "path": self.request.url.path,
                    "helper": self.helper(item_id),
                }

            @router.get("/sync/{item_id}")
            def get_sync(self, item_id: int) -> dict[str, Any]:
                instances.append(self)
                return {"id": item_id, "tag": self.tag}

            def helper(self, item_id: int) -> str:
                return f"{self.plain_attr}:{self.tag}:{item_id}"

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)

        # Act
        r1 = client.get("/items/async/1")
        r2 = client.get("/items/async/2")
        r3 = client.get("/items/sync/3")
        helper_sig = inspect.signature(ItemController.helper)

        # Assert
        assert r1.status_code == 200
        assert r1.headers["x-cbv"] == "const"
        assert r1.json() == {
            "id": 1,
            "tag": "v1",
            "path": "/items/async/1",
            "helper": "helper:v1:1",
        }
        assert r2.status_code == 200
        assert r3.status_code == 200
        assert r3.json() == {"id": 3, "tag": "v1"}
        assert len(instances) == 3
        assert instances[0] is not instances[1]
        assert instances[1] is not instances[2]
        assert len(cleaned) == 3
        assert bg_events == ["seen:1", "seen:2"]
        assert helper_sig.parameters["self"].default is inspect.Parameter.empty

    def test_interface_based_di_with_dependency_overrides(self) -> None:
        # Arrange
        router = APIRouter(prefix="/analytics")

        @cbv(router)
        class AnalyticsExportController:
            export_use_case: IExportUseCase = Depends()
            tenant_id: Annotated[int, Path(gt=0)]
            limit: Annotated[int, Query(ge=1, le=100)] = 25

            @router.get("/{tenant_id}/export")
            async def export(self) -> dict[str, str]:
                result = await self.export_use_case.execute(self.tenant_id, self.limit)
                return {"result": result}

        def fake_execute(tenant_id: int, limit: int) -> str:
            return f"exported:{tenant_id}:{limit}"

        export_use_case = Mock(
            spec=IExportUseCase,
            execute=AsyncMock(side_effect=fake_execute),
        )

        def override_export_use_case() -> IExportUseCase:
            return export_use_case

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[IExportUseCase] = override_export_use_case
        client = TestClient(app)

        # Act
        default_resp = client.get("/analytics/7/export")
        custom_resp = client.get("/analytics/7/export?limit=50")

        # Assert
        assert default_resp.status_code == 200
        assert default_resp.json() == {"result": "exported:7:25"}
        assert custom_resp.status_code == 200
        assert custom_resp.json() == {"result": "exported:7:50"}

    def test_shared_header_cookie_body_and_security(self) -> None:
        # Arrange
        router = APIRouter()

        @cbv(router)
        class SecureController:
            principal: Annotated[str, Security(_get_principal, scopes=["write"])]
            session_id: Annotated[str, Cookie()] = "anon"

            @router.post("/items")
            async def create(self, payload: ItemPayload) -> dict[str, str]:
                return {
                    "principal": self.principal,
                    "session": self.session_id,
                    "name": payload.name,
                }

            @router.post("/note")
            async def submit_note(
                self, note: Annotated[str, Body(embed=True)]
            ) -> dict[str, str]:
                return {"principal": self.principal, "note": note}

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)

        # Act
        client.cookies.set("session_id", "s-42")
        r_json = client.post(
            "/items",
            json={"name": "book"},
            headers={"x-user": "alice"},
        )
        r_note = client.post(
            "/note",
            json={"note": "hello"},
            headers={"x-user": "bob"},
        )

        # Assert
        assert r_json.status_code == 200
        assert r_json.json() == {
            "principal": "alice:write",
            "session": "s-42",
            "name": "book",
        }
        assert r_note.status_code == 200
        assert r_note.json() == {"principal": "bob:write", "note": "hello"}


# ---------------------------------------------------------------------------
# Router Semantics, Custom Route Class, Multi-Router & Errors
# ---------------------------------------------------------------------------


class TestRouterSemantics:
    def test_does_not_duplicate_router_dependencies_or_tags(self) -> None:
        # Arrange
        dep_calls: list[int] = []

        def count_dep() -> None:
            dep_calls.append(1)

        router = APIRouter(
            prefix="/orders",
            tags=["orders"],
            dependencies=[Depends(count_dep)],
        )

        @cbv(router)
        class OrderController:
            @router.get("/", tags=["list"])
            async def list_orders(self) -> list[str]:
                return ["o1"]

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)

        # Act
        resp = client.get("/orders/")
        schema = app.openapi()

        # Assert
        assert resp.status_code == 200
        assert len(dep_calls) == 1
        assert schema["paths"]["/orders/"]["get"]["tags"] == ["orders", "list"]

    def test_preserves_route_order_non_cbv_routes_and_custom_names(self) -> None:
        # Arrange
        router = APIRouter(prefix="/users")

        @router.get("/standalone")
        async def standalone() -> str:
            return "standalone"

        @cbv(router)
        class UserController:
            @router.get("/me", name="current_user_profile")
            async def me(self, request: Request) -> dict[str, str]:
                return {
                    "who": "me",
                    "url": str(request.url_for("current_user_profile")),
                }

            @router.get("/{user_id}")
            async def by_id(self, user_id: str) -> dict[str, str]:
                return {"who": user_id}

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)

        # Act
        r_standalone = client.get("/users/standalone")
        r_me = client.get("/users/me")
        r_other = client.get("/users/42")

        # Assert
        assert r_standalone.json() == "standalone"
        assert r_me.json()["who"] == "me"
        assert r_me.json()["url"].endswith("/users/me")
        assert r_other.json() == {"who": "42"}

    def test_preserves_custom_route_class(self) -> None:
        # Arrange
        class HeaderInjectingRoute(APIRoute):
            def get_route_handler(
                self,
            ) -> Callable[[Request], Coroutine[Any, Any, Response]]:
                original = super().get_route_handler()

                async def wrapped(request: Request) -> Response:
                    response = await original(request)
                    response.headers["x-custom-route"] = "applied"
                    return response

                return wrapped

        router = APIRouter(route_class=HeaderInjectingRoute)

        @cbv(router)
        class CustomRouteController:
            @router.get("/custom")
            async def custom(self) -> PlainTextResponse:
                return PlainTextResponse("ok")

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)

        # Act
        resp = client.get("/custom")

        # Assert
        assert resp.status_code == 200
        assert resp.headers["x-custom-route"] == "applied"

    def test_multi_router_nested_include_and_plain_mixin(self) -> None:
        # Arrange
        v1 = APIRouter(prefix="/v1")
        v2 = APIRouter(prefix="/v2")

        def get_source() -> str:
            return "shared"

        class SourceMixin:
            source: str = Depends(get_source)

        @cbv(v1, v2)
        class DualController(SourceMixin):
            @v1.get("/ping")
            @v2.get("/ping")
            async def ping(self) -> dict[str, str]:
                return {"source": self.source}

        api = APIRouter(prefix="/api")
        api.include_router(v1)
        api.include_router(v2)
        app = FastAPI()
        app.include_router(api)
        client = TestClient(app)

        # Act
        r1 = client.get("/api/v1/ping")
        r2 = client.get("/api/v2/ping")

        # Assert
        assert r1.json() == {"source": "shared"}
        assert r2.json() == {"source": "shared"}

    def test_cbv_without_routers_raises_configuration_error(self) -> None:
        with pytest.raises(ConfigurationError, match="At least one APIRouter"):
            cbv()

    def test_cbv_with_invalid_router_raises_configuration_error(self) -> None:
        invalid_router: Any = object()

        with pytest.raises(ConfigurationError, match="Expected APIRouter"):
            cbv(invalid_router)

    def test_cbv_with_app_router_raises_configuration_error(self) -> None:
        app = FastAPI()

        with pytest.raises(ConfigurationError, match=r"FastAPI\.router"):
            cbv(app.router)

    def test_route_method_without_self_raises_registration_error(self) -> None:
        # Arrange
        router = APIRouter()

        # Act & Assert
        with pytest.raises(RegistrationError, match="regular first parameter"):

            @cbv(router)
            class BrokenController:
                @router.get("/broken")
                def broken() -> str:
                    return "never"
