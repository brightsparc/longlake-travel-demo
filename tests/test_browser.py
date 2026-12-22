import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.test_travelagent import INITIALIZE, MCP_HEADERS

DAY = (datetime.now(UTC) + timedelta(days=9)).date().isoformat()


class Browser:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        opened = client.post("/v1/browserbase/mcp", json=INITIALIZE, headers=MCP_HEADERS)
        self.headers = MCP_HEADERS | {
            "Mcp-Session-Id": opened.headers["mcp-session-id"],
            "MCP-Protocol-Version": "2025-06-18",
        }
        ready = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        client.post("/v1/browserbase/mcp", json=ready, headers=self.headers)

    def __call__(self, tool: str, **arguments: Any) -> dict[str, Any]:
        params = {"name": tool, "arguments": arguments}
        call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": params}
        text = self.client.post("/v1/browserbase/mcp", json=call, headers=self.headers).text
        data = re.search(r"^data: (\{.*)$", text, re.MULTILINE)
        assert data, text
        found: dict[str, Any] = json.loads(data[1])["result"]["structuredContent"]
        return found


@pytest.mark.parametrize(
    ("url", "count", "cheapest"),
    [
        ("http://backend:8000/airline/web/search?from=SFO&to=JFK&date={day}", 8, "DL 1187"),
        (
            "https://www.google.com/travel/flights?q=Flights%20from%20SFO%20to%20LHR%20on%20{day}"
            "%20one%20way%20business",
            6,
            "AA 6951",
        ),
        ("https://www.kayak.com/flights/SFO-JFK/{day}", 8, "DL 1187"),
        (
            "https://www.google.com/travel/flights?q=one%20way%20SFO%20to%20JFK%20{day}",
            8,
            "DL 1187",
        ),
        ("https://www.kayak.com/flights/SFO-JFK/2027-13-45", 0, None),
        ("http://backend:8000/airline/web/search?from=LAX&to=JFK&date={day}", 0, None),
    ],
)
def test_searching(client: TestClient, url: str, count: int, cheapest: str | None) -> None:
    browser = Browser(client)
    assert browser("start")["data"]["sessionId"]
    opened = browser("navigate", url=url.format(day=DAY))
    assert opened["data"]["result"]["status"] == (200 if count else 404)
    page = browser("extract", instruction="List every flight shown")
    flights = json.loads(page["data"]["result"]["extraction"])
    assert len(flights) == count
    if cheapest:
        assert flights[0]["flight_numbers"] == cheapest
        assert flights[0].keys() >= {"airline", "departure_time", "stops", "price"}


def test_sessions(client: TestClient) -> None:
    first, second = Browser(client), Browser(client)
    assert not first("navigate", url="x")["success"]
    assert not first("extract")["success"]
    first("start")
    first("navigate", url="x")
    second("start")
    assert first("extract")["success"]
    assert not second("extract")["success"]
    first("end")
    assert not first("extract")["success"]
