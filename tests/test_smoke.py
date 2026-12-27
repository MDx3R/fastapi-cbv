"""Smoke tests for the fastapi_cbv package."""

from __future__ import annotations

import fastapi_cbv


def test_package_importable() -> None:
    assert fastapi_cbv.__doc__ is not None
    assert fastapi_cbv.__version__
