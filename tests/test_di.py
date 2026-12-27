"""Unit tests for fastapi_cbv._di.DependencyBinder."""

from __future__ import annotations

import inspect
import sys
from typing import Annotated, Any, ClassVar

import pytest
from fastapi import (
    BackgroundTasks,
    Body,
    Cookie,
    Depends,
    File,
    Form,
    Header,
    Path,
    Query,
    Request,
    Response,
    Security,
    WebSocket,
)
from fastapi.security import SecurityScopes
from starlette.background import BackgroundTasks as StarletteBackgroundTasks
from starlette.requests import HTTPConnection

from fastapi_cbv._di import DependencyBinder
from fastapi_cbv._exceptions import ConfigurationError, RegistrationError


if sys.version_info >= (3, 12):
    from typing import TypeAliasType

    _LimitAlias = TypeAliasType("_LimitAlias", Annotated[int, Query(ge=1)])
else:
    _LimitAlias = Annotated[int, Query(ge=1)]


def _get_service() -> str:
    return "svc"


def _get_user() -> str:
    return "alice"


# ---------------------------------------------------------------------------
# Field Introspection
# ---------------------------------------------------------------------------


class TestDependencyIntrospection:
    def test_collects_di_markers_and_ignores_classvar_and_plain_fields(self) -> None:
        # Arrange
        class Controller:
            bare_classvar: ClassVar = "bare"
            typed_classvar: ClassVar[str] = "class-level"
            plain: str = "plain-default"
            plain_annotated: Annotated[str, "doc-only"] = "ignored"
            svc: str = Depends(_get_service)
            user: Annotated[str, Security(_get_user, scopes=["read"])]
            limit: Annotated[int, Query(ge=1)] = 20
            annotated_default: Annotated[str, "doc"] = Depends(_get_service)
            item_id: int = Path()
            x_token: str = Header()
            session_id: str = Cookie()
            payload: dict[str, Any] = Body()
            username: str = Form()
            upload: bytes = File()

        # Act
        DependencyBinder(Controller)
        sig = inspect.signature(Controller)

        # Assert
        assert list(sig.parameters) == [
            "svc",
            "user",
            "limit",
            "annotated_default",
            "item_id",
            "x_token",
            "session_id",
            "payload",
            "username",
            "upload",
        ]
        assert all(
            p.kind is inspect.Parameter.KEYWORD_ONLY for p in sig.parameters.values()
        )
        assert sig.parameters["limit"].default == 20
        assert sig.parameters["user"].default is inspect.Parameter.empty

    def test_collects_builtin_injected_types(self) -> None:
        # Arrange
        class Controller:
            request: Request
            response: Response
            websocket: WebSocket
            conn: HTTPConnection
            bg: BackgroundTasks
            starlette_bg: StarletteBackgroundTasks
            scopes: SecurityScopes
            annotated_req: Annotated[Request, "custom-meta"]

        # Act
        DependencyBinder(Controller)
        sig = inspect.signature(Controller)

        # Assert
        assert list(sig.parameters) == [
            "request",
            "response",
            "websocket",
            "conn",
            "bg",
            "starlette_bg",
            "scopes",
            "annotated_req",
        ]

    @pytest.mark.skipif(sys.version_info < (3, 12), reason="PEP 695 requires 3.12+")
    def test_collects_pep695_type_alias_di_field(self) -> None:
        # Arrange
        class Controller:
            limit: _LimitAlias = 10

        # Act
        DependencyBinder(Controller)
        sig = inspect.signature(Controller)

        # Assert
        assert list(sig.parameters) == ["limit"]
        assert sig.parameters["limit"].default == 10

    def test_collects_unannotated_di_fields(self) -> None:
        # Arrange
        class Controller:
            unannotated_dep = Depends(_get_service)
            unannotated_query = Query(default=10)
            plain_unannotated = "ignored"

        # Act
        DependencyBinder(Controller)
        sig = inspect.signature(Controller)

        # Assert
        assert list(sig.parameters) == ["unannotated_dep", "unannotated_query"]


# ---------------------------------------------------------------------------
# Class Initialization & Inheritance Rules
# ---------------------------------------------------------------------------


class TestClassInitialization:
    def test_custom_init_raises_configuration_error(self) -> None:
        # Arrange
        class Controller:
            svc: str = Depends(_get_service)

            def __init__(self, tag: str = "custom") -> None:
                self.tag = tag

        # Act & Assert
        with pytest.raises(ConfigurationError, match="custom __init__"):
            DependencyBinder(Controller)

    def test_inheriting_from_another_cbv_controller_raises(self) -> None:
        # Arrange
        class BaseController:
            svc: str = Depends(_get_service)

        class ChildController(BaseController):
            user: str = Depends(_get_user)

        DependencyBinder(BaseController)

        # Act & Assert
        with pytest.raises(ConfigurationError, match="must not inherit"):
            DependencyBinder(ChildController)

    def test_inheriting_from_plain_mixin_and_rebinding_same_class(self) -> None:
        # Arrange
        class BaseMixin:
            user: str = Depends(_get_user)

        class Controller(BaseMixin):
            svc: str = Depends(_get_service)

        # Act
        DependencyBinder(Controller)
        DependencyBinder(Controller)
        sig = inspect.signature(Controller)

        # Assert
        assert list(sig.parameters) == ["user", "svc"]


# ---------------------------------------------------------------------------
# Method Wrapping
# ---------------------------------------------------------------------------


class TestMethodWrapping:
    def test_wraps_sync_and_async_methods_preserving_metadata(self) -> None:
        # Arrange
        class Controller:
            svc: str = Depends(_get_service)

            async def handle_async(
                self, item_id: int, tag: str = "a", **extra: Any
            ) -> str:
                """Async docstring."""
                return f"{self.svc}:{item_id}:{tag}:{extra}"

            def handle_sync(self, value: int) -> str:
                """Sync docstring."""
                return f"{self.svc}:{value}"

        binder = DependencyBinder(Controller)

        # Act
        wrapped_async = binder.wrap(Controller.handle_async)
        wrapped_sync = binder.wrap(Controller.handle_sync)
        async_sig = inspect.signature(wrapped_async)
        sync_sig = inspect.signature(wrapped_sync)

        # Assert
        assert wrapped_async is Controller.handle_async
        assert wrapped_async.__name__ == "handle_async"
        assert wrapped_async.__qualname__.endswith("Controller.handle_async")
        assert wrapped_async.__doc__ == "Async docstring."
        assert async_sig.parameters["self"].annotation is Controller
        assert async_sig.parameters["item_id"].kind is inspect.Parameter.KEYWORD_ONLY
        assert async_sig.parameters["tag"].kind is inspect.Parameter.KEYWORD_ONLY
        assert async_sig.parameters["extra"].kind is inspect.Parameter.VAR_KEYWORD
        assert wrapped_sync is Controller.handle_sync
        assert sync_sig.parameters["value"].kind is inspect.Parameter.KEYWORD_ONLY

    def test_rejects_method_without_regular_self_or_with_positional_only(self) -> None:
        # Arrange
        class Controller:
            @staticmethod
            def no_args() -> None:
                pass

            @staticmethod
            def kw_only(*, x: int) -> int:
                return x

            def pos_only(self, x: int, /) -> int:
                return x

        binder = DependencyBinder(Controller)

        # Act & Assert
        with pytest.raises(RegistrationError, match="regular first parameter"):
            binder.wrap(Controller.no_args)
        with pytest.raises(RegistrationError, match="regular first parameter"):
            binder.wrap(Controller.kw_only)
        with pytest.raises(RegistrationError, match="regular first parameter"):
            binder.wrap(Controller.pos_only)
