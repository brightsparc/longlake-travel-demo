"""The approvals console's API: /v1, with CONSOLE_API_KEY (docs/design/travel-mcp.md).

The acting manager is X-Console-User (an email). A manager sees and decides only approvals
addressed to them, and confirms only their own reports' seniority.
"""

import datetime as dt
import secrets
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from psycopg.rows import DictRow
from pydantic import BaseModel, Field

from app.travelagent import notices
from app.travelagent.settings import TravelSettings
from app.travelagent.store import Database, query
from app.travelagent.stubs import add_stub


def require_console_key(request: Request) -> None:
    settings: TravelSettings = request.app.state.travel_settings
    key = settings.console_api_key
    given = request.headers.get("authorization") or ""
    if key is None or not secrets.compare_digest(
        given.encode(), f"Bearer {key.get_secret_value()}".encode()
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "A valid console key is required")


router = APIRouter(prefix="/v1", tags=["console"], dependencies=[Depends(require_console_key)])

type ConsoleUser = Annotated[str, Header(alias="x-console-user")]


def _database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def _depart(row: DictRow) -> str:
    """Departure in the origin airport's local time, with its offset."""
    local = dt.datetime.combine(row["departs_on"], row["depart_local"], ZoneInfo(row["time_zone"]))
    return local.isoformat()


def _leg(row: DictRow) -> dict[str, Any]:
    return {
        "id": str(row["id"]),
        "traveller": row["traveller"],
        "flight": row["flight"],
        "from": row["origin"],
        "to": row["destination"],
        "depart": _depart(row),
        "cabin": row["cabin"],
        "total_cents": row["total_cents"],
    }


@router.get("/approvals")
def list_approvals(
    request: Request,
    console_user: ConsoleUser,
    status_: Annotated[str, Query(alias="status")] = "pending",
) -> dict[str, Any]:
    with _database(request).connection() as connection:
        rows = connection.execute(
            query("approvals/select_for_approver"),
            {"approver_email": console_user.lower(), "status": status_},
        ).fetchall()
    return {
        "approvals": [
            {**_leg(row), "reasons": row["reasons"], "cheaper": None, "status": row["status"]}
            for row in rows
        ]
    }


class Decision(BaseModel):
    decision: Literal["approve", "deny"]
    note: str | None = None


@router.post("/approvals/{approval_id}/decision")
def decide(
    approval_id: UUID, body: Decision, request: Request, console_user: ConsoleUser
) -> dict[str, str]:
    decided = "approved" if body.decision == "approve" else "denied"
    with _database(request).connection() as connection:
        row = connection.execute(
            query("approvals/decide"),
            {
                "approval_id": approval_id,
                "status": decided,
                "note": body.note,
                "approver_email": console_user.lower(),
            },
        ).fetchone()
        if not row:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "No pending approval of yours has that id"
            )
        notices.approval_decided(connection, row, decided, body.note)
    return {"status": decided}


@router.get("/bookings")
def list_bookings(request: Request) -> dict[str, Any]:
    with _database(request).connection() as connection:
        rows = connection.execute(query("bookings/select_all")).fetchall()
    return {
        "bookings": [
            {
                **_leg(row),
                "pnr": row["pnr"],
                "status": row["status"],
                # For the console's Delay and Cancel flight buttons (POST /v1/flights/{id}/events).
                "flight_id": row["flight_id"],
                "date": row["departs_on"].isoformat(),
                "flight_status": "cancelled"
                if row["flight_cancelled"]
                else "delayed"
                if row["delay_minutes"]
                else "on time",
                "delay_minutes": row["delay_minutes"],
            }
            for row in rows
        ]
    }


@router.get("/users")
def list_users(request: Request) -> dict[str, Any]:
    with _database(request).connection() as connection:
        rows = connection.execute(query("users/select_all")).fetchall()
    return {"users": [{**row, "id": str(row["id"])} for row in rows]}


class ConfirmLevel(BaseModel):
    level: int


@router.post("/users/{user_id}/confirm-level")
def confirm_level(
    user_id: UUID, body: ConfirmLevel, request: Request, console_user: ConsoleUser
) -> dict[str, str]:
    with _database(request).connection() as connection:
        row = connection.execute(
            query("users/confirm_level"),
            {"user_id": user_id, "level": body.level, "manager_email": console_user.lower()},
        ).fetchone()
        if not row:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "No report of yours is waiting for that level"
            )
        connection.execute(query("approvals/approve_profile"), {"user_id": user_id})
    return {"status": "confirmed"}


# Next: these need the conversation-resume path and the disruption monitor (spec §6).
add_stub(router, "POST", "/bookings/{id}/cancel", "Cancel a booked leg")


@router.get("/flights")
def list_flights(request: Request) -> dict[str, Any]:
    """Each flight and day someone is booked on, and its status."""
    with _database(request).connection() as connection:
        rows = connection.execute(query("flights/select_booked")).fetchall()
    flights = []
    for row in rows:
        depart = dt.datetime.combine(
            row["departs_on"], row["depart_local"], ZoneInfo(row["origin_zone"])
        )
        arrive = depart + dt.timedelta(minutes=row["block_minutes"])
        flights.append(
            {
                "id": row["id"],
                "date": row["departs_on"].isoformat(),
                "flight": row["flight"],
                "from": row["origin"],
                "to": row["destination"],
                "depart": depart.isoformat(),
                "arrive": arrive.astimezone(ZoneInfo(row["destination_zone"])).isoformat(),
                "status": "cancelled"
                if row["flight_cancelled"]
                else "delayed"
                if row["delay_minutes"]
                else "scheduled",
                "delay_minutes": row["delay_minutes"],
                "bookings": row["bookings"],
            }
        )
    return {"flights": flights}


class FlightEvent(BaseModel):
    date: dt.date
    type: Literal["delay", "cancel"]
    minutes: int | None = Field(default=None, gt=0, le=24 * 60)


@router.post("/flights/{flight_id}/events")
def flight_event(flight_id: str, body: FlightEvent, request: Request) -> dict[str, Any]:
    """Demo: the airline delays or cancels a flight on a day. Everyone booked on it is told."""
    if body.type == "delay" and body.minutes is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A delay needs minutes")
    flight_id = flight_id.replace(" ", "").upper()
    with _database(request).connection() as connection:
        known = connection.execute(query("flights/select_id"), {"flight_id": flight_id}).fetchone()
        if not known:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"No flight {flight_id}")
        told = notices.flight_changed(
            connection, flight_id, body.date, body.minutes if body.type == "delay" else None
        )
    if told is None:
        return {"status": "unchanged", "travellers_told": 0}
    return {"status": "recorded", "travellers_told": told}
