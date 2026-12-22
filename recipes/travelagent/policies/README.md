# Policies

The travel policy, enforced by the backend's gate (`app/travelagent/gate`, using `cedarpy`) on
`quote_flight`, `book_flight`, and `rebook`. Design: spec §4.

| File | What it is |
| --- | --- |
| `schema.cedarschema` | `User` (with `Seniority`), `Flight`, the actions, and the context |
| `travel.cedar` | Three rules. Each has an `@reason` for people and an `@next` for the agent |
| `bindings.yaml` | Which MCP tools are checked, and where the flight's attributes come from |

The gate asks two questions per booking: `booking.reserve` (hard rules) and `booking.autobook`
(every rule). Reserve forbidden → **denied**. Autobook permitted → **booked**. Otherwise →
**awaiting approval**, unless the manager already approved this offer.

| Rule | Kind | |
| --- | --- | --- |
| `seniority-cabin` | hard | Not above the level's `max_cabin` |
| `seniority-budget` | soft | Over the level's `budget_cents` per booking |
| `judge-check` | soft | The judge (`../judges/booking.yaml`) isn't sure, or flags it |

The two seniority properties come from the traveller's level in the database: see the
`seniority_levels` seed in `app/travelagent/store/seed.sql`.

Validate:

```bash
cedar validate --schema policies/schema.cedarschema --policies policies/travel.cedar
```
