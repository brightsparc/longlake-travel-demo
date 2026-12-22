"""What the traveller is told when something changes for them (spec §6).

Each notice goes to the outbox twice: an email (sent by notifier.py) and a chat message, which
the chat server collects and hands to the agent as a new turn. The chat message is written for
the agent: it says what happened and which skill to follow.
"""

import datetime as dt
from typing import Any
from uuid import UUID

from psycopg import Connection

from app.travelagent.store import query


def tell(connection: Connection[Any], user_id: UUID, subject: str, email: str, chat: str) -> None:
    for channel, body in (("email", email), ("chat", f"[Longlake] {chat}")):
        connection.execute(
            query("outbox/insert"),
            {"user_id": user_id, "channel": channel, "subject": subject, "body": body},
        )


def flight_changed(
    connection: Connection[Any], flight_id: str, day: dt.date, delay_minutes: int | None
) -> int | None:
    """Record a delay (or, with no minutes, a cancellation) and tell everyone booked on it.
    The same change twice in a row is ignored: returns None, and no one is told again."""
    latest = connection.execute(
        query("flight_events/select_latest"), {"flight_id": flight_id, "departs_on": day}
    ).fetchone()
    if latest and latest["delay_minutes"] == delay_minutes:
        return None
    connection.execute(
        query("flight_events/insert"),
        {"flight_id": flight_id, "departs_on": day, "delay_minutes": delay_minutes},
    )
    booked = connection.execute(
        query("bookings/select_on_flight"), {"flight_id": flight_id, "departs_on": day}
    ).fetchall()
    for row in booked:
        leg = f"{row['flight']} {row['origin']} to {row['destination']} on {day:%a %d %b}"
        if delay_minutes is None:
            tell(
                connection,
                row["user_id"],
                f"Cancelled: {leg}",
                f"The airline cancelled {leg} (booking {row['pnr']}).\n\n"
                "Ask the travel agent to rebook you: it will offer the closest flights.",
                f"The airline cancelled {leg}, booking {row['id']} ({row['pnr']}). Tell the "
                "traveller and offer replacements, as the disruptions skill says.",
            )
        else:
            departs = dt.datetime.combine(day, row["depart_local"]) + dt.timedelta(
                minutes=delay_minutes
            )
            tell(
                connection,
                row["user_id"],
                f"Delayed: {leg}",
                f"{leg} is delayed {delay_minutes} minutes, and now departs at "
                f"{departs:%H:%M} ({row['origin']} time). Your booking ({row['pnr']}) stands.",
                f"{leg} is delayed {delay_minutes} minutes, now departing {departs:%H:%M} local, "
                f"booking {row['id']} ({row['pnr']}). Tell the traveller, as the disruptions "
                "skill says.",
            )
    return len(booked)


def approval_decided(
    connection: Connection[Any], approval: dict[str, Any], status: str, note: str | None
) -> None:
    """Tell the traveller their manager decided. Profile approvals have no flight to mention."""
    if approval["quote_id"] is None:
        return
    leg = connection.execute(
        query("quotes/select_leg"), {"quote_id": approval["quote_id"]}
    ).fetchone()
    assert leg
    flight = (
        f"{leg['flight']} {leg['origin']} to {leg['destination']} on {leg['departs_on']:%a %d %b}"
    )
    said = f' They said: "{note}"' if note else ""
    if status == "approved":
        next_step = "Book it now, as the approvals skill says, and confirm it to the traveller."
    else:
        next_step = "Tell the traveller, and offer the cheapest option in policy instead."
    tell(
        connection,
        approval["user_id"],
        f"{status.capitalize()}: {flight}",
        f"{approval['approver']} {status} your booking of {flight}.{said}\n\n"
        + (
            "The travel agent books it as soon as your chat is open."
            if status == "approved"
            else "Ask the travel agent for another option."
        ),
        f"{approval['approver']} {status} the booking of {flight}, approval {approval['id']}."
        f"{said} {next_step}",
    )
