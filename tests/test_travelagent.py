import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.travelagent.console import app as console_app
from app.travelagent.service import TravelServices
from app.travelagent.settings import TravelSettings
from app.travelagent.store import Database, seed
from tests.conftest import SERVICE_TOKEN

MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Authorization": f"Bearer {SERVICE_TOKEN}",
}
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    },
}


@pytest.mark.parametrize("path", ["/v1/admin", "/airline/web"])
def test_indexes(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/airline/web/search"),
        ("PATCH", "/v1/admin/users/u_1"),
    ],
)
def test_designed_endpoints_answer_501(client: TestClient, method: str, path: str) -> None:
    assert client.request(method, path).status_code == 501


def test_whoami_needs_the_service_token(client: TestClient) -> None:
    def ask(headers: dict[str, str]) -> int:
        return client.post(
            "/internal/whoami", json={"channel": "cli", "thread": "t"}, headers=headers
        ).status_code

    assert ask({}) == 401
    assert ask({"Authorization": "Bearer wrong"}) == 401
    assert ask({"Authorization": f"Bearer {SERVICE_TOKEN}"}) == 200


def test_internal_is_closed_when_no_token_is_set(travel_settings: TravelSettings) -> None:
    settings = travel_settings.model_copy(update={"agent_service_token": None})
    with TestClient(create_app(settings)) as client:
        r = client.post(
            "/internal/whoami",
            json={"channel": "cli", "thread": "t"},
            headers={"Authorization": "Bearer None"},
        )
    assert r.status_code == 401


@pytest.mark.parametrize("path", ["/v1/mcp", "/v1/browserbase/mcp"])
def test_mcp_endpoints(client: TestClient, path: str) -> None:
    r = client.post(path, json=INITIALIZE, headers=MCP_HEADERS, follow_redirects=False)
    assert r.status_code == 200
    rebound = client.post(path, json=INITIALIZE, headers=MCP_HEADERS | {"Host": "evil.example"})
    assert rebound.status_code == 421


def test_travel_mcp_needs_the_service_token(client: TestClient) -> None:
    headers = MCP_HEADERS | {"Authorization": "Bearer wrong"}
    assert client.post("/v1/mcp", json=INITIALIZE, headers=headers).status_code == 401


@pytest.mark.anyio
@pytest.mark.parametrize("server_id", ["travel", "browser"])
async def test_mcp_tools_match_the_recipe(server_id: str, travel_settings: TravelSettings) -> None:
    services = TravelServices(travel_settings)
    server = services.travel_mcp if server_id == "travel" else services.browser_mcp
    package = json.loads(Path("recipes/travelagent/package.json").read_text())
    declared = {s["id"]: s["tools"]["include"] for s in package["pi"]["mcp"]["servers"]}
    served = {tool.name for tool in await server.list_tools()}
    if server_id == "browser":  # The recipe also lists the real Browserbase server's tools.
        assert served <= set(declared[server_id])
    else:
        assert served == set(declared[server_id])


def test_seeding_again_keeps_changes_to_people(database: Database) -> None:
    with database.connection() as connection:
        connection.execute("UPDATE users SET level = 7 WHERE email = 'sam@acme.example'")
        seed(connection)
        sam = connection.execute(
            "SELECT level FROM users WHERE email = 'sam@acme.example'"
        ).fetchone()
        flights = connection.execute("SELECT count(*) AS n FROM flights").fetchone()
        connection.rollback()
    assert sam == {"level": 7}
    assert flights == {"n": 39}


def test_console() -> None:
    with TestClient(console_app) as client:
        assert "Approvals console" in client.get("/").text
        assert client.get("/health").json() == {"status": "ok"}
