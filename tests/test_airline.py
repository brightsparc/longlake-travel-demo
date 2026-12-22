from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from itertools import permutations
from typing import get_args

import pytest
from psycopg import Connection
from psycopg.rows import DictRow

from app.travelagent.airline.inventory import Cabin, SearchRequest, find_offer, search
from app.travelagent.store import Database

NOW = datetime(2027, 1, 1, tzinfo=UTC)
FRIDAY = date(2027, 1, 15)


@pytest.fixture
def db(database: Database) -> Iterator[Connection[DictRow]]:
    with database.connection() as connection:
        yield connection


def ask(origin: str, destination: str, day: date = FRIDAY, **more: object) -> SearchRequest:
    return SearchRequest.model_validate({"from": origin, "to": destination, "date": day, **more})


def test_every_route_has_flights_every_day_of_the_coming_week(db: Connection[DictRow]) -> None:
    for origin, destination in permutations(["SFO", "JFK", "LHR"], 2):
        for days in range(1, 9):
            day = NOW.date() + timedelta(days=days)
            assert len(search(db, ask(origin, destination, day), NOW).offers) >= 5


def test_times_are_local_to_each_airport(db: Connection[DictRow]) -> None:
    offers = search(db, ask("SFO", "NYC"), NOW).offers
    ua1542 = next(offer for offer in offers if offer.flight == "UA 1542")
    assert ua1542.depart.isoformat() == "2027-01-15T07:05:00-08:00"
    assert ua1542.arrive.isoformat() == "2027-01-15T15:31:00-05:00"
    assert ua1542.total_cents == 41200


def test_block_time_holds_across_a_clock_change(db: Connection[DictRow]) -> None:
    # Clocks go forward in New York during this red-eye.
    offers = search(db, ask("SFO", "JFK", date(2027, 3, 13), earliest="21:00"), NOW).offers
    assert offers[0].arrive - offers[0].depart.astimezone(UTC) == timedelta(minutes=322)
    assert offers[0].arrive.utcoffset() == timedelta(hours=-4)


def test_filters_and_order(db: Connection[DictRow]) -> None:
    result = search(db, ask("SFO", "JFK", earliest="08:00", latest="15:00"), NOW)
    assert all(time(8) <= offer.depart.time() <= time(15) for offer in result.offers)
    fares = [offer.total_cents for offer in result.offers]
    assert fares == sorted(fares)
    assert fares
    assert result.cheapest_comparable_cents == 26500

    early = search(db, ask("SFO", "JFK", arrive_by="2027-01-15T16:00"), NOW).offers
    assert {offer.flight for offer in early} == {"UA 1542"}


def test_departed_flights_are_not_offered(db: Connection[DictRow]) -> None:
    noon = datetime(2027, 1, 15, 20, tzinfo=UTC)  # 12:00 in San Francisco
    assert all(offer.depart > noon for offer in search(db, ask("SFO", "JFK"), noon).offers)
    past = search(db, ask("SFO", "JFK", date(2026, 1, 1)), NOW)
    assert past.offers == []
    assert past.cheapest_comparable_cents is None


@pytest.mark.parametrize(
    ("route", "nonstop_cabins"),
    [
        ({"SFO", "JFK"}, {"economy"}),
        ({"JFK", "LHR"}, {"economy", "premium_economy"}),
        ({"SFO", "LHR"}, {"economy", "premium_economy", "business"}),
    ],
)
def test_route_lengths_make_the_cabin_rule_bite(
    db: Connection[DictRow], route: set[str], nonstop_cabins: set[str]
) -> None:
    """Premium economy needs 6 hours and business 8 (policy rule cabin-by-duration)."""
    needed = {"economy": 0, "premium_economy": 360, "business": 480}
    assert needed.keys() < set(get_args(Cabin))
    nonstops = db.execute(
        "SELECT block_minutes FROM flights"
        " WHERE stops = 0 AND origin = ANY(%(route)s) AND destination = ANY(%(route)s)",
        {"route": list(route)},
    ).fetchall()
    assert nonstops
    for flight in nonstops:
        assert {c for c, minutes in needed.items() if flight["block_minutes"] >= minutes} == (
            nonstop_cabins
        )


def test_changes_to_a_flight(db: Connection[DictRow]) -> None:
    for flight, minutes in (("UA1542", 60), ("AS1204", None)):
        db.execute(
            "INSERT INTO flight_events (flight_id, departs_on, delay_minutes) VALUES (%s, %s, %s)",
            (flight, FRIDAY, minutes),
        )
    offers = {offer.flight: offer for offer in search(db, ask("SFO", "JFK"), NOW).offers}
    db.rollback()
    assert "AS 1204" not in offers
    assert offers["UA 1542"].depart.time() == time(8, 5)
    assert offers["UA 1542"].offer_id == "of_UA1542_2027-01-15_economy"


@pytest.mark.parametrize(
    "offer_id", ["nonsense", "of_UA1542_2027-13-01_economy", "of_UA1542_2027-01-15_deck"]
)
def test_bad_offer_ids(db: Connection[DictRow], offer_id: str) -> None:
    assert find_offer(db, offer_id) is None
