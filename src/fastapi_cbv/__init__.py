"""Clean, strictly typed Class-Based Views for FastAPI."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from fastapi_cbv._cbv import cbv
from fastapi_cbv._exceptions import (
    ConfigurationError,
    FastAPICBVError,
    RegistrationError,
)


try:
    __version__ = version("fastapi-cbvs")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "0.0.0+unknown"


__all__ = [
    "ConfigurationError",
    "FastAPICBVError",
    "RegistrationError",
    "__version__",
    "cbv",
]
