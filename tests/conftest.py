import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.main import create_app
from app.travelagent import mail
from app.travelagent.settings import TravelSettings
from app.travelagent.store import Database, create_database, seed

SERVICE_TOKEN = "test-service-token"
CONSOLE_KEY = "test-console-key"
MIGRATIONS = sorted(Path("db/migrations").glob("*.sql"))


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """A new, migrated database for this test run, on the local server (`make db`)."""
    port = os.environ.get("POSTGRES_PORT") or "5432"
    server = f"postgres://travel:travel@localhost:{port}/postgres?sslmode=disable"
    name = f"travel_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(server, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            url = make_conninfo(server, dbname=name)
            with psycopg.connect(url) as connection:
                for file in MIGRATIONS:
                    connection.execute(file.read_text().split("-- migrate:down")[0].encode())
            yield url
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture
def database(database_url: str) -> Iterator[Database]:
    with create_database(database_url) as database:
        with database.connection() as connection:
            seed(connection)
        yield database


@pytest.fixture
def travel_settings(database_url: str) -> TravelSettings:
    return TravelSettings(
        database_url=database_url,
        agent_service_token=SERVICE_TOKEN,
        console_api_key=CONSOLE_KEY,
        mcp_allowed_hosts=["testserver"],
        judge_base_url="http://judge.invalid",
        openai_api_key=None,
        judge_api_key=None,
    )


@pytest.fixture(autouse=True)
def no_real_mail(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, str]]:
    """Tests never reach the real mail server: what would be sent is kept here."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(mail, "send", lambda _, to, subject, body: sent.append((to, subject, body)))
    return sent


@pytest.fixture
def client(travel_settings: TravelSettings) -> Iterator[TestClient]:
    with TestClient(create_app(travel_settings)) as c:
        yield c


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
