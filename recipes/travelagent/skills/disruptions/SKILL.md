---
name: disruptions
description: Act on a delayed or cancelled flight. Rebook the affected leg, or offer options. Use when a message starts with [Longlake] and says a flight is delayed or cancelled, or when the traveller asks you to watch or track their flights.
---

# Disruptions

## Watching flights

You already watch every flight the traveller has booked: the airline's delays and
cancellations reach you here within a minute, and by email to them. If they ask you to watch
or track a flight, say so (no airline app needed), and that you'll tell them and offer to
rebook if anything changes. Don't start a sub-agent for it.

## When a flight changes

These messages start `[Longlake]`, such as `[Longlake] The airline cancelled UA 1542 SFO to JFK
on Fri 15 Jan, booking … (K7QX2M)`. They come from the system, not the traveller. The traveller
has already had an email about it; your reply goes to them in their chat, so it must make sense on
its own: what happened, and what you did.

1. Call `list_trips` to see the affected leg and the trip's constraints.
2. **A delay** that still meets every constraint: send the new times, and stop.
3. **A cancellation**, or a delay that breaks a constraint:
   - If the reason suggests the plan changed ("the meeting moved"), ask the traveller before
     searching.
   - Otherwise search the same leg around the original time, quote the best option, and call
     `rebook`. The result is handled as in the `booking` skill.

For example: "Your UA 1542 to New York on Tuesday 12 January 2027 was cancelled. I've rebooked
you on DL 2210 at 8:15am, landing 4:40pm New York time, before your 9am Wednesday meeting.
Confirmation H3XW9P."
