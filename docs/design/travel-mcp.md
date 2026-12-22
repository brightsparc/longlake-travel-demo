# Travel backend APIs

Everything here is served by **`app/travelagent/`** on `:8000`. Every public API is under
`/v1/`. `/internal/*` (Compose network only) and `/health` are not versioned. The mock airline
is a Python module (`app/travelagent/airline.py`) called only by the gate, so it has no HTTP
API.

```
/v1/mcp                  travel MCP: the agent's tools (part 1)
/v1/browserbase/mcp      browser MCP: start, navigate, extract, end
/v1/approvals, /v1/bookings, /v1/flights   approvals console, demo disruptions
/v1/admin/...            users and seniority
/internal/...            for the agent host only
/airline/web             stretch goal only: results page for Chromium
```

## Part 1: the travel MCP (`/v1/mcp`)

The host calls it with `Authorization: Bearer <AGENT_SERVICE_TOKEN>` and `X-Travel-Thread`. The
backend looks up the thread's user itself, so no tool takes a user id.

### Results

Every tool returns one JSON object with a `status`:

| `status` | Meaning |
| --- | --- |
| `ok` | Done |
| `booked` | Booked |
| `awaiting_approval` | Sent to the manager; `approval` says who |
| `denied` | A hard rule refused it |
| `identity_required` | Verify the email first |
| `profile_required` | Finish onboarding first |
| `quote_expired` | Quote again |
| `unavailable` | A downstream failure; retry once at most |

`denied` and `awaiting_approval` always explain themselves, so the agent can act (spec §4.5):

```json
{
  "status": "awaiting_approval",
  "rules": [{
    "id": "seniority-budget",
    "reason": "this fare is above what your level may book without approval",
    "next": "tell the traveller it has gone to their manager, and offer the alternatives in the result that would book now"
  }],
  "approval": { "id": "a_42", "approver": "Dana Lee" },
  "alternatives": [
    { "offer_id": "of_91", "flight": "UA 1542", "total_cents": 46700, "would_be": "booked" }
  ],
  "retry": "after approval"
}
```

### Identity and onboarding

**`verify_identity`** `{ email }` → `{ status: "ok" }`. Emails a six-digit code. The answer is
the same whether or not the email is known.

**`confirm_identity`** `{ email, code }` → `ok` with `{ user: { name, title, location } }`, or
`profile_required` for a new user at a customer's domain. Links the thread to the user.

**`onboarding_options`** `{ city? }` →

```json
{ "status": "ok", "name": "Sam Example",
  "locations": [ { "id": "sfo", "name": "San Francisco", "airport": "SFO",
                   "time_zone": "America/Los_Angeles" },
                 { "id": "nyc", "name": "New York", "airport": "JFK",
                   "time_zone": "America/New_York" },
                 { "id": "lon", "name": "London", "airport": "LHR",
                   "time_zone": "Europe/London" } ],
  "seniority": [ { "level": 3, "title": "Associate" }, { "level": 5, "title": "Engineer" },
                 { "level": 7, "title": "Director" }, { "level": 9, "title": "VP" } ],
  "approvers": [ { "id": "u_dana", "name": "Dana Lee" } ] }
```

With `city` (stretch goal), locations are sorted nearest first, with `distance_km`.

**`save_profile`** `{ name, location_id, level, manager_id }` → `ok` with the profile. The level
is saved as claimed and sent to the manager to confirm. Until then the lowest level applies, and
the answer says so.

### Planning

**`my_travel_policy`** `{}` →
`{ title, max_cabin, budget_cents, summary }`, with `summary` such as "Up to premium economy (on
flights of 6h or more). Up to $1,500 per booking without approval."

**`update_trip_request`** saves a new version and reports which booked legs no longer fit:

```json
// in
{ "legs": [
    { "from": "SFO", "to": "JFK", "date": "2027-01-12", "earliest": "06:00", "latest": "12:00" },
    { "from": "JFK", "to": "SFO", "date": "2027-01-15" } ],
  "arrive_by": "2027-01-13T09:00", "notes": "Acme kickoff Wednesday 9am" }
// out
{ "status": "ok", "trip_request_id": "tr_8", "version": 2,
  "changes": ["return moved 2027-01-14 → 2027-01-15"],
  "no_longer_fit": ["b_8"] }
```

All times are local to the airport they apply to (spec §3.5).

**`search_flights`** `{ from, to, date, earliest?, latest?, arrive_by?, cabin }` →
`{ offers: [ { offer_id, flight, depart, arrive, block_minutes, stops, cabin, total_cents } ],
cheapest_comparable_cents }`. Times are ISO 8601 in the airport's local time, with an offset.

### Booking (checked by the gate)

**`quote_flight`** `{ offer_id }` → `{ quote_id, …the offer's fields, expires_at }`. The backend
stores the quote; `book_flight` and `rebook` take only its id, so the agent can't change it.
The hard cabin rules apply here, so a cabin the traveller can't have is `denied` early, with
`alternatives`.

**`book_flight`** `{ trip_request_id, quote_id }` →

```json
{ "status": "booked",
  "booking": { "id": "b_7", "pnr": "K7Q2LM", "flight": "UA 1542",
               "depart": "2027-01-12T07:05-08:00", "total_cents": 41200 } }
```

or `awaiting_approval` / `denied` as above. Booking the same `quote_id` twice returns the first
result. Booking an offer the manager approved goes through (spec §5).

**`rebook`** `{ booking_id, quote_id }` → like `book_flight`, with `replaces`. The old leg is
cancelled only once the new one is booked.

**`cancel_booking`** `{ booking_id, reason }` → `ok`. A leg that has already departed is
`denied`. With an approval's id, it withdraws a request that is still waiting.

**`list_trips`** `{}` → the traveller's trip requests, each with its bookings (status, PNR,
flight status) and approvals not yet used (status, note, offer).

**`wait_for_decision`** `{approval_id}` → for the approval watcher sub-agent only. While the
approval is pending it waits 10 seconds, then answers `pending`, `approved` (with `offer_id` and
`trip_request_id` to book), `denied` (with the note), `booked`, or `timed_out` once the approval
is 5 minutes old.

## Part 2: HTTP APIs

### Approvals console (`/v1`, `CONSOLE_API_KEY`)

The console (`console/`, Next.js) calls these from its server with `Authorization: Bearer
<CONSOLE_API_KEY>` and `X-Console-User: <email>` (who is acting; `dana@acme.example` in the
demo). Times are ISO 8601 in the airport's local time, with an offset. Each list is wrapped:
`{ "approvals": [...] }`.

| Method | Path | Body | |
| --- | --- | --- | --- |
| `GET` | `/v1/approvals?status=pending` | | Pending booking approvals |
| `POST` | `/v1/approvals/{id}/decision` | `{decision: approve\|deny, note?}` | Then tells the traveller and their agent (spec §6) |
| `GET` | `/v1/bookings` | | Every booking, newest first |
| `POST` | `/v1/bookings/{id}/cancel` | `{reason}` | Cancel a leg; the agent asks the traveller to re-book |
| `GET` | `/v1/flights` | | Each flight and day someone is booked on, with its status |
| `POST` | `/v1/flights/{id}/events` | `{date, type: delay\|cancel, minutes?}` | Demo disruption; tells everyone booked. Also `make disrupt` |
| `GET` | `/v1/users` | | Everyone, with confirmed and claimed seniority |
| `POST` | `/v1/users/{id}/confirm-level` | `{level}` | Confirm the level they picked at onboarding |

```jsonc
// an approval
{ "id": "a_42", "traveller": "Sam Example", "flight": "UA 1542", "from": "SFO", "to": "JFK",
  "depart": "2027-01-12T07:05-08:00", "cabin": "economy", "total_cents": 61200,
  "reasons": [{ "id": "seniority-budget", "reason": "this fare is above what your level may book without approval" }],
  "cheaper": { "flight": "DL 2210", "total_cents": 46700 }, "status": "pending" }
// a booking
{ "id": "b_7", "traveller": "Sam Example", "flight": "UA 1542", "from": "SFO", "to": "JFK",
  "depart": "2027-01-12T07:05-08:00", "cabin": "economy", "total_cents": 41200,
  "pnr": "K7Q2LM", "status": "booked" }            // booked | cancelled | replaced
// a flight
{ "id": "f_UA1542_20270112", "flight": "UA 1542", "from": "SFO", "to": "JFK",
  "depart": "2027-01-12T07:05-08:00", "arrive": "2027-01-12T15:31-05:00",
  "status": "scheduled", "delay_minutes": 0, "bookings": 1 }   // scheduled | delayed | cancelled
// a user
{ "id": "…", "email": "sam@acme.example", "name": "Sam Example", "location": "San Francisco",
  "title": "Engineer", "claimed_title": null, "claimed_level": null, "manager": "Dana Lee" }
```

### Admin (`/v1/admin`, `ADMIN_TOKEN`)

| Method | Path | |
| --- | --- | --- |
| `GET`, `PATCH` | `/v1/admin/users/{id}` | Level, manager, location |
| `PUT` | `/v1/admin/companies/{id}/seniority-levels` | Level → `max_cabin`, `budget_cents` |

### Internal (`/internal`, the agent host only)

| Method | Path | |
| --- | --- | --- |
| `POST` | `/internal/whoami` | At session start: the user summary, or "not known yet" |
| `POST` | `/internal/utterances` | The traveller's words, for the judge |

In the other direction, the backend resumes a conversation by calling the host (`AGENT_URL`) as
an AG-UI run, with an `[approval …]`, `[disruption …]`, or `[leg-cancelled …]` message.
