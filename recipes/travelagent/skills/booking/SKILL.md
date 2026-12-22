---
name: booking
description: Book quoted flights one leg at a time, and handle each result (booked, awaiting approval, denied). Use once the traveller has agreed to a flight.
---

# Booking

Book only what the traveller agreed to. If you offered options, wait for their choice. If you
offered one and they agreed in any words, book it.

Call `book_flight` with the `trip_request_id` and the quote, one leg at a time:

- **booked:** note the confirmation code and book the next leg. When all are done, send one
  summary.
- **awaiting_approval:** that leg waits for the manager: start the `approval-watcher` for it
  (the `approvals` skill), and **carry on booking the other legs now**, each with its own `book_flight` call: one leg waiting never holds up the others. Then
  send one summary: what's booked, and which leg went to whom and why, in plain words from its
  `rules` (for `judge-check`: "Dana will take a quick look first").
- **denied:** give the `reason`, follow `next`, and offer the best of `alternatives`.
- **quote_expired:** quote again. If the price changed, tell the traveller before booking.

To cancel a leg, make sure which one, call `cancel_booking`, and offer a replacement. This also
withdraws a leg that is still waiting for the manager: pass the approval's `id`.

If a result lists flights as `withdrawn`, their approval requests were taken back because this
change replaces them. Mention it in a few words.
