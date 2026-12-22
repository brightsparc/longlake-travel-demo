from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import health
from app.travelagent.service import TravelServices
from app.travelagent.settings import TravelSettings, get_travel_settings


def create_app(travel_settings: TravelSettings | None = None) -> FastAPI:
    settings = get_settings()
    travel = TravelServices(travel_settings or get_travel_settings())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Open shared resources (database pools, HTTP clients) here; close them after yield.
        async with travel.lifespan():
            yield

    app = FastAPI(
        title=settings.name,
        version=settings.version,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
    )
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.include_router(health.router)
    travel.mount(app)
    return app


app = create_app()
