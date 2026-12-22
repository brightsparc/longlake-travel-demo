# travelagent recipe

This is the chat server for the Longlake travel agent: a [Recipe](https://pi.recipes) run on
[Pi](https://pi.dev). Employees chat with it to plan and book work trips. It applies the company
travel policy, books what it's allowed to book on its own, sends the rest for approval, and tells
travellers about disruptions as soon as they're detected.

The full design is in [`docs/design/spec.md`](../../docs/design/spec.md). This README covers
what's in this folder and how to run it.

## Principles

- **The model proposes, the policy decides.** The agent has no booking credentials and no
  database. Every booking goes through the travel backend's policy gate (Cedar rules plus
  classifier judges), and the gate answers `booked`, `awaiting_approval`, or `denied` with a reason.
- **Configuration, not code.** Pi is the harness, and the Recipes extension loads this folder
  into it. Behaviour changes in `SYSTEM.md`, `agents/`, `skills/`, `judges/`, and `policies/`.
  Only `host/` and `extensions/` are code we maintain.
- **Know who's asking.** Every conversation is linked to a user by an emailed code, onboarded
  once.

## Layout

```
package.json                Recipe identity; MCP servers (travel, browser)
SYSTEM.md                   Ground rules: how to read booked / awaiting / denied
agents/travel-agent.yaml    Model, built-in tools (today, ask_user_question), skills, MCP
skills/                     onboarding, trip-intake, flight-search, booking, approvals, disruptions
judges/booking.yaml         The decision model's two questions: requested, escalate
policies/                   Cedar schema, seven rules, tool bindings (see policies/README.md)
host/                       Chat server: Recipes Host API + AG-UI + session files + web chat
extensions/traveller.ts     In plain Pi: tells the agent who it's talking to
.pi/mcp.local.example.json  Local MCP bindings
```

## The policy in one paragraph

Three rules. The traveller's seniority level, looked up in the database, has two properties:
the highest cabin (`seniority-cabin`, a hard rule: denied) and a budget per booking
(`seniority-budget`: over it, the manager decides). The judge (`judge-check`) sends anything it
isn't sure the traveller asked for to the manager too. Every refusal tells the agent the reason,
what to do next, and alternatives that would pass.

## Tools

- `travel` (`http://backend:8000/v1/mcp`): `verify_identity`, `confirm_identity`,
  `onboarding_options`, `save_profile`, `my_travel_policy`, `update_trip_request`,
  `search_flights`, `quote_flight`, `book_flight`, `rebook`, `cancel_booking`, `list_trips`.
- `browser` (`http://backend:8000/v1/browserbase/mcp`): `start`, `navigate`, `extract`, `end`. A
  mock that reads the inventory; a Chromium driver is the stretch goal.

## Sessions

Each conversation is a Pi session file:

```
.data/sessions/<channel>/<user>/<thread>.jsonl
```

The host opens the file for the request's thread, or creates it, and serves it over AG-UI. A
restart loses nothing that was written. Runs started by the backend (approval decisions and
disruptions) are queued on the thread and sent once any turn in progress has finished.

## Run it

From the repository root:

```bash
make setup     # writes .env; add OPENAI_API_KEY
make up        # postgres :5432, mailpit :8025, pgadmin :5050
make dev       # backend :8000; leave it running
```

Then talk to the agent:

```bash
# In Pi's terminal (development). Loads ../../.env; the backend must be up.
cd recipes/travelagent && pnpm local

# Or in the browser: http://localhost:8787
```

Approve or deny requests at http://localhost:3000. Email codes, approvals, and disruption
notices arrive at http://localhost:8025. Simulate a disruption on a booked flight with
`make disrupt FLIGHT=UA1542 CANCEL=1`.

## Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | unset | The agent model (`openai/gpt-6.3-astra`) and the judge |
| `AGENT_MODEL` | from `agents/travel-agent.yaml` | Override the agent model |
| `AGENT_SERVICE_TOKEN` | generated | The agent's key to the travel MCP and `/internal` |
| `TRAVEL_MCP_URL` | `http://backend:8000/v1/mcp` (Compose) | The travel backend's MCP server |
| `SESSIONS_DIR` | `.data/sessions` | Where web chat session files are written |
| `TRAVEL_DEBUG` | unset | In `pnpm local`, print the `Traveller:` line the agent gets |

## Check it

```bash
introspection check     # validates the Recipe: agents, skills, judges
cedar validate --schema policies/schema.cedarschema --policies policies/travel.cedar
make evals              # chats with the real agent, from the repository root (evals/README.md)
```
