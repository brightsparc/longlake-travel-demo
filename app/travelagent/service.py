"""Mounts the travel agent's services on the FastAPI app."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import Route
from starlette.types import ASGIApp

from app.travelagent import notifier
from app.travelagent.airline import web as airline_web
from app.travelagent.approvals import router as approvals
from app.travelagent.browserbase.server import create_browser_mcp
from app.travelagent.gate import Gate
from app.travelagent.gate.judge import Judge
from app.travelagent.identity import admin as identity_admin
from app.travelagent.identity import internal
from app.travelagent.mcp.server import create_travel_mcp
from app.travelagent.settings import TravelSettings
from app.travelagent.store import create_database, seed
from app.travelagent.tokens import ServiceOnly


class TravelServices:
    def __init__(self, settings: TravelSettings) -> None:
        self.settings = settings
        self.database = create_database(settings.database_url.get_secret_value())
        self.travel_mcp = create_travel_mcp(
            settings, self.database, Gate(settings.recipe_dir), Judge(settings)
        )
        self.browser_mcp = create_browser_mcp(self.database)

    def mount(self, app: FastAPI) -> None:
        app.state.travel_settings = self.settings
        app.state.database = self.database
        app.router.routes.append(
            Route("/v1/mcp", ServiceOnly(self._mcp_app(self.travel_mcp, "/v1/mcp"), self.settings))
        )
        app.router.routes.append(
            Route("/v1/browserbase/mcp", self._mcp_app(self.browser_mcp, "/v1/browserbase/mcp"))
        )
        for module in (airline_web, approvals, identity_admin, internal):
            app.include_router(module.router)

    def _mcp_app(self, server: MCPServer, path: str) -> ASGIApp:
        # The travel MCP is stateless, so the agent's connection survives a backend restart. The
        # browser keeps a page open per session.
        return server.streamable_http_app(
            streamable_http_path=path,
            stateless_http=server is self.travel_mcp,
            transport_security=TransportSecuritySettings(
                allowed_hosts=self.settings.mcp_allowed_hosts
            ),
        )

    @asynccontextmanager
    async def lifespan(self) -> AsyncIterator[None]:
        with self.database:
            with self.database.connection() as connection:
                seed(connection)
            sending = asyncio.create_task(notifier.run(self.settings, self.database))
            try:
                async with (
                    self.travel_mcp.session_manager.run(),
                    self.browser_mcp.session_manager.run(),
                ):
                    yield
            finally:
                sending.cancel()
