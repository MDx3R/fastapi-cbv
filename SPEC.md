# SPEC - behavioral specification (fastapi-cbv)

This document describes **what** the library must do from a user's perspective. It does not prescribe internal implementation.

## Purpose

The library provides a **declarative, strictly typed Class-Based Views (CBV)** decorator (`@cbv`) for **FastAPI**. It works directly with native `APIRouter` and `FastAPI` instances with per-request dependency injection and zero extra router abstraction or global state.

## Non-goals

- No custom router abstraction duplicating FastAPI's `APIRouter` API.
- No dynamic inheritance from FastAPI router classes.
- No method-name-to-HTTP-verb auto-routing (`*urls`).
