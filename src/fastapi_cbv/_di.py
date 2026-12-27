"""Dependency introspection and method wrapping for FastAPI CBV classes."""

from __future__ import annotations

import inspect
import sys
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    ClassVar,
    get_args,
    get_origin,
    get_type_hints,
)

from fastapi import Depends, Response, params as fastapi_params
from fastapi.security import SecurityScopes
from starlette.background import BackgroundTasks
from starlette.requests import HTTPConnection
from starlette.routing import get_name

from fastapi_cbv._exceptions import ConfigurationError, RegistrationError


if TYPE_CHECKING:
    from collections.abc import Callable

if sys.version_info >= (3, 12):
    from typing import TypeAliasType


class DependencyBinder:
    """Introspects a CBV class and binds its unbound endpoint methods for DI.

    Patches ``cls.__init__`` and ``cls.__signature__`` once so ``Depends(cls)``
    resolves class-level FastAPI dependencies per incoming request or WebSocket
    connection.

    Args:
        cls: Controller class to initialize for per-request DI.

    Raises:
        ConfigurationError: If `cls` defines a custom ``__init__`` or inherits
            from another ``@cbv`` controller.
    """

    CBV_CLASS_KEY = "__fastapi_cbv_initialized__"
    _DI_MARKERS = (
        fastapi_params.Depends,
        fastapi_params.Param,
        fastapi_params.Body,
    )
    _BUILTIN_TYPES = (
        HTTPConnection,
        Response,
        BackgroundTasks,
        SecurityScopes,
    )

    def __init__(self, cls: type[Any], /) -> None:
        self._cls = cls
        self._init_cls()

    def wrap(self, method: Callable[..., Any], /) -> Callable[..., Any]:
        """Update an unbound CBV method's signature so ``self`` uses ``Depends``.

        Args:
            method: Unbound endpoint method defined on the bound controller class.

        Returns:
            The method itself with an updated ``__signature__``.

        Raises:
            RegistrationError: If `method` does not accept ``self`` as a regular
                first parameter or declares positional-only parameters.
        """
        old_sig = inspect.signature(method)
        old_params = list(old_sig.parameters.values())
        if (
            not old_params
            or old_params[0].kind is not inspect.Parameter.POSITIONAL_OR_KEYWORD
        ):
            msg = (
                f"CBV handler {self._cls.__name__}.{get_name(method)} must accept "
                "a regular first parameter ('self')."
            )
            raise RegistrationError(msg)

        first = old_params[0].replace(default=Depends(self._cls), annotation=self._cls)
        rest = [
            p.replace(kind=inspect.Parameter.KEYWORD_ONLY)
            if p.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
            else p
            for p in old_params[1:]
        ]
        setattr(method, "__signature__", old_sig.replace(parameters=[first, *rest]))  # noqa: B010
        return method

    def _init_cls(self) -> None:
        cls = self._cls
        if self.CBV_CLASS_KEY in cls.__dict__:
            return

        if any(self.CBV_CLASS_KEY in base.__dict__ for base in cls.__mro__[1:]):
            msg = (
                f"CBV controller {cls.__name__} must not inherit from another "
                "@cbv controller."
            )
            raise ConfigurationError(msg)

        if cls.__init__ is not object.__init__:
            msg = (
                f"CBV controller {cls.__name__} must not define a custom __init__; "
                "declare dependencies as class attributes."
            )
            raise ConfigurationError(msg)

        di_params = self._collect_di_parameters()
        di_names = tuple(p.name for p in di_params)

        def new_init(self_obj: Any, /, **kwargs: Any) -> None:
            for name in di_names:
                if name in kwargs:
                    setattr(self_obj, name, kwargs[name])

        cls.__init__ = new_init
        cls.__signature__ = inspect.Signature(parameters=di_params)
        setattr(cls, self.CBV_CLASS_KEY, True)

    def _collect_di_parameters(self) -> list[inspect.Parameter]:
        parameters: list[inspect.Parameter] = []
        seen: set[str] = set()

        for name, hint in get_type_hints(self._cls, include_extras=True).items():
            seen.add(name)
            default = getattr(self._cls, name, inspect.Parameter.empty)
            if not self._is_di_field(hint, default):
                continue

            parameters.append(
                inspect.Parameter(
                    name,
                    inspect.Parameter.KEYWORD_ONLY,
                    default=default,
                    annotation=hint,
                )
            )

        for base in self._cls.__mro__:
            for name, value in vars(base).items():
                if name in seen:
                    continue

                seen.add(name)
                if isinstance(value, self._DI_MARKERS):
                    parameters.append(
                        inspect.Parameter(
                            name, inspect.Parameter.KEYWORD_ONLY, default=value
                        )
                    )

        return parameters

    def _is_di_field(self, hint: Any, default: Any) -> bool:
        if sys.version_info >= (3, 12):
            while isinstance(hint, TypeAliasType):
                hint = hint.__value__

        if hint is ClassVar or get_origin(hint) is ClassVar:
            return False

        if isinstance(default, self._DI_MARKERS):
            return True

        base, *meta = get_args(hint) if get_origin(hint) is Annotated else (hint,)
        return (
            isinstance(base, type) and issubclass(base, self._BUILTIN_TYPES)
        ) or any(isinstance(m, self._DI_MARKERS) for m in meta)
