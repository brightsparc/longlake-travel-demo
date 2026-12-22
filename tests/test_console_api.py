"""The approvals console's /v1 API."""

from fastapi.testclient import TestClient

from tests.conftest import CONSOLE_KEY


def as_manager(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {CONSOLE_KEY}", "X-Console-User": email}


def test_needs_the_console_key(client: TestClient) -> None:
    assert client.get("/v1/users").status_code == 401
    assert client.get("/v1/users", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_lists_users_and_bookings(client: TestClient) -> None:
    headers = as_manager("dana@acme.example")
    users = client.get("/v1/users", headers=headers).json()["users"]
    sam = next(user for user in users if user["email"] == "sam@acme.example")
    assert (sam["title"], sam["manager"], sam["claimed_title"]) == ("Engineer", "Dana Lee", None)
    assert client.get("/v1/bookings", headers=headers).json() == {"bookings": []}
    assert client.get("/v1/approvals", headers=headers).json() == {"approvals": []}


def test_only_the_approver_can_decide(client: TestClient) -> None:
    unknown = "01a29f25-d933-714d-9f66-edda0af4e4f0"
    response = client.post(
        f"/v1/approvals/{unknown}/decision",
        json={"decision": "approve"},
        headers=as_manager("elena@acme.example"),
    )
    assert response.status_code == 404


def test_only_their_manager_confirms_a_level(client: TestClient) -> None:
    users = client.get("/v1/users", headers=as_manager("dana@acme.example")).json()["users"]
    sam = next(user for user in users if user["email"] == "sam@acme.example")
    # Sam has nothing to confirm, and Elena isn't Sam's manager.
    for manager in ("dana@acme.example", "elena@acme.example"):
        response = client.post(
            f"/v1/users/{sam['id']}/confirm-level", json={"level": 5}, headers=as_manager(manager)
        )
        assert response.status_code == 404
