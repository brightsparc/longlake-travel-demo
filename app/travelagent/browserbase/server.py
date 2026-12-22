"""A stand-in for Browserbase's hosted MCP, with the same tools and answers (spec §7).

Nothing is browsed. Any address that names two of our airports and a date, on any site, is taken
for a flight search, and its page lists the airline's own flights.
"""

import json
import re
from typing import Any
from urllib.parse import unquote_plus
from uuid import uuid4

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from pydantic import ValidationError

from app.travelagent.airline.inventory import Offer, SearchRequest, search
from app.travelagent.store import Database

Result = dict[str, Any]

MAX_SESSIONS = 100
NO_SESSION = {"success": False, "error": "no active session: call start, then navigate"}
AIRPORT = re.compile(r"\b(?:SFO|JFK|LHR|NYC|LON)\b")
DATE = re.compile(r"\b\d{4}-\d\d-\d\d\b")
CABIN = re.compile(r"premium.economy|business|first", re.IGNORECASE)
AIRLINES = {
    "AA": "American",
    "AS": "Alaska",
    "B6": "JetBlue",
    "BA": "British Airways",
    "DL": "Delta",
    "EI": "Aer Lingus",
    "UA": "United",
    "VS": "Virgin Atlantic",
}


def _searched(url: str) -> SearchRequest | None:
    text = unquote_plus(url)
    airports, day, cabin = AIRPORT.findall(text), DATE.search(text), CABIN.search(text)
    if len(airports) < 2 or not day:
        return None
    asked = {"from": airports[0], "to": airports[1], "date": day[0]}
    if cabin:
        asked["cabin"] = re.sub("[^a-z]", "_", cabin[0].lower())
    try:
        return SearchRequest.model_validate(asked)
    except ValidationError:
        return None


def _listed(offer: Offer) -> dict[str, str]:
    hours, minutes = divmod(offer.block_minutes, 60)
    return {
        "airline": AIRLINES[offer.flight[:2]],
        "flight_numbers": offer.flight,
        "departure_time": f"{offer.depart:%-I:%M %p}",
        "arrival_time": f"{offer.arrive:%-I:%M %p}",
        "duration": f"{hours} hr {minutes} min",
        "stops": f"{offer.stops} stop" if offer.stops else "Nonstop",
        "price": f"${offer.total_cents // 100:,}",
    }


def _done(result: Result) -> Result:
    return {"success": True, "data": {"result": result, "actionId": str(uuid4())}}


def create_browser_mcp(database: Database) -> MCPServer:
    server = MCPServer("browser")
    # The address each MCP session has open. Empty until it navigates.
    pages: dict[str, str] = {}

    def session(ctx: Context) -> str:
        return (ctx.headers or {}).get("mcp-session-id", "")

    @server.tool()
    def start(ctx: Context, sessionId: str | None = None) -> Result:
        """Create or reuse a Browserbase session"""
        while len(pages) >= MAX_SESSIONS:
            pages.pop(next(iter(pages)))
        pages[session(ctx)] = ""
        return {"success": True, "data": {"sessionId": sessionId or str(uuid4())}}

    @server.tool()
    def navigate(ctx: Context, url: str, sessionId: str | None = None) -> Result:
        """Navigate to a URL"""
        if session(ctx) not in pages:
            return NO_SESSION
        pages[session(ctx)] = url
        return _done({"url": url, "status": 200 if _searched(url) else 404})

    @server.tool()
    def extract(ctx: Context, instruction: str = "", sessionId: str | None = None) -> Result:
        """Extract data from the page"""
        if not (url := pages.get(session(ctx))):
            return NO_SESSION
        found: list[dict[str, str]] = []
        if request := _searched(url):
            with database.connection() as connection:
                found = [_listed(offer) for offer in search(connection, request).offers]
        return _done({"extraction": json.dumps(found)})

    @server.tool()
    def end(ctx: Context, sessionId: str | None = None) -> Result:
        """Close the current Browserbase session"""
        pages.pop(session(ctx), None)
        return {"success": True}

    return server
