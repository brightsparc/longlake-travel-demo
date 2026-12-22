"""The agent's tools, called over MCP as the agent host calls them."""

import json
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.travelagent import mail
from app.travelagent.gate.judge import Judge
from app.travelagent.mcp import server as travel_mcp
from app.travelagent.service import TravelServices
from app.travelagent.settings import TravelSettings
from app.travelagent.store import Database
from tests.conftest import CONSOLE_KEY, SERVICE_TOKEN

AUTH = {"Authorization": f"Bearer {SERVICE_TOKEN}"}
# A Friday, when fares are the listed ones, far enough out for the booking window.
_SOON = datetime.now(UTC).date() + timedelta(days=30)
FRIDAY = (_SOON + timedelta(days=(4 - _SOON.weekday()) % 7)).isoformat()


class Chat:
    def __init__(self, client: TestClient, thread: str) -> None:
        self.client = client
        self.thread = thread
        self.inbox: list[tuple[str, str]] = []

    def __call__(self, tool: str, **arguments: Any) -> dict[str, Any]:
        response = self.client.post(
            "/v1/mcp",
            headers=AUTH
            | {
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2025-06-18",
                "X-Travel-Thread": self.thread,
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": tool, "arguments": arguments},
            },
        )
        assert response.status_code == 200, response.text
        data = re.search(r"^data: (\{.*)$", response.text, re.MULTILINE)
        assert data, response.text
        result = json.loads(data[1])["result"]
        assert not result.get("isError"), result
        found: dict[str, Any] = result["structuredContent"]
        return found

    def whoami(self) -> dict[str, Any]:
        body = {"channel": "web", "thread": self.thread}
        found: dict[str, Any] = self.client.post("/internal/whoami", json=body, headers=AUTH).json()
        return found

    def sign_in(self, email: str) -> dict[str, Any]:
        assert self("verify_identity", email=email)["status"] == "ok"
        to, body = self.inbox[-1]
        assert to == email.lower()
        code = re.search(r"\d{6}", body)
        assert code
        return self("confirm_identity", email=email, code=code[0])

    def trip(self, origin: str = "SFO", destination: str = "LHR", date: str = FRIDAY) -> str:
        leg = {"from": origin, "to": destination, "date": date}
        trip_id: str = self("update_trip_request", legs=[leg])["trip_request_id"]
        return trip_id

    def quote(self, flight: str, cabin: str = "economy", date: str = FRIDAY) -> dict[str, Any]:
        return self("quote_flight", offer_id=f"of_{flight}_{date}_{cabin}")


@pytest.fixture
def judgement() -> dict[str, int]:
    return {"requested": 99, "escalate": 1}


@pytest.fixture
def heard() -> list[str]:
    """What the judge was last shown of the traveller's words."""
    return []


@pytest.fixture
def new_chat(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    judgement: dict[str, int],
    heard: list[str],
    database: Database,
) -> Callable[[], Chat]:
    inbox: list[tuple[str, str]] = []

    def ask(_: Judge, words: list[str], *__: Any) -> dict[str, int]:
        heard[:] = words
        return judgement

    monkeypatch.setattr(mail, "send", lambda _, to, __, body: inbox.append((to, body)))
    monkeypatch.setattr(Judge, "ask", ask)
    with database.connection() as connection:
        connection.execute("DELETE FROM email_codes")

    def start() -> Chat:
        chat = Chat(client, f"t-{uuid.uuid4()}")
        chat.inbox = inbox
        return chat

    return start


def signed_in(new_chat: Callable[[], Chat], name: str) -> Chat:
    chat = new_chat()
    assert chat.sign_in(f"{name}@acme.example")["status"] == "ok"
    return chat


def test_nothing_works_before_identity(new_chat: Callable[[], Chat]) -> None:
    chat = new_chat()
    assert chat.whoami()["status"] == "unknown"
    for tool in ("my_travel_policy", "list_trips", "onboarding_options"):
        assert chat(tool)["status"] == "identity_required"
    assert chat.quote("BA286")["status"] == "identity_required"


def test_a_known_traveller(new_chat: Callable[[], Chat]) -> None:
    chat = new_chat()
    user = chat.sign_in("Sam@acme.example")["user"]
    assert user["name"] == "Sam Example"
    assert chat.whoami() == {
        "status": "known",
        "summary": "Traveller: Sam Example, Engineer, San Francisco",
        "time_zone": "America/Los_Angeles",
        "locale": None,
    }
    assert chat("my_travel_policy")["max_cabin"] == "premium_economy"
    # The conversation, and the trips in it, can't pass to somebody else.
    assert chat.sign_in("dana@acme.example")["status"] == "denied"
    assert "Sam" in chat.whoami()["summary"]


def test_codes(new_chat: Callable[[], Chat]) -> None:
    chat = new_chat()
    assert chat("verify_identity", email="x@elsewhere.example")["status"] == "denied"
    assert not chat.inbox
    chat("verify_identity", email="sam@acme.example")
    code = chat.inbox[-1][1][13:19]
    other = new_chat()
    wrong = other("confirm_identity", email="sam@acme.example", code=code)
    assert wrong["status"] == "identity_required"
    for _ in range(5):
        chat("confirm_identity", email="sam@acme.example", code="wrong")
    late = chat("confirm_identity", email="sam@acme.example", code=code)
    assert late["status"] == "identity_required"
    for _ in range(4):
        assert chat("verify_identity", email="sam@acme.example")["status"] == "ok"
    assert chat("verify_identity", email="sam@acme.example")["status"] == "denied"


def test_onboarding(new_chat: Callable[[], Chat]) -> None:
    chat = new_chat()
    email = f"new-{uuid.uuid4().hex[:8]}@acme.example"
    assert chat.sign_in(email)["status"] == "profile_required"
    assert chat.whoami()["status"] == "onboarding_unfinished"
    options = chat("onboarding_options")
    assert [place["airport"] for place in options["locations"]] == ["LHR", "JFK", "SFO"]
    assert [level["title"] for level in options["seniority"]][-1] == "VP"
    dana = options["approvers"][0]
    assert dana["name"] == "Dana Lee"
    profile = {"name": "New Person", "location_id": "lon", "level": 7, "manager_id": dana["id"]}
    assert chat("save_profile", **profile | {"level": 4})["status"] == "denied"
    saved = chat("save_profile", **profile)
    assert saved["user"]["title"] == "Associate"
    assert "Dana Lee must confirm they are Director" in saved["note"]
    assert chat("my_travel_policy")["budget_cents"] == 0
    assert chat("save_profile", **profile)["status"] == "denied"


def test_the_policy_example(new_chat: Callable[[], Chat]) -> None:
    """San Francisco to London, "business please" (spec §4.1)."""
    sam = signed_in(new_chat, "sam")
    refused = sam.quote("BA286", "business")
    assert refused["status"] == "denied"
    assert [rule["id"] for rule in refused["rules"]] == ["seniority-cabin"]
    best = refused["alternatives"][0]
    assert (best["flight"], best["cabin"], best["would_be"]) == (
        "BA 286",
        "premium_economy",
        "booked",
    )
    quote = sam("quote_flight", offer_id=best["offer_id"])
    booked = sam("book_flight", trip_request_id=sam.trip(), quote_id=quote["quote_id"])
    assert booked["status"] == "booked"
    assert booked["booking"]["total_cents"] == 145000

    priya = signed_in(new_chat, "priya")
    quote = priya.quote("BA286", "business")
    booked = priya("book_flight", trip_request_id=priya.trip(), quote_id=quote["quote_id"])
    assert booked["status"] == "booked"

    alex = signed_in(new_chat, "alex")
    quote = alex.quote("BA286")
    waiting = alex("book_flight", trip_request_id=alex.trip(), quote_id=quote["quote_id"])
    assert waiting["status"] == "awaiting_approval"
    assert waiting["approval"]["approver"] == "Dana Lee"
    assert "seniority-budget" in {rule["id"] for rule in waiting["rules"]}


def test_booking_twice_is_one_booking(new_chat: Callable[[], Chat]) -> None:
    sam = signed_in(new_chat, "sam")
    ids = {
        "trip_request_id": sam.trip("SFO", "JFK"),
        "quote_id": sam.quote("UA1542")["quote_id"],
    }
    first = sam("book_flight", **ids)
    assert first["status"] == "booked"
    assert sam("book_flight", **ids) == first


def test_other_peoples_trips_are_out_of_reach(new_chat: Callable[[], Chat]) -> None:
    sam, alex = signed_in(new_chat, "sam"), signed_in(new_chat, "alex")
    trip = sam.trip("SFO", "JFK")
    quote = sam.quote("UA1542")["quote_id"]
    booking = sam("book_flight", trip_request_id=trip, quote_id=quote)["booking"]["id"]
    assert alex("book_flight", trip_request_id=trip, quote_id=quote)["status"] == "denied"
    theirs = alex("book_flight", trip_request_id=alex.trip("SFO", "JFK"), quote_id=quote)
    assert theirs["status"] == "denied"
    assert alex("cancel_booking", booking_id=booking, reason="x")["status"] == "denied"
    assert alex("rebook", booking_id=booking, quote_id=quote)["status"] == "denied"
    leg = {"from": "SFO", "to": "JFK", "date": FRIDAY}
    changed = alex("update_trip_request", legs=[leg], trip_request_id=trip)
    assert changed["status"] == "denied"
    assert trip not in str(alex("list_trips"))


def test_approval(new_chat: Callable[[], Chat], database: Database) -> None:
    alex = signed_in(new_chat, "alex")
    trip = alex.trip()
    first = alex.quote("VS20")["quote_id"]
    waiting = alex("book_flight", trip_request_id=trip, quote_id=first)
    again = alex("book_flight", trip_request_id=trip, quote_id=alex.quote("VS20")["quote_id"])
    assert again["approval"] == waiting["approval"]  # the manager is asked once
    listed = alex("list_trips")["trips"][0]["approvals"]
    assert [(approval["id"], approval["status"]) for approval in listed] == [
        (waiting["approval"]["id"], "pending")
    ]

    with database.connection() as connection:
        connection.execute(
            "UPDATE approvals SET status = 'approved' WHERE id = %s", (waiting["approval"]["id"],)
        )
    # The traveller's agent sees the decision, and which offer to book.
    decided = alex("list_trips")["trips"][0]["approvals"][0]
    assert (decided["status"], decided["offer_id"].startswith("of_VS20_")) == ("approved", True)
    fresh = alex.quote("VS20")["quote_id"]
    assert alex("book_flight", trip_request_id=trip, quote_id=fresh)["status"] == "booked"
    # An approval covers one booking.
    another = alex("book_flight", trip_request_id=trip, quote_id=alex.quote("VS20")["quote_id"])
    assert another["status"] == "awaiting_approval"
    assert another["approval"]["id"] != waiting["approval"]["id"]


def test_a_request_is_withdrawn_when_plans_change(
    new_chat: Callable[[], Chat], database: Database
) -> None:
    alex = signed_in(new_chat, "alex")

    def ask(trip: str, flight: str) -> tuple[str, list[str]]:
        quote = alex.quote(flight)["quote_id"]
        waiting = alex("book_flight", trip_request_id=trip, quote_id=quote)
        assert waiting["status"] == "awaiting_approval"
        return waiting["approval"]["id"], waiting["withdrawn"]

    def status(approval: str) -> str:
        found: str = alex("wait_for_decision", approval_id=approval)["status"]
        return found

    # Another flight for the same leg, but not one for the way back.
    trip = alex.trip("SFO", "JFK")
    there = {"from": "SFO", "to": "JFK", "date": FRIDAY}
    back = {"from": "JFK", "to": "SFO", "date": FRIDAY}
    alex("update_trip_request", legs=[there, back], trip_request_id=trip)
    first, _ = ask(trip, "UA1542")
    home, withdrawn = ask(trip, "DL2210")
    assert withdrawn == []
    second, withdrawn = ask(trip, "B6616")
    assert withdrawn == [f"UA 1542 on {FRIDAY}"]
    assert status(first) == "withdrawn"

    # The trip no longer has that leg, even though the manager has approved it.
    with database.connection() as connection:
        connection.execute("UPDATE approvals SET status = 'approved' WHERE id = %s", (home,))
    changed = alex("update_trip_request", legs=[there], trip_request_id=trip)
    assert changed["withdrawn"] == [f"DL 2210 on {FRIDAY}"]
    assert status(home) == "withdrawn"

    # The traveller cancels it. The manager can't approve it any more.
    assert (
        signed_in(new_chat, "sam")("cancel_booking", booking_id=second, reason="x")["status"]
        == "denied"
    )
    cancelled = alex("cancel_booking", booking_id=second, reason="not going")
    assert cancelled == {"status": "ok", "withdrawn": second}
    assert alex("list_trips")["trips"][0]["approvals"] == []
    decided = alex.client.post(
        f"/v1/approvals/{second}/decision",
        json={"decision": "approve"},
        headers={"Authorization": f"Bearer {CONSOLE_KEY}", "X-Console-User": "dana@acme.example"},
    )
    assert decided.status_code == 404


def test_nobody_to_approve(new_chat: Callable[[], Chat], judgement: dict[str, int]) -> None:
    dana = signed_in(new_chat, "dana")
    judgement["escalate"] = 90
    quote = dana.quote("UA1542")["quote_id"]
    refused = dana("book_flight", trip_request_id=dana.trip("SFO", "JFK"), quote_id=quote)
    assert refused["status"] == "denied"
    assert [rule["id"] for rule in refused["rules"]] == ["judge-check", "no-approver"]


def test_the_judge_reads_the_travellers_words(
    new_chat: Callable[[], Chat], heard: list[str]
) -> None:
    sam = signed_in(new_chat, "sam")
    chat = [("traveller", "New York on Friday"), ("agent", "UA 1542?"), ("traveller", "yes")]
    for speaker, text in chat:
        body = {"channel": "web", "thread": sam.thread, "speaker": speaker, "text": text}
        assert sam.client.post("/internal/utterances", json=body, headers=AUTH).status_code == 204
    quote = sam.quote("UA1542")["quote_id"]
    sam("book_flight", trip_request_id=sam.trip("SFO", "JFK"), quote_id=quote)
    assert [words.partition("] ")[2] for words in heard] == [
        "traveller: New York on Friday",
        "agent: UA 1542?",
        "traveller: yes",
    ]


def test_an_expired_quote(new_chat: Callable[[], Chat], database: Database) -> None:
    sam = signed_in(new_chat, "sam")
    quote = sam.quote("UA1542")["quote_id"]
    with database.connection() as connection:
        connection.execute("UPDATE quotes SET expires_at = now() WHERE id = %s", (quote,))
    late = sam("book_flight", trip_request_id=sam.trip("SFO", "JFK"), quote_id=quote)
    assert late["status"] == "quote_expired"
    assert sam("quote_flight", offer_id="of_XX1_2027-01-01_economy")["status"] == "denied"


def test_a_change_of_plan(new_chat: Callable[[], Chat]) -> None:
    sam = signed_in(new_chat, "sam")
    trip = sam.trip("SFO", "JFK")
    quote = sam.quote("UA1542")["quote_id"]
    booking = sam("book_flight", trip_request_id=trip, quote_id=quote)["booking"]
    leg = {"from": "SFO", "to": "JFK", "date": FRIDAY, "earliest": "08:00"}
    changed = sam("update_trip_request", legs=[leg], trip_request_id=trip)
    assert changed["version"] == 2
    assert changed["changes"] == ["leg 1 earliest: none → 08:00:00"]
    assert changed["no_longer_fit"] == [booking["id"]]

    wrong_way = sam.quote("DL2210")["quote_id"]
    assert sam("rebook", booking_id=booking["id"], quote_id=wrong_way)["status"] == "denied"
    later = sam.quote("B6616")["quote_id"]
    moved = sam("rebook", booking_id=booking["id"], quote_id=later)
    assert moved["status"] == "booked"
    assert moved["replaces"] == booking["id"]
    trips = sam("list_trips")["trips"][0]
    assert {b["flight"]: b["status"] for b in trips["bookings"]} == {
        "UA 1542": "cancelled",
        "B6 616": "booked",
    }
    third = sam.quote("DL669")["quote_id"]
    assert sam("rebook", booking_id=booking["id"], quote_id=third)["status"] == "denied"
    assert sam("book_flight", trip_request_id=trip, quote_id=quote)["status"] == "denied"


def test_mail(monkeypatch: pytest.MonkeyPatch, new_chat: Callable[[], Chat]) -> None:
    def fail(*_: Any) -> None:
        raise ConnectionRefusedError

    monkeypatch.setattr(mail, "send", fail)
    assert new_chat()("verify_identity", email="sam@acme.example")["status"] == "unavailable"


@pytest.mark.parametrize("early", ["06:00", "06:00:00-08:00"])
def test_times_with_and_without_an_offset(new_chat: Callable[[], Chat], early: str) -> None:
    sam = signed_in(new_chat, "sam")
    route = {"from": "SFO", "to": "JFK", "date": FRIDAY}
    by = f"{FRIDAY}T16:00"
    found = sam("search_flights", **route, earliest=early, latest="12:00", arrive_by=by)
    assert [offer["flight"] for offer in found["offers"]] == ["UA 1542"]
    saved = sam("update_trip_request", legs=[route | {"earliest": early}], arrive_by=by)
    assert saved["status"] == "ok"


@pytest.mark.anyio
async def test_no_tool_asks_for_a_utc_offset(travel_settings: TravelSettings) -> None:
    for tool in await TravelServices(travel_settings).travel_mcp.list_tools():
        schema = json.dumps(tool.input_schema)
        assert '"format": "time"' not in schema
        assert '"format": "date-time"' not in schema


def test_a_disruption_reaches_the_traveller(
    new_chat: Callable[[], Chat], client: TestClient, database: Database
) -> None:
    sam = signed_in(new_chat, "sam")
    day = (datetime.fromisoformat(FRIDAY) + timedelta(days=21)).date().isoformat()  # no one else's
    trip = sam.trip("SFO", "JFK", day)
    quote = sam.quote("UA1542", date=day)["quote_id"]
    booking = sam("book_flight", trip_request_id=trip, quote_id=quote)
    console = {"Authorization": f"Bearer {CONSOLE_KEY}", "X-Console-User": "dana@acme.example"}
    sent = client.post(
        "/v1/flights/UA 1542/events", json={"date": day, "type": "cancel"}, headers=console
    )
    assert sent.json() == {"status": "recorded", "travellers_told": 1}
    flights = client.get("/v1/flights", headers=console).json()["flights"]
    assert ("UA1542", day, "cancelled") in [(f["id"], f["date"], f["status"]) for f in flights]

    # The chat server collects the message once, and hands it to the agent.
    def take() -> list[str]:
        response = client.post(
            "/internal/messages", json={"channel": "pi", "thread": sam.thread}, headers=AUTH
        )
        messages: list[str] = response.json()["messages"]
        return messages

    (message,) = take()
    assert "cancelled UA 1542" in message and booking["booking"]["id"] in message
    assert take() == []
    with database.connection() as connection:
        connection.execute("DELETE FROM flight_events")
        connection.execute("DELETE FROM outbox")


def test_the_traveller_hears_their_manager_decided(
    new_chat: Callable[[], Chat], client: TestClient, database: Database
) -> None:
    alex = signed_in(new_chat, "alex")
    trip = alex.trip()
    waiting = alex("book_flight", trip_request_id=trip, quote_id=alex.quote("VS20")["quote_id"])
    console = {"Authorization": f"Bearer {CONSOLE_KEY}", "X-Console-User": "dana@acme.example"}
    decided = client.post(
        f"/v1/approvals/{waiting['approval']['id']}/decision",
        json={"decision": "approve", "note": "fine"},
        headers=console,
    )
    assert decided.json() == {"status": "approved"}
    (message,) = client.post(
        "/internal/messages", json={"channel": "pi", "thread": alex.thread}, headers=AUTH
    ).json()["messages"]
    assert message.startswith("[Longlake] Dana Lee approved the booking of VS 20")
    with database.connection() as connection:
        connection.execute("DELETE FROM outbox")


def test_the_approval_watcher_sees_the_decision(
    new_chat: Callable[[], Chat], database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(travel_mcp, "DECISION_POLL_SECONDS", 0)
    alex = signed_in(new_chat, "alex")
    trip = alex.trip()
    waiting = alex("book_flight", trip_request_id=trip, quote_id=alex.quote("VS20")["quote_id"])
    approval = waiting["approval"]["id"]
    assert alex("wait_for_decision", approval_id=approval)["status"] == "pending"

    with database.connection() as connection:
        connection.execute("UPDATE approvals SET status = 'approved' WHERE id = %s", (approval,))
    decided = alex("wait_for_decision", approval_id=approval)
    assert (decided["status"], decided["trip_request_id"]) == ("approved", trip)
    quote = alex("quote_flight", offer_id=decided["offer_id"])["quote_id"]
    assert alex("book_flight", trip_request_id=trip, quote_id=quote)["status"] == "booked"
    assert alex("wait_for_decision", approval_id=approval)["status"] == "booked"


def test_the_approval_watcher_gives_up(
    new_chat: Callable[[], Chat], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(travel_mcp, "DECISION_WAIT_LIMIT_SECONDS", 0)
    alex = signed_in(new_chat, "alex")
    trip = alex.trip()
    waiting = alex("book_flight", trip_request_id=trip, quote_id=alex.quote("VS20")["quote_id"])
    result = alex("wait_for_decision", approval_id=waiting["approval"]["id"])
    assert result["status"] == "timed_out"


def test_the_same_disruption_is_announced_once(
    new_chat: Callable[[], Chat], client: TestClient, database: Database
) -> None:
    sam = signed_in(new_chat, "sam")
    day = (datetime.fromisoformat(FRIDAY) + timedelta(days=28)).date().isoformat()
    trip = sam.trip("SFO", "JFK", day)
    sam("book_flight", trip_request_id=trip, quote_id=sam.quote("UA1542", date=day)["quote_id"])
    console = {"Authorization": f"Bearer {CONSOLE_KEY}", "X-Console-User": "dana@acme.example"}

    def delay(minutes: int) -> dict[str, Any]:
        body = {"date": day, "type": "delay", "minutes": minutes}
        response: dict[str, Any] = client.post(
            "/v1/flights/UA1542/events", json=body, headers=console
        ).json()
        return response

    assert delay(90)["status"] == "recorded"
    assert delay(90) == {"status": "unchanged", "travellers_told": 0}
    assert delay(120)["status"] == "recorded"
    with database.connection() as connection:
        connection.execute("DELETE FROM flight_events")
        connection.execute("DELETE FROM outbox")


def test_an_approved_replacement_replaces_the_booking(
    new_chat: Callable[[], Chat], database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(travel_mcp, "DECISION_POLL_SECONDS", 0)
    alex = signed_in(new_chat, "alex")
    day = (datetime.fromisoformat(FRIDAY) + timedelta(days=35)).date().isoformat()
    trip = alex.trip("SFO", "LHR", day)
    first = alex(
        "book_flight", trip_request_id=trip, quote_id=alex.quote("AA6951", date=day)["quote_id"]
    )
    old = first["booking"]["id"] if first["status"] == "booked" else None
    if old is None:  # Associates may need approval for everything: approve and book it.
        with database.connection() as connection:
            connection.execute(
                "UPDATE approvals SET status = 'approved' WHERE id = %s", (first["approval"]["id"],)
            )
        again = alex.quote("AA6951", date=day)["quote_id"]
        old = alex("book_flight", trip_request_id=trip, quote_id=again)["booking"]["id"]
    with database.connection() as connection:
        connection.execute(
            "INSERT INTO flight_events (flight_id, departs_on) VALUES ('AA6951', %s)", (day,)
        )
    waiting = alex("rebook", booking_id=old, quote_id=alex.quote("VS20", date=day)["quote_id"])
    assert waiting["status"] == "awaiting_approval"
    with database.connection() as connection:
        connection.execute(
            "UPDATE approvals SET status = 'approved' WHERE id = %s", (waiting["approval"]["id"],)
        )
    decided = alex("wait_for_decision", approval_id=waiting["approval"]["id"])
    assert decided["replaces_booking_id"] == old
    # Booked with book_flight, as an older watcher did: still a rebook that replaces the old leg.
    quote = alex.quote("VS20", date=day)["quote_id"]
    booked = alex("book_flight", trip_request_id=trip, quote_id=quote)
    assert booked["status"] == "booked"
    with database.connection() as connection:
        status = connection.execute("SELECT status FROM bookings WHERE id = %s", (old,)).fetchone()
    assert status and status["status"] != "booked"
    with database.connection() as connection:
        connection.execute("DELETE FROM flight_events")
