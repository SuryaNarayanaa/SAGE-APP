"""
SAGE API package.

This module intentionally avoids importing the FastAPI application at import
time so route modules can be imported in isolation by tests and scripts.
"""

from typing import Any

__all__ = ["app", "run"]


def __getattr__(name: str) -> Any:
    """Lazily expose the FastAPI app entrypoints."""
    if name in {"app", "run"}:
        from .main import app, run

        return {"app": app, "run": run}[name]
    raise AttributeError(name)
