"""Checks AGENT_SERVICE_TOKEN, which only the agent host has."""

import secrets

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.travelagent.settings import TravelSettings


def is_service(settings: TravelSettings, authorization: str | None) -> bool:
    """False for everyone when no token is configured, so an unset token never opens the API."""
    token = settings.agent_service_token
    return token is not None and secrets.compare_digest(
        (authorization or "").encode(), f"Bearer {token.get_secret_value()}".encode()
    )


class ServiceOnly:
    """An ASGI app that only the agent host may call."""

    def __init__(self, app: ASGIApp, settings: TravelSettings) -> None:
        self._app = app
        self._settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if is_service(self._settings, Headers(scope=scope).get("authorization")):
            await self._app(scope, receive, send)
        else:
            response = JSONResponse({"detail": "A valid service token is required"}, 401)
            await response(scope, receive, send)
