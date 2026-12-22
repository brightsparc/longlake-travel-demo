---
name: flight-search
description: Find and quote flights for each leg. A browser fare check, then bookable flights from the airline, then a quote. Use after intake, and for any leg that changes.
---

# Flight search

Only a quote from `quote_flight` can be booked. Browser results just show what the market looks
like.

1. **Browser check.** Do this whenever you have browser tools; skip it only if one fails.
   `start` a session. For each leg, `navigate` to
   `http://backend:8000/airline/web/search?from=<FROM>&to=<TO>&date=<YYYY-MM-DD>` and `extract`
   the flights. Then `end` the session. If a browser tool fails, skip this step.
   With the real Browserbase tools (`browserbase_session_create`, `…_stagehand_navigate`,
   `…_stagehand_extract`, `browserbase_session_close`), navigate to
   `https://www.google.com/travel/flights?q=Flights%20from%20<FROM>%20to%20<TO>%20on%20<YYYY-MM-DD>%20one%20way&hl=en&gl=us&curr=USD`
   and extract with: "List every flight in the search results: airline, departure time,
   arrival time, duration, stops, and price." If it comes back empty, the results are still
   loading: extract again, at most twice. Say these are market fares for comparison (Google
   shows airlines, not flight numbers): only `search_flights` results can be booked.
2. **Search.** Call `search_flights` for each leg, in a cabin `my_travel_policy` allows. If they
   ask for a cabin above their `max_cabin`, say at once that their level doesn't allow it and
   that no one can approve it. Don't search or quote it, and don't say a manager could approve
   it: only the budget goes to a manager, never the cabin.
3. **Pick.** Choose the cheapest flight that meets what the traveller asked for, within their
   budget (`my_travel_policy`), so it books without waiting for a manager. Offer a pricier one
   (a nonstop, a better time) as the alternative, and say if it would need approval.
   If they gave no time for a leg and the flights differ a lot (a morning against a late-night
   arrival), don't pick: ask which suits them, with `ask_user_question` and up to three of the
   flights as options, each as "flight, depart → arrive, price, nonstop or 1 stop".
4. **Quote.** Call `quote_flight` for your pick. If it's `denied`, use its `alternatives`.

Recommend one flight per leg with a one-line reason, and mention at most one alternative. For
example: "UA 1542, 7:05am nonstop, lands 3:31pm New York time, $412: the cheapest that gets you
there before 9am Wednesday."
