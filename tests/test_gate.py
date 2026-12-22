import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from app.travelagent.airline.inventory import Offer
from app.travelagent.gate import Gate
from app.travelagent.gate.judge import Judge
from app.travelagent.settings import TravelSettings

RECIPE = Path("recipes/travelagent")
CASES = yaml.safe_load(Path("app/travelagent/gate/cases/bookings.yaml").read_text())
LEVELS = {
    3: ("Associate", "economy", 0),
    5: ("Engineer", "premium_economy", 150000),
    7: ("Director", "business", 600000),
    9: ("VP", "business", 900000),
}


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["name"])
def test_policy_cases(case: dict[str, Any]) -> None:
    title, max_cabin, budget = LEVELS[case.get("level", 5)]
    total = case.get("total_cents", 40000)
    offer = Offer(
        offer_id="of_1",
        flight="BA 286",
        origin="SFO",
        destination="LHR",
        depart=datetime(2027, 1, 15, 16),
        arrive=datetime(2027, 1, 16, 11),
        block_minutes=640,
        stops=0,
        cabin=case.get("cabin", "economy"),
        total_cents=total,
    )
    judgement = {"requested": case.get("requested", 95), "escalate": case.get("escalate", 5)}
    context: dict[str, Any] = {
        "judgement": {name: value for name, value in judgement.items() if value is not None},
    }
    user = {"id": "u", "title": title, "max_cabin": max_cabin, "budget_cents": budget}
    outcome, rules = Gate(RECIPE).book(user, offer, context)
    assert outcome == case["outcome"]
    assert [rule["id"] for rule in rules] == case.get("rules", [])
    assert all(rule["reason"] and rule["next"] for rule in rules)


def test_an_invalid_policy_stops_startup(tmp_path: Path) -> None:
    shutil.copytree(RECIPE / "policies", tmp_path / "policies")
    policy = tmp_path / "policies" / "travel.cedar"
    policy.write_text(policy.read_text().replace("resource.total_cents <=", "resource.price <="))
    with pytest.raises(ValueError, match="invalid"):
        Gate(tmp_path)


FLIGHT: dict[str, Any] = dict.fromkeys(
    yaml.safe_load((RECIPE / "judges" / "booking.yaml").read_text())["attributes"], "x"
) | {
    "from": "SFO",
    "to": "JFK",
    "depart": "2027-01-29T08:30:00-08:00",
    "arrive": "2027-01-29T17:00:00-05:00",
    "total_cents": 35600,
}


def answer(token: str, logprob: float) -> httpx.Response:
    content = {"logprobs": {"content": [{"token": token, "logprob": logprob}]}}
    return httpx.Response(200, json={"choices": [content]}, request=httpx.Request("POST", "/"))


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (answer("True", -0.05), {"requested": 95, "escalate": 95}),
        (answer("false", -0.05), {"requested": 4, "escalate": 4}),
        (answer("maybe", -0.05), {}),
        (httpx.Response(500, request=httpx.Request("POST", "/")), {}),
    ],
)
def test_judge(
    monkeypatch: pytest.MonkeyPatch,
    travel_settings: TravelSettings,
    response: httpx.Response,
    expected: dict[str, int],
) -> None:
    monkeypatch.setattr(httpx, "post", lambda *_, **__: response)
    assert Judge(travel_settings).ask(["[Mon] to London"], FLIGHT, "BA 286") == expected
