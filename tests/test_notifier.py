"""The outbox: a booking's confirmation email is sent, and retried if the mail server is down."""

from typing import Any

import pytest

from app.travelagent import mail, notifier
from app.travelagent.settings import TravelSettings
from app.travelagent.store import Database


def queue(database: Database) -> None:
    with database.connection() as connection:
        connection.execute("DELETE FROM outbox")
        connection.execute(
            "INSERT INTO outbox (user_id, channel, subject, body) "
            "SELECT id, 'email', 'Booked', 'details' FROM users WHERE email = 'sam@acme.example'"
        )


def status(database: Database) -> tuple[str, int]:
    with database.connection() as connection:
        row = connection.execute("SELECT status, attempts FROM outbox").fetchone()
    assert row
    return row["status"], row["attempts"]


def test_sends_once(
    monkeypatch: pytest.MonkeyPatch, travel_settings: TravelSettings, database: Database
) -> None:
    sent: list[tuple[Any, ...]] = []
    monkeypatch.setattr(mail, "send", lambda *args: sent.append(args))
    queue(database)
    assert notifier.send_due(travel_settings, database) == 1
    assert notifier.send_due(travel_settings, database) == 0
    assert [(to, subject) for _, to, subject, _ in sent] == [("sam@acme.example", "Booked")]
    assert status(database) == ("sent", 1)


def test_retries_later(
    monkeypatch: pytest.MonkeyPatch, travel_settings: TravelSettings, database: Database
) -> None:
    def down(*_: Any) -> None:
        raise ConnectionRefusedError

    monkeypatch.setattr(mail, "send", down)
    queue(database)
    assert notifier.send_due(travel_settings, database) == 0
    assert status(database) == ("pending", 1)
    assert notifier.send_due(travel_settings, database) == 0  # not due again for a minute
