---
name: trip-intake
description: Turn a freeform trip request, or a change to one, into a structured trip request with local dates and times. Use at the start of every trip and whenever the traveller changes something.
---

# Trip intake

## Dates and times

Call `today` first. It answers in the traveller's time zone. Turn "next Tuesday" into an
absolute date, and say it back with the weekday and year.

Times belong to the airport where they happen: "a morning flight" means morning at the departure
airport, and "there by 9am" means 9am at the destination.

## Save the request

Call `update_trip_request` with the legs (from, to, date, earliest/latest departure), any
deadline (`arrive_by`), and a short note on why. Ask only for what's missing among origin,
destination, and dates, all in one message. Don't ask about cabin or budget: call
`my_travel_policy` once, and the policy decides those.

## When they change something

"Actually, back Friday" changes the request. Call `update_trip_request` **before** searching or
booking again, and restate the change in one line. If the answer lists `no_longer_fit`
bookings, search for those legs again and offer to `rebook` them.
