"""Trips: requests, quotes and bookings. Every booking is made here, after the gate (spec §4)."""

import datetime as dt
import json
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from psycopg.rows import DictRow
from pydantic import BaseModel, ConfigDict, Field

from app.travelagent.airline.inventory import (
    CABINS,
    Airport,
    LocalDateTime,
    LocalTime,
    Offer,
    SearchRequest,
    as_offer,
    find_offer,
    fits,
    parse_offer_id,
    search,
)
from app.travelagent.gate import Gate, Rule
from app.travelagent.gate.judge import Judge
from app.travelagent.store import Rows, query

type Result = dict[str, Any]

QUOTE_LASTS = timedelta(minutes=15)
PNR_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CABIN_RULES = {"premium_economy": " (on flights of 6h or more)", "business": " (8h or more)"}


class Leg(BaseModel):
    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    origin: Airport = Field(alias="from")
    destination: Airport = Field(alias="to")
    date: dt.date
    earliest: LocalTime | None = Field(None, description="Earliest departure, local time")
    latest: LocalTime | None = Field(None, description="Latest departure, local time")


class TripRequest(BaseModel):
    legs: list[Leg] = Field(min_length=1)
    arrive_by: LocalDateTime | None = None
    notes: str | None = None

    def accepts(self, booked: Offer) -> bool:
        """Whether a booked flight still fits one of the legs. `arrive_by` is about the first."""
        return any(
            (leg.origin, leg.destination, leg.date)
            == (booked.origin, booked.destination, booked.depart.date())
            and fits(
                booked,
                SearchRequest(
                    **leg.model_dump(), cabin=booked.cabin, arrive_by=None if n else self.arrive_by
                ),
            )
            for n, leg in enumerate(self.legs)
        )


def _refused(status: str, reason: str, next_step: str) -> Result:
    return {"status": status, "reason": reason, "next": next_step}


def _offer_json(offer: Offer) -> Result:
    return offer.model_dump(mode="json", by_alias=True)


def _booked_offer(row: DictRow) -> Offer:
    return as_offer(row, row["departs_on"], row["cabin"], row["total_cents"])


def _booking_json(row: DictRow) -> Result:
    offer = _offer_json(_booked_offer(row))
    del offer["offer_id"]
    delay = f"delayed {row['delay_minutes']} minutes" if row["delay_minutes"] else "on time"
    return {
        "id": str(row["booking_id"]),
        "pnr": row["pnr"],
        "status": row["status"],
        "flight_status": "cancelled" if row["flight_cancelled"] else delay,
        **offer,
    }


def _confirmation(booking: Result) -> dict[str, str]:
    """The booking confirmation email. Times are local to each airport."""

    def local(iso: str) -> str:
        return datetime.fromisoformat(iso).strftime("%a %d %b %Y, %H:%M")

    route = f"{booking['from']} to {booking['to']}"
    return {
        "subject": f"Booked: {booking['flight']} {route}, {local(booking['depart'])[:15]}",
        "body": "\n".join(
            [
                f"You're booked on {booking['flight']}, {route}.",
                "",
                f"Departs:  {local(booking['depart'])} ({booking['from']} time)",
                f"Arrives:  {local(booking['arrive'])} ({booking['to']} time)",
                f"Cabin:    {booking['cabin'].replace('_', ' ')}",
                f"Price:    ${booking['total_cents'] / 100:,.2f}",
                f"Confirmation code: {booking['pnr']}",
                "",
                "To change or cancel it, ask the travel agent.",
            ]
        ),
    }


def _changes(old: TripRequest, new: TripRequest) -> list[str]:
    def facts(request: TripRequest) -> dict[str, Any]:
        found = {"arrive_by": request.arrive_by}
        for n, leg in enumerate(request.legs, 1):
            for name, value in leg.model_dump(mode="json", by_alias=True).items():
                found[f"leg {n} {name}"] = value
        return found

    before, after = facts(old), facts(new)
    return [
        f"{name}: {before.get(name) or 'none'} → {after.get(name) or 'none'}"
        for name in {**before, **after}
        if before.get(name) != after.get(name)
    ]


class Trips:
    """One traveller's trips, in one conversation and one database transaction."""

    def __init__(
        self, connection: Rows, gate: Gate, judge: Judge, thread: str, user: DictRow
    ) -> None:
        self._connection = connection
        self._gate = gate
        self._judge = judge
        self._thread = thread
        self._user = user

    def policy(self) -> Result:
        user = self._user
        cabin = user["max_cabin"]
        budget = user["budget_cents"]
        return {
            "status": "ok",
            "title": user["title"],
            "max_cabin": cabin,
            "budget_cents": user["budget_cents"],
            "summary": f"Up to {cabin.replace('_', ' ')}{CABIN_RULES.get(cabin, '')}. "
            + (
                f"Up to ${budget // 100:,} per booking without approval."
                if budget
                else "Every booking needs your manager's approval."
            ),
        }

    def update_request(self, request: TripRequest, trip_id: UUID | None) -> Result:
        changes: list[str] = []
        version = 1
        if trip_id:
            if not (trip := self._trip(trip_id)):
                return _refused("denied", "there is no such trip", "call list_trips")
            changes = _changes(TripRequest.model_validate(trip["request"]), request)
            version = trip["version"] + 1
        else:
            trip = self._one("trip_requests/insert", thread_id=self._thread)
            assert trip
        self._run(
            "trip_request_versions/insert",
            trip_request_id=trip["id"],
            version=version,
            request=request.model_dump_json(by_alias=True),
        )
        return {
            "status": "ok",
            "trip_request_id": str(trip["id"]),
            "version": version,
            "changes": changes,
            "no_longer_fit": [
                str(row["booking_id"])
                for row in self._bookings(trip["id"])
                if row["status"] == "booked" and not request.accepts(_booked_offer(row))
            ],
            "withdrawn": self._withdraw(trip["id"], lambda offer: not request.accepts(offer)),
        }

    def decision(self, approval_id: UUID, wait_limit_seconds: int) -> Result:
        """Where a booking approval stands, for the approval watcher (spec §5)."""
        row = self._one(
            "approvals/select_decision", approval_id=approval_id, user_id=self._user["id"]
        )
        if not row:
            return _refused("not_found", "no approval of this traveller has that id", "stop")
        if row["used_by"]:
            return {"status": "booked", "next": "it's booked already: stop, and say so"}
        if row["status"] == "withdrawn":
            return {"status": "withdrawn", "next": "stop: the traveller no longer wants it"}
        offer_id = f"of_{row['flight_id']}_{row['departs_on']}_{row['cabin']}"
        if row["status"] == "approved":
            approved: Result = {
                "status": "approved",
                "approver": row["approver"],
                "note": row["note"],
                "offer_id": offer_id,
                "trip_request_id": str(row["trip_request_id"]),
                "next": "quote_flight this offer_id, then book_flight with the new quote",
            }
            if row["replaces"]:
                approved["replaces_booking_id"] = str(row["replaces"])
                approved["next"] = (
                    "quote_flight this offer_id, then rebook replaces_booking_id with the new quote"
                )
            return approved
        if row["status"] == "denied":
            return {
                "status": "denied",
                "approver": row["approver"],
                "note": row["note"],
                "next": "stop, and report the denial and its note",
            }
        if row["age_seconds"] >= wait_limit_seconds:
            return {
                "status": "timed_out",
                "approver": row["approver"],
                "next": "stop, and report that it's still with the manager",
            }
        return {"status": "pending", "next": "call wait_for_decision again"}

    def overview(self) -> Result:
        pending = self._run("approvals/select_pending", user_id=self._user["id"]).fetchall()
        return {
            "status": "ok",
            "trips": [
                {
                    "trip_request_id": str(trip["id"]),
                    "version": trip["version"],
                    **trip["request"],
                    "bookings": [_booking_json(row) for row in self._bookings(trip["id"])],
                    "approvals": [
                        {
                            "id": str(row["id"]),
                            "status": row["status"],
                            "note": row["note"],
                            "offer_id": f"of_{row['flight_id']}_{row['departs_on']}_{row['cabin']}",
                            "approver": row["approver"],
                            "flight": row["flight"],
                            "date": row["departs_on"].isoformat(),
                            "cabin": row["cabin"],
                            "total_cents": row["total_cents"],
                            "reasons": row["reasons"],
                        }
                        for row in pending
                        if row["trip_request_id"] == trip["id"]
                    ],
                }
                for trip in self._run("trip_requests/select_by_user", user_id=self._user["id"])
            ],
        }

    def quote(self, offer_id: str) -> Result:
        parsed = parse_offer_id(offer_id)
        offer = find_offer(self._connection, offer_id)
        if not parsed or not offer:
            return _refused("denied", "that offer isn't on sale", "call search_flights again")
        rules = self._gate.quote(self._user, offer)
        self._record("flight.quote", "denied" if rules else "allowed", offer, rules, {})
        if rules:
            return self._refusal("denied", rules, offer, {"requested": 100, "escalate": 0}, {})
        expires_at = datetime.now(UTC) + QUOTE_LASTS
        quote = self._one(
            "quotes/insert",
            user_id=self._user["id"],
            flight_id=parsed[0],
            departs_on=parsed[1],
            cabin=offer.cabin,
            total_cents=offer.total_cents,
            expires_at=expires_at,
        )
        assert quote
        return {
            "status": "ok",
            "quote_id": str(quote["id"]),
            **_offer_json(offer),
            "expires_at": expires_at.isoformat(timespec="seconds"),
        }

    def book(self, trip_id: UUID, quote_id: UUID) -> Result:
        if not self._trip(trip_id):
            return _refused("denied", "there is no such trip", "call update_trip_request first")
        return self._book(trip_id, quote_id, None)

    def rebook(self, booking_id: UUID, quote_id: UUID) -> Result:
        if not (old := self._booking(booking_id)):
            return _refused("denied", "there is no such booking", "call list_trips")
        return self._book(old["trip_request_id"], quote_id, old)

    def cancel(self, booking_id: UUID, reason: str) -> Result:
        # The id may also be a request's that is still with the manager.
        if self._one("approvals/withdraw", approval_id=booking_id, user_id=self._user["id"]):
            return {"status": "ok", "withdrawn": str(booking_id)}
        if not (row := self._booking(booking_id)):
            return _refused("denied", "there is no such booking", "call list_trips")
        if row["status"] == "booked":
            if self._departed(row):
                return _refused("denied", "that flight has already left", "tell the traveller")
            self._cancel(row, reason)
        return {"status": "ok", "cancelled": str(booking_id)}

    def _book(self, trip_id: UUID, quote_id: UUID, old: DictRow | None) -> Result:
        quote = self._one("quotes/select_for_update", quote_id=quote_id, user_id=self._user["id"])
        if not quote:
            return _refused("denied", "there is no such quote", "call quote_flight")
        if booked := self._one("bookings/select_by_quote", quote_id=quote_id):
            if booked["status"] == "booked":
                return {"status": "booked", "booking": _booking_json(booked)}
            return _refused("denied", "that booking was cancelled", "quote the flight again")
        offer = _booked_offer(quote)
        if quote["flight_cancelled"] or offer.depart <= datetime.now(UTC):
            return _refused("denied", "that flight is no longer on sale", "search again")
        if quote["expires_at"] <= datetime.now(UTC):
            return _refused("quote_expired", "quotes last 15 minutes", "quote the same offer again")

        # An approved replacement booked with book_flight is still a rebook: it replaces the leg.
        if not old and (approval := self._approval_for(quote, trip_id)) and approval["replaces"]:
            old = self._booking(approval["replaces"])

        context: dict[str, Any] = {}
        replaces = None
        if old:
            if problem := self._cannot_replace(old, offer):
                return problem
            replaces = json.dumps(_offer_json(_booked_offer(old)))
        words = [
            f"[{row['said_at']:%A %Y-%m-%d %H:%M} UTC] {row['speaker']}: {row['text']}"
            for row in self._run("utterances/select_recent", thread_id=self._thread)
        ]
        judgement = self._judge.ask(words[::-1], _offer_json(offer), replaces)
        context["judgement"] = judgement

        outcome, rules = self._gate.book(self._user, offer, context)
        approval = None
        if outcome == "awaiting_approval":
            approval = self._approval_for(quote, trip_id)
            if approval and approval["status"] == "approved":
                outcome = "booked"
        if outcome == "awaiting_approval" and not self._user["manager_id"]:
            outcome = "denied"
            rules = [
                *rules,
                {
                    "id": "no-approver",
                    "reason": "it needs approval, and you have no manager to give it",
                    "next": "offer one of the alternatives",
                },
            ]
        self._record("booking.reserve", outcome, offer, rules, context)

        if outcome != "booked":
            refusal = self._refusal(
                outcome,
                rules,
                offer,
                {"requested": 100, "escalate": judgement.get("escalate", 100)},
                context,
            )
            if outcome == "awaiting_approval":
                approval = approval or self._ask_manager(quote_id, trip_id, rules, old)
                refusal["approval"] = {
                    "id": str(approval["id"]),
                    "approver": self._user["manager"],
                }
                refusal["withdrawn"] = self._withdraw_others(trip_id, offer)
            return refusal

        booking = self._one(
            "bookings/insert",
            trip_request_id=trip_id,
            quote_id=quote_id,
            pnr="".join(secrets.choice(PNR_LETTERS) for _ in range(6)),
            replaces=old["booking_id"] if old else None,
        )
        assert booking
        if approval:
            self._run("approvals/mark_used", approval_id=approval["id"], booking_id=booking["id"])
        if old and old["status"] == "booked":
            self._cancel(old, "rebooked")
        row = self._one("bookings/select_by_quote", quote_id=quote_id)
        assert row
        result: Result = {"status": "booked", "booking": _booking_json(row)}
        self._run(
            "outbox/insert",
            user_id=self._user["id"],
            channel="email",
            **_confirmation(result["booking"]),
        )
        if old:
            result["replaces"] = str(old["booking_id"])
        if withdrawn := self._withdraw_others(trip_id, offer):
            result["withdrawn"] = withdrawn
        return result

    def _withdraw(self, trip_id: UUID, unwanted: Callable[[Offer], bool]) -> list[str]:
        """Take back the trip's unused approvals for flights the traveller no longer wants."""
        withdrawn = []
        for row in self._run("approvals/select_unused", trip_request_id=trip_id).fetchall():
            offer = _booked_offer(row)
            if unwanted(offer):
                self._run(
                    "approvals/withdraw", approval_id=row["approval_id"], user_id=self._user["id"]
                )
                withdrawn.append(f"{offer.flight} on {row['departs_on']}")
        return withdrawn

    def _withdraw_others(self, trip_id: UUID, chosen: Offer) -> list[str]:
        """One flight per leg: this one replaces any other still waiting for the same leg."""

        def replaced(offer: Offer) -> bool:
            same_leg = (offer.origin, offer.destination, offer.depart.date()) == (
                chosen.origin,
                chosen.destination,
                chosen.depart.date(),
            )
            return same_leg and offer.offer_id != chosen.offer_id

        return self._withdraw(trip_id, replaced)

    def _cannot_replace(self, old: DictRow, offer: Offer) -> Result | None:
        if (old["origin"], old["destination"]) != (offer.origin, offer.destination):
            return _refused(
                "denied",
                "a replacement must fly the same route",
                "book the new flight with book_flight, then cancel the old one",
            )
        replaced = self._one("bookings/count_replacements", booking_id=old["booking_id"])
        if replaced and replaced["n"]:
            return _refused("denied", "that leg was already rebooked", "call list_trips")
        if old["status"] == "booked" and not old["flight_cancelled"] and self._departed(old):
            return _refused("denied", "that flight has already left", "book a new flight")
        return None

    def _refusal(
        self,
        outcome: str,
        rules: list[Rule],
        offer: Offer,
        judgement: dict[str, int],
        context: dict[str, Any],
    ) -> Result:
        return {
            "status": outcome,
            "rules": rules,
            "allowed": {
                "max_cabin": self._user["max_cabin"],
                "budget_cents": self._user["budget_cents"],
            },
            "alternatives": self._alternatives(offer, {**context, "judgement": judgement}),
            "retry": "never with the same offer" if outcome == "denied" else "after approval",
        }

    def _alternatives(self, offer: Offer, context: dict[str, Any]) -> list[Result]:
        """Up to three offers that day which the policy allows, in the same cabin or lower."""
        found = []
        for rank, cabin in enumerate(CABINS[: CABINS.index(offer.cabin) + 1]):
            for other in self._same_leg(offer, cabin).offers:
                if other.offer_id == offer.offer_id:
                    continue
                outcome, _ = self._gate.book(self._user, other, context)
                if outcome != "denied":
                    order = (outcome != "booked", other.flight != offer.flight, -rank)
                    found.append((*order, other.total_cents, other, outcome))
        found.sort(key=lambda entry: entry[:4])
        return [{**_offer_json(other), "would_be": outcome} for *_, other, outcome in found[:3]]

    def _same_leg(self, offer: Offer, cabin: Any) -> Any:
        parsed = parse_offer_id(offer.offer_id)
        assert parsed
        return search(
            self._connection,
            SearchRequest(
                origin=offer.origin, destination=offer.destination, date=parsed[1], cabin=cabin
            ),
        )

    def _approval_for(self, quote: DictRow, trip_id: UUID) -> DictRow | None:
        return self._one(
            "approvals/select_for_offer",
            user_id=self._user["id"],
            trip_request_id=trip_id,
            flight_id=quote["id"],
            departs_on=quote["departs_on"],
            cabin=quote["cabin"],
            total_cents=quote["total_cents"],
        )

    def _ask_manager(
        self, quote_id: UUID, trip_id: UUID, rules: list[Rule], old: DictRow | None
    ) -> DictRow:
        # TODO: tell the manager by email and OpenBot (spec §5), with the approvals console.
        approval = self._one(
            "approvals/insert",
            user_id=self._user["id"],
            approver_id=self._user["manager_id"],
            trip_request_id=trip_id,
            quote_id=quote_id,
            reasons=json.dumps([{"id": rule["id"], "reason": rule["reason"]} for rule in rules]),
            replaces=old["booking_id"] if old else None,
        )
        assert approval
        return approval

    def _record(
        self, action: str, outcome: str, offer: Offer, rules: list[Rule], context: dict[str, Any]
    ) -> None:
        user = {name: self._user[name] for name in ("title", "max_cabin", "budget_cents")}
        self._run(
            "policy_decisions/insert",
            thread_id=self._thread,
            action=action,
            outcome=outcome,
            request=json.dumps({"user": user, "offer": _offer_json(offer), "context": context}),
            rules=[rule["id"] for rule in rules],
            judgement=json.dumps(context["judgement"]) if "judgement" in context else None,
        )

    def _departed(self, row: DictRow) -> bool:
        return _booked_offer(row).depart <= datetime.now(UTC)

    def _cancel(self, row: DictRow, reason: str) -> None:
        by = "airline" if row["flight_cancelled"] else str(self._user["id"])
        self._run("bookings/cancel", booking_id=row["booking_id"], cancelled_by=by, reason=reason)

    def _trip(self, trip_id: UUID) -> DictRow | None:
        return self._one(
            "trip_requests/select_one", trip_request_id=trip_id, user_id=self._user["id"]
        )

    def _booking(self, booking_id: UUID) -> DictRow | None:
        return self._one("bookings/select_one", booking_id=booking_id, user_id=self._user["id"])

    def _bookings(self, trip_id: UUID) -> Any:
        return self._run("bookings/select_by_trip", trip_request_id=trip_id).fetchall()

    def _run(self, name: str, **params: Any) -> Any:
        return self._connection.execute(query(name), params)

    def _one(self, name: str, **params: Any) -> DictRow | None:
        row: DictRow | None = self._run(name, **params).fetchone()
        return row
