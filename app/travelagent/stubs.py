"""Placeholders for endpoints that are designed (docs/design/travel-mcp.md) but not built."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel


class ServiceIndex(BaseModel):
    service: str
    status: str = "skeleton"


def _not_implemented() -> None:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Not implemented yet")


def add_stub(router: APIRouter, method: str, path: str, summary: str) -> None:
    """Register `path` so it is routed and documented, and answers 501."""
    router.add_api_route(
        path,
        _not_implemented,
        methods=[method],
        summary=summary,
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        name=summary,
    )
