"""The travel MCP: the agent's only way to search, book and change trips."""

import asyncio
import datetime as dt
import logging
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ToolAnnotations
from psycopg.rows import DictRow
from pydantic import Field

from app.travelagent import mail
from app.travelagent.airline.inventory import (
    Airport,
    Cabin,
    LocalDateTime,
    LocalTime,
    SearchRequest,
    search,
)
from app.travelagent.gate import Gate
from app.travelagent.gate.judge import Judge
from app.travelagent.identity import onboarding
from app.travelagent.settings import TravelSettings
from app.travelagent.store import Database, Rows
from app.travelagent.trips import Leg, TripRequest, Trips

logger = logging.getLogger(__name__)

Result = dict[str, Any]

READ_ONLY = ToolAnnotations(read_only_hint=True)

# The approval watcher (agents/approval-watcher.yaml) waits this long per call, and gives up
# once an approval is this old.
DECISION_POLL_SECONDS = 10
DECISION_WAIT_LIMIT_SECONDS = 5 * 60


def _thread(ctx: Context) -> str:
    """The conversation, which the agent host names. The agent can't choose it."""
    thread = (ctx.headers or {}).get("x-travel-thread")
    if not thread:
        raise ValueError("The X-Travel-Thread header is missing")
    return thread


def create_travel_mcp(
    settings: TravelSettings, database: Database, gate: Gate, judge: Judge
) -> MCPServer:
    server = MCPServer("travel")

    def as_traveller(ctx: Context, act: Callable[[Rows, DictRow], Result]) -> Result:
        with database.connection() as connection:
            user = onboarding.traveller(connection, _thread(ctx))
            if not user:
                return onboarding.not_known(connection, _thread(ctx))
            return act(connection, user)

    def trips(ctx: Context, act: Callable[[Trips], Result]) -> Result:
        return as_traveller(
            ctx, lambda connection, user: act(Trips(connection, gate, judge, _thread(ctx), user))
        )

    @server.tool()
    def verify_identity(ctx: Context, email: str) -> Result:
        """Email a six-digit code to the traveller's work address."""
        try:
            with database.connection() as connection:
                return onboarding.verify_identity(
                    connection,
                    _thread(ctx),
                    email,
                    lambda to, subject, body: mail.send(settings, to, subject, body),
                )
        except OSError as error:  # includes every SMTP error
            logger.warning("Could not send a code: %r", error)
            return {"status": "unavailable", "reason": "the email could not be sent"}

    @server.tool()
    def confirm_identity(ctx: Context, email: str, code: str) -> Result:
        """Check the emailed code and link this conversation to the traveller."""
        with database.connection() as connection:
            return onboarding.confirm_identity(connection, _thread(ctx), email, code)

    @server.tool(annotations=READ_ONLY)
    def onboarding_options(ctx: Context) -> Result:
        """The locations, seniority levels and approvers a new traveller chooses from."""
        with database.connection() as connection:
            return onboarding.onboarding_options(connection, _thread(ctx))

    @server.tool()
    def save_profile(
        ctx: Context, name: str, location_id: str, level: int, manager_id: str
    ) -> Result:
        """Save a new traveller's profile, with values from onboarding_options."""
        with database.connection() as connection:
            return onboarding.save_profile(
                connection, _thread(ctx), name, location_id, level, manager_id
            )

    @server.tool(annotations=READ_ONLY)
    def my_travel_policy(ctx: Context) -> Result:
        """The highest cabin and the budget the traveller may book without approval."""
        return trips(ctx, lambda t: t.policy())

    @server.tool()
    def update_trip_request(
        ctx: Context,
        legs: list[Leg],
        trip_request_id: Annotated[
            UUID | None, Field(description="The trip being changed. Leave out for a new trip")
        ] = None,
        arrive_by: Annotated[
            LocalDateTime | None,
            Field(description="Latest arrival of the first leg, in its destination's local time"),
        ] = None,
        notes: str | None = None,
    ) -> Result:
        """Save the whole trip as it is now wanted. Lists the booked legs that no longer fit."""
        request = TripRequest(legs=legs, arrive_by=arrive_by, notes=notes)
        return trips(ctx, lambda t: t.update_request(request, trip_request_id))

    @server.tool(annotations=READ_ONLY)
    def search_flights(
        ctx: Context,
        from_: Annotated[Airport, Field(alias="from")],
        to: Airport,
        date: dt.date,
        cabin: Cabin = "economy",
        earliest: Annotated[
            LocalTime | None, Field(description="Earliest departure, in the origin's local time")
        ] = None,
        latest: Annotated[
            LocalTime | None, Field(description="Latest departure, in the origin's local time")
        ] = None,
        arrive_by: Annotated[
            LocalDateTime | None,
            Field(description="Latest arrival, in the destination's time"),
        ] = None,
    ) -> Result:
        """Search bookable flights for one leg, cheapest first. Times are local to each airport."""
        request = SearchRequest(
            origin=from_,
            destination=to,
            date=date,
            cabin=cabin,
            earliest=earliest,
            latest=latest,
            arrive_by=arrive_by,
        )
        return as_traveller(
            ctx,
            lambda connection, _: {
                "status": "ok",
                **search(connection, request).model_dump(mode="json", by_alias=True),
            },
        )

    @server.tool()
    def quote_flight(ctx: Context, offer_id: str) -> Result:
        """Get a quote for an offer from search_flights. It can be booked for 15 minutes."""
        return trips(ctx, lambda t: t.quote(offer_id))

    @server.tool()
    def book_flight(ctx: Context, trip_request_id: UUID, quote_id: UUID) -> Result:
        """Book a quoted flight the traveller agreed to. May be sent to their manager instead."""
        return trips(ctx, lambda t: t.book(trip_request_id, quote_id))

    @server.tool()
    def rebook(ctx: Context, booking_id: UUID, quote_id: UUID) -> Result:
        """Replace a booked or cancelled leg. The old one is kept until the new one is booked."""
        return trips(ctx, lambda t: t.rebook(booking_id, quote_id))

    @server.tool()
    def cancel_booking(
        ctx: Context,
        booking_id: Annotated[
            UUID, Field(description="A booking's id, or the approval's if it's still waiting")
        ],
        reason: str,
    ) -> Result:
        """Cancel a booked leg, or withdraw one that is waiting for the manager."""
        return trips(ctx, lambda t: t.cancel(booking_id, reason))

    @server.tool(annotations=READ_ONLY)
    async def wait_for_decision(ctx: Context, approval_id: UUID) -> Result:
        """For the approval watcher: whether the manager has decided a booking approval. While it's
        pending, waits 10 seconds first. Says timed_out once the approval is 5 minutes old."""

        def check() -> Result:
            return trips(ctx, lambda t: t.decision(approval_id, DECISION_WAIT_LIMIT_SECONDS))

        result = await asyncio.to_thread(check)
        if result["status"] == "pending":
            await asyncio.sleep(DECISION_POLL_SECONDS)
            result = await asyncio.to_thread(check)
        return result

    @server.tool(annotations=READ_ONLY)
    def list_trips(ctx: Context) -> Result:
        """The traveller's trips, with their bookings, flight status and pending approvals."""
        return trips(ctx, lambda t: t.overview())

    return server
