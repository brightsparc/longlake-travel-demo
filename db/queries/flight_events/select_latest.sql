-- A flight's latest change on a day, so the same change isn't announced twice.
SELECT
    flight_events.delay_minutes
FROM flight_events
WHERE flight_events.flight_id = %(flight_id)s
AND flight_events.departs_on = %(departs_on)s
ORDER BY flight_events.id DESC
LIMIT 1;
