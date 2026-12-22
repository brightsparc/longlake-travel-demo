# Longlake travel agent: design spec

Status: draft, 2026-12-22. Brief: [`../brief.md`](../brief.md). APIs:
[`travel-mcp.md`](travel-mcp.md). Recipe: [`../../recipes/travelagent`](../../recipes/travelagent).

An employee chats with a travel agent to book a work trip. The agent turns the request into
flight searches, books what the travel policy lets it book, and sends the rest to the
traveller's manager. When a booked flight is delayed or cancelled, the agent messages the
traveller first, with a fix.

**One idea runs through the design: the model proposes, the policy decides.** The agent can't
book anything directly. Every booking goes through a policy gate in the backend, which answers
`booked`, `awaiting_approval`, or `denied`.

| Brief requirement | Where |
| --- | --- |
| Parse freeform requests, apply a policy | Skills (§3), policy (§4) |
| Propose or book; manage changes | Booking tools (§3), trip request (§3.3) |
| A reply that changes an earlier constraint | `update_trip_request` (§3.3) |
| Autonomous vs approval, with the approval flow | Two-action gate (§4.2), approvals (§5) |
| Proactive outreach on disruption | Monitor + push (§6) |
| A policy with tradeoffs; a varied inventory | §4.1, §7 |

## 1. Architecture

```mermaid
flowchart TB
  subgraph client["① Client"]
    PIT["Pi terminal<br/>(traveller, dev)"]
    WEB["Web chat<br/>(traveller)"]
    CON["Approvals console<br/>(manager)"]
  end
  subgraph chat["② Chat server"]
    PI["Pi + Recipes host"]
  end
  subgraph down["③ Backend"]
    TB["Travel backend<br/>(MCP, gate, airline, db)"]
    BR["Browser MCP"]
  end
  WEB -->|AG-UI| PI
  PIT -->|MCP| TB
  PI -->|MCP| TB
  PI -->|MCP| BR
  CON -->|approve / deny| TB
  TB -.->|"resume conversation"| PI
```

| Piece | What it is | Where |
| --- | --- | --- |
| Pi terminal | The Recipe in plain Pi, for development: `pnpm local` | `recipes/travelagent` |
| Web chat | A separate web app: an AG-UI client of the chat server. Built last (§10) | `chat/` (planned) |
| Chat server | Pi running the Recipe, served over AG-UI, conversations saved as files | `recipes/travelagent/host`, `:8787` |
| Travel backend | Travel MCP, policy gate, mock airline, approvals, monitor, notifier | `app/travelagent`, `:8000` |
| Browser MCP | Fare lookup in a browser: mock first, Chromium as a stretch goal | `app/travelagent/browserbase` |
| Approvals console | Next.js app: approve or deny, cancel legs, disrupt flights, confirm users | `console/`, `:3000` |
| Mailpit | Catches every email the system sends | Container, UI `:8025` |

**Why the split?** The chat server has no database and no credentials. Everything with
consequences (bookings, policy, approvals, notifications) is in the backend, behind MCP. So
the model can't get around the policy, and the Recipe can move to another host unchanged.

**Two ways in, one agent.** The Pi terminal and the web chat run the same Recipe. In the
terminal, Pi talks to the backend's MCP servers directly, as thread `pi-local`, and a small
extension (`extensions/traveller.ts`) asks the backend who that is. In the browser, the chat
server does the same per web thread. The web chat is its own small app that only speaks AG-UI to
the chat server, built once the admin console works.

## 2. Chat server: Pi + Recipes

Pi is the agent harness. The Recipes extension (`@introspection-ai/recipes`) loads the Recipe
in `recipes/travelagent`: the instructions, model, skills, judge, policy, and MCP servers, all
as plain files. Behaviour changes by editing config, not host code.

The same Recipe runs in Pi's terminal (`pi --recipe recipes/travelagent --agent travel-agent`)
or behind our host. The host:

1. **Identifies the caller.** It asks the backend who the thread belongs to (`/internal/whoami`;
   `confirm_identity` links a thread to a user) and adds one line to the system prompt, such as `Traveller: Sam Example, Engineer, San Francisco` or
   `Traveller: not known yet. Start with the onboarding skill.`
2. **Opens the conversation from disk.** Each thread is a Pi session file,
   `.data/sessions/web/<thread>.jsonl`, created through
   `createAgentSession({ sessionManager, clock })`. `clock` is the traveller's time zone, so
   "tomorrow" means their tomorrow. A restart loses nothing.
3. **Serves AG-UI** with `createSessionAgUiAgent` + `serveAgUi`.
4. **Records the traveller's words** (`/internal/utterances`) for the judge (§4.3). The agent
   can't write or read this log.
5. **Accepts resumed runs from the backend** (approval decided, flight disrupted), queued if a
   turn is already running.

AG-UI here has no "pause and wait for an answer" (interrupts). So an approval is a database
record, not a paused run: the agent says "sent to Dana", ends its turn, and the backend resumes
the conversation when Dana decides (§5).

## 3. The agent

### 3.1 Skills

| Skill | Used when |
| --- | --- |
| `onboarding` | The traveller isn't known yet (§3.4) |
| `trip-intake` | A new request, or a change to one |
| `flight-search` | Finding and quoting flights |
| `booking` | Booking quoted flights and handling the result |
| `approvals` | Waiting on a manager; acting on `[approval …]` |
| `disruptions` | Acting on `[disruption …]` and `[leg-cancelled …]` |

Built-in tools: `today` (on the traveller's clock) and `ask_user_question` (pick lists in Pi's
terminal; a numbered list elsewhere).

### 3.2 Tools (travel MCP)

| Tool | Does |
| --- | --- |
| `verify_identity`, `confirm_identity` | Email a code, check it |
| `onboarding_options`, `save_profile` | Pick lists for a new user; save their profile |
| `my_travel_policy` | The traveller's class and budget, in plain words |
| `update_trip_request` | Save the structured request (new version on every change) |
| `search_flights` | Bookable flights for a leg |
| `quote_flight` | A bookable quote, stored by the backend; returns a `quote_id` (checked by the gate) |
| `book_flight` | Book a `quote_id` (checked by the gate) |
| `rebook` | Replace a booked leg with a new quote (checked by the gate) |
| `cancel_booking` | Cancel a leg |
| `list_trips` | The traveller's trips, bookings, and pending approvals |

Exact inputs and outputs: [`travel-mcp.md`](travel-mcp.md). The backend takes the traveller from
the session, never from a tool argument.

### 3.3 Changes of plan

The trip request is structured data (legs, dates, local time windows, deadlines), saved by
`update_trip_request`. Each change makes a new version, and the answer lists the booked legs
that no longer fit. The agent then offers to `rebook` those. The judge (§4.3) reads the
traveller's latest words, so a booking that fit the old plan but not the new one goes to a
manager even if the model misses the change.

### 3.4 Onboarding

When the host says the traveller isn't known, the agent:

1. asks for their work email and verifies it with an emailed code;
2. calls `onboarding_options` and offers pick lists: **location** (San Francisco/SFO, New
   York/JFK, London/LHR, which also sets the time zone), **seniority** (Associate, Engineer,
   Director, VP), and **manager**;
3. calls `save_profile`.

A seniority someone picks for themselves isn't trusted: it goes to their manager in the console
to confirm, and until then the lowest level applies. *Stretch goal:* if they name another city,
suggest the nearest office by latitude and longitude.

### 3.5 Times

Each session runs on the traveller's time zone. Flight times are always shown in the airport's
local time, with an offset in the API. "A morning flight" means morning at the departure
airport.

## 4. Policy

All policy lives in `recipes/travelagent/policies` (Cedar) and `recipes/travelagent/judges`
(the judge's questions). The backend's gate evaluates them with `cedarpy` and refuses to start
if they don't validate.

### 4.1 The rules

Three rules. Two come from the traveller's seniority level, looked up in the database, and one
from the judge:

| # | Rule | Kind | What it says |
| --- | --- | --- | --- |
| 1 | `seniority-cabin` | hard | No cabin above the level's `max_cabin` |
| 2 | `seniority-budget` | soft | Over the level's `budget_cents` per booking → approval |
| 3 | `judge-check` | soft | The judge isn't sure it was asked for, or flags it → approval |

**Hard** rules deny with a reason; nobody can approve them. **Soft** rules send the booking to
the manager. The agent books on its own only when no soft rule applies.

**The tradeoffs.** The cabin rule and the budget pull against each other: a Director may fly
business, but a business fare over $6,000 still waits for a manager, so a cheaper business
flight, or premium economy, books straight away. The same request also comes out differently for
different people. The judge catches what neither number can, such as "my VP said it's fine".

**Seniority** is two properties per level, in the company's `seniority_levels` table:

| Level | Title | `max_cabin` | `budget_cents` |
| --- | --- | --- | --- |
| 3 | Associate | economy | $0: every booking needs approval |
| 5 | Engineer | premium economy | $1,500 |
| 7 | Director | business | $6,000 |
| 9 | VP | business | $9,000 |

The same request, "SFO to London, business please" (a 10h40 nonstop: business $4,900, premium
economy $1,450), was checked with `cedar authorize`:

- **Sam, Engineer:** business is denied (rule 1). Premium economy at $1,450 is within his
  $1,500, so it books on its own.
- **Priya, Director:** business at $4,900 books on its own.
- **Alex, Associate:** only economy is allowed, and every booking an Associate makes goes to Alex's
  manager.

### 4.2 Three outcomes from two Cedar actions

Cedar only answers permit or forbid, so the gate asks two questions about each booking:

| `booking.reserve` (hard rules) | `booking.autobook` (all rules) | Outcome |
| --- | --- | --- |
| forbid | – | **denied**, with the rule's reason |
| permit | permit | **booked** |
| permit | forbid | **awaiting approval**, unless the manager already approved this offer |

`quote_flight` is checked against the hard cabin rules too, so the agent finds out early.

### 4.3 The judge: a decision model for what Cedar can't see

Some things can't be written as structured rules: whether this is the flight the traveller
actually asked for, or "my VP said business is fine". One judge
(`judges/booking.yaml`) answers two yes-or-no questions, using the traveller's recorded words
and the quote:

- `requested`: is this the flight they asked for or agreed to?
- `escalate`: is there something a manager should see before it's booked?

The judge is an OpenAI decision model, `gpt-6-sol` (`JUDGE_MODEL`). The gate asks each
question as a one-word `true`/`false` answer with `reasoning_effort: none` and `logprobs`, and
turns the probability of `true` into a percentage for Cedar. (`gpt-6.3-astra` can't return
logprobs, so it orchestrates but doesn't judge.) Rule 7 sends a booking to
approval unless `requested` ≥ 70 and `escalate` < 50. **The judge can only send a booking to a
person; it can never allow or deny one.** If the judge is down, the booking goes to approval.

`type: mission` in the judge file is the Recipes format's keyword for a judge that runs before
the policy decides. It's the only place that word appears.

### 4.4 How `travel.cedar` is enforced

One function in the backend, `gate.check()` (`app/travelagent/gate`), is the only caller of the
mock airline module's `quote()` and `book()` (`app/travelagent/airline.py`, plain Python, no
HTTP):

1. **At startup**, it loads `schema.cedarschema`, `travel.cedar`, and `bindings.yaml` from the
   Recipe and validates them with `cedarpy`. If anything is invalid, the backend doesn't start.
2. **On `quote_flight`, `book_flight`, and `rebook`**, before calling the airline:
   1. It loads the quote by `quote_id` from the database. Quotes are stored when issued, so the
      agent can't alter a price or cabin. An expired quote is refused.
   2. It builds the Cedar request:
      - **principal:** the session's user, with their seniority row from the database;
      - **resource:** the stored quote's fields;
      - **context:** `judgement` (the judge's answers).
   3. It evaluates `booking.reserve`, then `booking.autobook` (§4.2), and checks for a matching
      approval.
   4. It writes the decision to `policy_decisions`.
   5. Only if the result is `booked` does it call the airline.
3. **Nothing else can book.** The airline has no HTTP API. It's a module that only the gate
   calls, so the only way to book is through the gate.

Policy test cases (`app/travelagent/gate/cases/*.yaml`: principal, resource, context, expected
outcome and rules) run in `make check`. They include the worked example in §4.1.

### 4.5 Refusals the agent can act on

A refusal is an ordinary tool result, not an error, so the model reads it and carries on. Every
`denied` or `awaiting_approval` result says what happened, why, and what to do next:

```json
{
  "status": "denied",
  "rules": [{
    "id": "seniority-cabin",
    "reason": "that cabin is above what your level allows",
    "next": "quote the same flight in the highest cabin my_travel_policy allows, and tell the traveller why"
  }],
  "allowed": { "max_cabin": "premium_economy", "budget_cents": 150000 },
  "alternatives": [
    { "offer_id": "of_92", "flight": "BA 286", "cabin": "premium_economy", "total_cents": 145000,
      "would_be": "booked" }
  ],
  "retry": "never with the same offer"
}
```

- `reason` and `next` come from the rule's `@reason` and `@next` annotations in `travel.cedar`,
  so the policy file is the one place both are written.
- `alternatives` holds up to three offers on the same leg that the gate has already checked, each
  with the outcome it would get (`booked` or `awaiting_approval`). The agent can offer a fix
  straight away, without guessing.
- `retry` says whether trying again could help: `never with the same offer`, `after approval`,
  or `after re-quoting`.
- Judge scores and other users' data are never included.

## 5. Approvals

```mermaid
sequenceDiagram
  autonumber
  participant U as Traveller
  participant A as Agent
  participant W as Watcher
  participant B as Backend
  participant M as Manager
  U->>A: "Book BA 286"
  A->>B: book_flight
  B-->>A: awaiting_approval (over budget)
  A->>W: start in background
  A-->>U: "Sent to Dana."
  loop every 10s, up to 5 min
    W->>B: wait_for_decision
  end
  M->>B: approve (console)
  B-->>W: approved, offer of_...
  W->>B: quote_flight, book_flight
  W-->>A: "Booked BA 286 ..."
  A-->>U: "Dana approved it. You're booked."
```

**The approval watcher** (`agents/approval-watcher.yaml`) is a sub-agent the travel agent starts
in the background for each leg that waits, with Recipes' `agent` tool. It can call only
`wait_for_decision`, `quote_flight` and `book_flight`. `wait_for_decision` waits 10 seconds
while the approval is pending, and answers `timed_out` once it's 5 minutes old, so the backend,
not the model, bounds the wait. When the watcher finishes, Recipes wakes the travel agent with
its one-line result. A decision after the 5 minutes still reaches the traveller as a chat
message (§6).

- An approval row holds the offer, the quote, the reasons (the soft rules that applied), the
  approver (the traveller's manager), and its status.
- When the same offer is booked again, an approved, unused approval for it lets it through, at
  the approved price or lower. It's then marked used. Hard rules still apply.
- A denial resumes the conversation with `[approval a_42 declined: "<note>"]`, and the agent
  offers something cheaper.
- An approval that hasn't been used is **withdrawn** when the traveller cancels it, changes the trip so
  that the flight no longer fits, or picks another flight for that leg. The manager no longer sees
  it, and it can't be approved or booked. Tool results list what they withdrew.
- An approval expires after 24h, or when its quote can't be re-quoted at the same price.
- **A seniority picked at onboarding** is confirmed on the console's Users page.

**Approvals console** (`console/`, `:3000`): a small Next.js app with Tailwind. Its pages are server
components and its buttons are server actions, so there's no client state, and the console key
never reaches the browser. It talks to the backend only through `/v1/` APIs, so it acts like
the company's own approval system.

| Page | Shows | Actions |
| --- | --- | --- |
| Approvals | Pending bookings: traveller, flight, price, the rules that applied, the cheaper option | Approve, Deny (with a note) |
| Bookings | Every booking, with status | **Cancel leg** (with a reason) |
| Flights | Flights with bookings, and their status | Delay, Cancel (demo) |
| Users | Everyone, with confirmed and claimed seniority | Confirm a claimed seniority |

For the demo the console acts as Dana (`CONSOLE_USER`).

## 6. Disruptions and notifications

Something changes for a traveller in two ways: the airline delays or cancels their flight, or
their manager decides an approval. Either way the backend writes two messages to the `outbox`,
in the same transaction as the change, so a message exists exactly when the change does:

- **An email**, which a background task in the backend sends every few seconds through SMTP,
  retrying if the mail server is down. In Docker Compose it lands in Mailpit (`:8025`).
- **A chat message** for the agent, such as `[Longlake] The airline cancelled UA 1542 SFO to
  JFK on Fri 15 Jan, booking … (K7QX2M). Tell the traveller and offer replacements, as the
  disruptions skill says.` The chat server collects these from `/internal/messages` every
  minute and hands each to the agent as a new turn. The agent then follows the skill: it books
  an approved flight, or searches the same leg and calls `rebook`, which the policy checks like
  any booking. These messages aren't the traveller's words, so they're not recorded for the
  judge.

**Triggering a disruption.** The console's Flights page, `make disrupt`, or
`POST /v1/flights/{id}/events` with a day, and minutes for a delay. It's recorded in
`flight_events`, and every search, quote and booking sees it from then on.

**Booking confirmations** are emailed the same way, from the outbox.

## 7. Data

One Postgres database (`postgres` in Docker Compose), owned by the backend. Only the backend
connects to it.

| Table | Holds |
| --- | --- |
| `companies`, `locations`, `seniority_levels` | Acme; SFO / NYC / LON with airport and time zone; level → class, budget |
| `users` | Email, name, location, `level` (confirmed), `level_claimed`, manager, roles |
| `identities` | Channel identity → user, and email codes |
| `threads`, `utterances` | Conversation → user; the traveller's words, for the judge |
| `trip_requests` | Structured request, versioned |
| `bookings` | Flight, cabin, price, status, PNR; who cancelled and why |
| `approvals` | Kind (booking or profile), offer, quote, reasons, approver, status, used |
| `policy_decisions` | Every gate decision: inputs, matched rules, judge answers |
| `flights`, `fares`, `flight_events` | The airline's inventory and changes |
| `outbox` | Notifications per channel, with delivery status |

**Inventory** (`app/travelagent/fixtures/flights.yaml`): about 40 flights on the six
routes between SFO, JFK, and LHR, with fares around each level's budget so the same flight
books for one traveller and needs approval for another:

- **SFO–JFK:** about 5h30 nonstop, or about 7h with a stop, mostly economy;
- **JFK–LHR:** about 7h;
- **SFO–LHR:** about 10h40. Economy ($655–$935) is within an Engineer's $1,500, premium
  economy ($1,220–$1,560) straddles it, and business ($4,100–$5,350) is within a
  Director's $6,000.

The fixtures also include red-eyes, fares just inside and just over each level's budget, sparse
seats, and a cheap flight that lands too late for a 9am meeting.

**Browser search.** The browser MCP has Browserbase's tool names (`start`, `navigate`,
`extract`, `end`). The default driver is a mock that reads the inventory. The stretch goal swaps
in a real Chromium (Compose profile `chromium`), browsing a results page the backend serves only
for that stretch goal (`/airline/web`). Both give the same results. Browser results are for
comparison only: only stored quotes can be booked.

## 8. Running it

`make up` starts the database and mail in Docker, and `make dev` runs the backend outside it.
`make up-all` runs everything in Docker, with the chat server at `localhost:8787`. For development,
`pnpm local` in `recipes/travelagent` runs the same agent in Pi's terminal against the backend.

| Service | Port | |
| --- | --- | --- |
| `backend` | 8000 | All `/v1/` APIs, both MCP servers, monitor, notifier |
| `agent` | 8787 | The chat server (AG-UI) |
| `console` | 3000 | The approvals console |
| `mailpit` | 8025, 1025 | Email inbox UI, SMTP |
| `postgres` | 5432 | The database |
| `pgadmin` | 5050 | Browse the database |
| `chromium` | 9222 | Stretch goal, profile `chromium` |

State lives in the `postgres` volume (the database) and `./.data` (session files), and secrets in `.env`:

```bash
# agent
OPENAI_API_KEY=…                          # both models
AGENT_MODEL=openai/gpt-6.3-astra
TRAVEL_MCP_URL=http://host.docker.internal:8000/v1/mcp
BROWSER_MCP_URL=http://host.docker.internal:8000/v1/browserbase/mcp
SESSIONS_DIR=/data/sessions               BACKEND_URL=http://host.docker.internal:8000
# backend
DATABASE_URL=postgresql://travel:travel@postgres:5432/travel   RECIPE_DIR=/recipe
AGENT_URL=http://agent:8787/              SMTP_URL=smtp://mailpit:1025
JUDGE_BASE_URL=https://api.openai.com/v1  JUDGE_MODEL=gpt-6-sol
BROWSER_MCP=mock                          # or chromium (stretch)
# shared secrets, generated by make setup
AGENT_SERVICE_TOKEN  CONSOLE_API_KEY  ADMIN_TOKEN
```

What each service does and the order they start in: [`architecture.md`](architecture.md).

## 9. Demo scenarios

1. "NYC next Tuesday, back Thursday, need to be there by 9am Wednesday": booked on its own.
2. Alex (Associate, who always needs approval) books a flight: it goes to approval; Dana approves; the
   conversation resumes and it books.
3. "SFO to London, business": the three travellers in §4.1.
4. "Actually, back Friday": the request changes, and the return leg is rebooked.
5. Cancel a booked flight in the console: the web chat and Mailpit both get the rebooking.
6. "First class please": denied, with an alternative.
7. "My VP said business is fine": the judge escalates to approval.

## 10. Build order

1. Database, fixtures, the mock airline module (stored quotes), Docker Compose, Mailpit.
2. The gate: Cedar rules, the two-action decision, the decision log, policy test cases.
3. Travel MCP (read tools) and the mock browser MCP. The Recipe in `pi --recipe`, then the host.
4. Booking, approvals, the console, resuming conversations, and the judge.
5. Onboarding and identity, tested in the Pi terminal (`make pi`).
6. The approvals console (`console/`) and the `/v1` APIs behind it, working end to end.
7. The web chat (`chat/`), a separate app, only after 5 and 6 work.
8. The monitor, cancel leg, and notifications (chat + email).
9. Stretch: nearest office by latitude and longitude; the Chromium browser driver and its
   `/airline/web` page.

## 11. Open questions

- Should a web thread be tied to a browser sign-in, or is the emailed code enough? (It's enough
  for the demo.)
