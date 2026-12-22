"""The mock airline's flights: a daily schedule, searchable on any date."""

import re
from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal, cast, get_args
from zoneinfo import ZoneInfo

from psycopg import Connection
from psycopg.rows import DictRow
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema

from app.travelagent.store import query

CITY_AIRPORTS = {"NYC": "JFK", "LON": "LHR"}
# Of the listed fare, Monday first.
WEEKDAY_FARE_PERCENT = (100, 94, 92, 97, 100, 90, 100)


def _airport_code(value: object) -> object:
    if not isinstance(value, str):
        return value
    code = value.strip().upper()
    return CITY_AIRPORTS.get(code, code)


Airport = Annotated[Literal["SFO", "JFK", "LHR"], BeforeValidator(_airport_code)]
# JSON Schema's own time formats require a UTC offset. These are local to an airport, without one.
LocalTime = Annotated[
    time,
    AfterValidator(lambda value: value.replace(tzinfo=None)),
    WithJsonSchema({"type": "string", "description": "Local time, HH:MM"}),
]
LocalDateTime = Annotated[
    datetime, WithJsonSchema({"type": "string", "description": "Local time, YYYY-MM-DDTHH:MM"})
]
Cabin = Literal["economy", "premium_economy", "business", "first"]
CABINS: tuple[Cabin, ...] = get_args(Cabin)


class SearchRequest(BaseModel):
    """`earliest` and `latest` bound the departure, in the origin's local time. `arrive_by` is in
    the destination's."""

    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    origin: Airport = Field(alias="from")
    destination: Airport = Field(alias="to")
    date: date
    cabin: Cabin = "economy"
    earliest: LocalTime | None = None
    latest: LocalTime | None = None
    arrive_by: LocalDateTime | None = None


class Offer(BaseModel):
    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    offer_id: str
    flight: str
    origin: Airport = Field(alias="from")
    destination: Airport = Field(alias="to")
    depart: datetime
    arrive: datetime
    block_minutes: int
    stops: int
    cabin: Cabin
    total_cents: int


class SearchResult(BaseModel):
    offers: list[Offer]
    # The day's lowest fare on this route in this cabin, whatever times were asked for.
    cheapest_comparable_cents: int | None


def as_offer(row: DictRow, day: date, cabin: Cabin, total_cents: int) -> Offer:
    """A flight row on one day, with any delay added to its times."""
    depart = datetime.combine(day, row["depart_local"], ZoneInfo(row["origin_zone"]))
    # Through UTC, so the flight takes block_minutes even across a clock change.
    depart_utc = depart.astimezone(UTC) + timedelta(minutes=row["delay_minutes"])
    arrive_utc = depart_utc + timedelta(minutes=row["block_minutes"])
    return Offer(
        offer_id=f"of_{row['id']}_{day}_{cabin}",
        flight=row["flight"],
        origin=row["origin"],
        destination=row["destination"],
        depart=depart_utc.astimezone(depart.tzinfo),
        arrive=arrive_utc.astimezone(ZoneInfo(row["destination_zone"])),
        block_minutes=row["block_minutes"],
        stops=row["stops"],
        cabin=cabin,
        total_cents=total_cents,
    )


def _on_sale(rows: Iterable[DictRow], day: date, cabin: Cabin, now: datetime) -> list[Offer]:
    percent = WEEKDAY_FARE_PERCENT[day.weekday()]
    offers = [
        as_offer(row, day, cabin, row["total_cents"] * percent // 100)
        for row in rows
        if not row["flight_cancelled"]
    ]
    return [offer for offer in offers if offer.depart > now]


def parse_offer_id(offer_id: str) -> tuple[str, date, str] | None:
    """The flight id, day and cabin in an offer id."""
    match = re.fullmatch(r"of_([A-Z0-9]+)_(\d{4}-\d\d-\d\d)_([a-z_]+)", offer_id)
    if not match or match[3] not in CABINS:
        return None
    try:
        return match[1], date.fromisoformat(match[2]), match[3]
    except ValueError:
        return None


def find_offer(connection: Connection[DictRow], offer_id: str) -> Offer | None:
    """The offer as it stands now, or None if it is not on sale."""
    if not (parsed := parse_offer_id(offer_id)):
        return None
    flight_id, day, cabin = parsed
    rows = connection.execute(
        query("flights/select_one"), {"flight_id": flight_id, "departs_on": day, "cabin": cabin}
    )
    return next(iter(_on_sale(rows, day, cast(Cabin, cabin), datetime.now(UTC))), None)


def fits(offer: Offer, request: SearchRequest) -> bool:
    """Whether the offer keeps to the request's times."""
    departs = offer.depart.time()
    if request.earliest and departs < request.earliest:
        return False
    if request.latest and departs > request.latest:
        return False
    if request.arrive_by:
        deadline = request.arrive_by
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=offer.arrive.tzinfo)
        return offer.arrive.astimezone(UTC) <= deadline.astimezone(UTC)
    return True


def search(
    connection: Connection[DictRow], request: SearchRequest, now: datetime | None = None
) -> SearchResult:
    """Offers that have not departed yet, cheapest first."""
    now = now or datetime.now(UTC)
    rows = connection.execute(
        query("flights/select_by_route"),
        {
            "origin": request.origin,
            "destination": request.destination,
            "cabin": request.cabin,
            "departs_on": request.date,
        },
    )
    offers = _on_sale(rows, request.date, request.cabin, now)
    cheapest = min((offer.total_cents for offer in offers), default=None)

    return SearchResult(
        offers=sorted(
            (offer for offer in offers if fits(offer, request)),
            key=lambda offer: (offer.total_cents, offer.depart),
        ),
        cheapest_comparable_cents=cheapest,
    )
