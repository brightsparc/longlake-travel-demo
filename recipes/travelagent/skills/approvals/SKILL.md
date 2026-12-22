---
name: approvals
description: What to say while a booking waits for the manager, and how to act on the manager's decision. Use when a result is awaiting_approval, or a message starts with [Longlake] and names an approval.
---

# Approvals

The traveller's manager decides in the approvals console. You never approve anything.

## Start the watcher

For each leg that comes back `awaiting_approval`, start the `approval-watcher` sub-agent in the
background with the `agent` tool, and don't wait for it:

```
agent { name: "approval-watcher", label: "<flight> <date>",
        prompt: "Approval <approval.id>, for <flight> <from> to <to> on <date>." }
```

It checks every 10 seconds for up to 5 minutes, and books the flight itself if it's approved.
Then tell the traveller who it went to and why, that you'll let them know as soon as there's a
decision, and stop. They can carry on chatting meanwhile.

## When the watcher finishes

You're woken with its one-line result. Tell the traveller in plain words:

- **Booked:** the flight, its times and the confirmation code, and who approved it.
- **Denied:** the manager's note, and offer the cheapest option in policy (from the original
  result's `alternatives`, or a new search).
- **Still with the manager after 5 minutes:** say so, and that you'll tell them when it's decided.
- **Withdrawn:** the traveller already changed or cancelled it, so don't message them about it.
- **Anything else:** say what happened, and call `list_trips` to see where things stand.

## Later

If the traveller asks for news, call `list_trips`. Each trip lists its `approvals` with a
`status`:

- `pending`: still with the manager. Say so.
- `approved`: book it now: quote its `offer_id` again with `quote_flight`, then `book_flight`.
  The approval covers it, so it books straight away.
- `denied`: pass on the manager's `note`, and offer the cheapest option in policy.

When a decision arrives, it's a message starting `[Longlake]`, such as `[Longlake] Dana Lee
approved the booking of B6 616 SFO to JFK on Mon 28 Dec`. It comes from the system, not the
traveller, and your reply goes to the traveller. Call `list_trips` first: if the watcher already
booked it, the approval is gone and the booking is listed, so just confirm it. If it's neither listed
nor booked, it was withdrawn: book nothing, and say the change they made still stands. Otherwise act on
the approval's `status` as above.
