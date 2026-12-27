"""Class-based view decorator and binder for FastAPI controllers."""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, TypeVar

from fastapi import APIRouter
from fastapi.routing import APIRoute, APIWebSocketRoute

from fastapi_cbv._di import DependencyBinder
from fastapi_cbv._exceptions import ConfigurationError


if TYPE_CHECKING:
    from collections.abc import Callable


T = TypeVar("T")


class CBVBinder:
    """Binds a controller class's FastAPI route methods for per-request DI.

    Args:
        *routers: One or more standalone ``APIRouter`` instances carrying the
            controller's routes.

    Raises:
        ConfigurationError: If no routers are provided, any argument is not an
            ``APIRouter``, or a router is already bound to a ``FastAPI`` app.
    """

    def __init__(self, *routers: APIRouter) -> None:
        if not routers:
            msg = "At least one APIRouter must be provided to @cbv."
            raise ConfigurationError(msg)

        self._routers = tuple(self._validate_router(r) for r in routers)

    def bind(self, cls: type[T], /) -> type[T]:
        """Bind matching route methods on `cls` and return `cls` unchanged."""
        binder = DependencyBinder(cls)
        route_endpoints = {
            route.endpoint
            for router in self._routers
            for route in router.routes
            if isinstance(route, (APIRoute, APIWebSocketRoute))
            and inspect.isfunction(route.endpoint)
        }
        for value in vars(cls).values():
            if inspect.isfunction(value) and value in route_endpoints:
                binder.wrap(value)

        return cls

    def _validate_router(self, target: object, /) -> APIRouter:
        if not isinstance(target, APIRouter):
            msg = (
                f"Expected APIRouter instances in @cbv(...), got "
                f"{type(target).__name__}. Usage: @cbv(router)."
            )
            raise ConfigurationError(msg)

        if target.dependency_overrides_provider is not None:
            msg = (
                "Cannot pass FastAPI.router directly to @cbv; declare routes on "
                "an APIRouter and include it via app.include_router(router)."
            )
            raise ConfigurationError(msg)

        return target


def cbv(*routers: APIRouter) -> Callable[[type[T]], type[T]]:
    """Turn a class into a FastAPI Class-Based View bound to `routers`.

    Routes are declared on native ``APIRouter`` instances and attached to the
    application via ``app.include_router(router)`` after ``@cbv(*routers)``
    decorates the controller class. Helper methods not registered on `routers`
    are left untouched.

    Args:
        *routers: One or more standalone ``APIRouter`` instances.

    Returns:
        Class decorator returning the decorated class unchanged.

    Raises:
        ConfigurationError: If no routers are given, any argument is not a
            standalone ``APIRouter``, the class defines a custom ``__init__``,
            or it inherits from another ``@cbv`` controller.
        RegistrationError: If a registered route method does not accept
            ``self`` as a regular first parameter or uses positional-only
            parameters.

    Example:
        >>> from fastapi import APIRouter, Depends, FastAPI
        >>> from fastapi.testclient import TestClient
        >>> from fastapi_cbv import cbv
        >>> router = APIRouter()
        >>> def get_greeting() -> str:
        ...     return "hello"
        >>> @cbv(router)
        ... class GreetingController:
        ...     greeting: str = Depends(get_greeting)
        ...
        ...     @router.get("/greet/{name}")
        ...     def greet(self, name: str) -> dict[str, str]:
        ...         return {"message": f"{self.greeting}, {name}"}
        >>> app = FastAPI()
        >>> app.include_router(router)
        >>> TestClient(app).get("/greet/world").json()
        {'message': 'hello, world'}
    """
    binder = CBVBinder(*routers)

    def decorator(cls: type[T], /) -> type[T]:
        return binder.bind(cls)

    return decorator
