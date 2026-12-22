"""The policy gate: evaluates the Recipe's Cedar policies (spec §4)."""

import json
from pathlib import Path
from typing import Any, Literal

import cedarpy
from psycopg.rows import DictRow

from app.travelagent.airline.inventory import CABINS, Offer

type Outcome = Literal["booked", "awaiting_approval", "denied"]
type Rule = dict[str, str]


class Gate:
    """Refuses to start if the policies are invalid."""

    def __init__(self, recipe_dir: Path) -> None:
        self._policies = (recipe_dir / "policies" / "travel.cedar").read_text()
        self._schema = (recipe_dir / "policies" / "schema.cedarschema").read_text()
        result = cedarpy.validate_policies(self._policies, self._schema)
        if not result.validation_passed:
            raise ValueError(f"travel.cedar is invalid: {result.errors}")
        parsed = json.loads(cedarpy.policies_to_json_str(self._policies))["staticPolicies"]
        self._rules: dict[str, Rule] = {
            key: {name: policy["annotations"].get(name, "") for name in ("id", "reason", "next")}
            for key, policy in parsed.items()
        }

    def quote(self, user: DictRow, offer: Offer) -> list[Rule]:
        """The hard cabin rules that forbid quoting the offer. None means it may be quoted."""
        return self._forbidden_by("flight.quote", user, offer, {})

    def book(
        self, user: DictRow, offer: Offer, context: dict[str, Any]
    ) -> tuple[Outcome, list[Rule]]:
        """What happens to a booking with no approval, and the rules that decided it."""
        if rules := self._forbidden_by("booking.reserve", user, offer, context):
            return "denied", rules
        if rules := self._forbidden_by("booking.autobook", user, offer, context):
            return "awaiting_approval", rules
        return "booked", []

    def _forbidden_by(
        self, action: str, user: DictRow, offer: Offer, context: dict[str, Any]
    ) -> list[Rule]:
        seniority = {"type": "Seniority", "id": user["title"]}
        entities: list[dict[str, Any]] = [
            {
                "uid": seniority,
                "attrs": {
                    "title": user["title"],
                    "max_cabin": CABINS.index(user["max_cabin"]) + 1,
                    "budget_cents": user["budget_cents"],
                },
                "parents": [],
            },
            {
                "uid": {"type": "User", "id": str(user["id"])},
                "attrs": {"seniority": {"__entity": seniority}},
                "parents": [],
            },
            {
                "uid": {"type": "Flight", "id": offer.offer_id},
                "attrs": {
                    "flight": offer.flight,
                    "cabin_rank": CABINS.index(offer.cabin) + 1,
                    "total_cents": offer.total_cents,
                },
                "parents": [],
            },
        ]
        result = cedarpy.is_authorized(
            {
                "principal": {"type": "User", "id": str(user["id"])},
                "action": {"type": "Action", "id": action},
                "resource": {"type": "Flight", "id": offer.offer_id},
                "context": context,
            },
            self._policies,
            entities,
            self._schema,
        )
        # Cedar skips a rule it can't evaluate, so an error must never pass for a yes.
        if result.diagnostics.errors:
            raise RuntimeError(f"Cedar could not decide {action}: {result.diagnostics.errors}")
        if result.decision == cedarpy.Decision.Allow:
            return []
        matched = [key for key in self._rules if key in set(result.diagnostics.reasons)]
        if not matched:
            raise RuntimeError(f"Cedar gave no reason to refuse {action}")
        return [self._rules[key] for key in matched]
