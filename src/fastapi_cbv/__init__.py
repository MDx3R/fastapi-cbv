"""Clean, strictly typed Class-Based Views for FastAPI."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version


try:
    __version__ = version("fastapi-cbv")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "0.0.0+unknown"


__all__ = [
    "__version__",
]
