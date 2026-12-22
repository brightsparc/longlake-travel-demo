# Brief: the /v1 APIs behind the approvals console

The console is built (`console/`, Next.js). Every page currently says "isn't built yet" because
the backend answers 501 or 404. Build the eight endpoints in
[`../travel-mcp.md`](../travel-mcp.md), "Approvals console", with exactly those JSON shapes.

- Require `Authorization: Bearer <CONSOLE_API_KEY>`. Read the acting manager from
  `X-Console-User`, and record them as `decided_by` / `cancelled_by`.
- `POST /v1/approvals/{id}/decision`: mark the approval approved or denied, then resume the
  traveller's conversation with `[approval a_42 approved: book offer of_93]` or
  `[approval a_42 declined: "<note>"]` (spec §5).
- `POST /v1/bookings/{id}/cancel`: cancel the booking, then resume with
  `[leg-cancelled b_7 by Dana: "<reason>". Re-book this leg.]` (spec §6).
- `POST /v1/flights/{id}/events`: record a `flight_events` row. The monitor does the rest.
- `POST /v1/users/{id}/confirm-level`: set `level` from `level_claimed`, clear the claim.
- Remove `app/travelagent/console` (the old Python console). Compose and `make console` now run
  `console/`.

Done when `make admin` shows the seeded users on http://localhost:3000/users, and approving,
cancelling, and confirming each change what the next page load shows.
