"""Exceptions raised by fastapi-cbv."""

from __future__ import annotations


class FastAPICBVError(Exception):
    """Base exception for all ``fastapi-cbv`` errors."""


class ConfigurationError(FastAPICBVError):
    """Invalid CBV controller or router configuration."""


class RegistrationError(FastAPICBVError):
    """Invalid CBV endpoint method signature or registration."""
