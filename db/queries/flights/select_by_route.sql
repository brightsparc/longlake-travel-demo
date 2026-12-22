-- A route's flights that sell the cabin, with their listed fare and the day's changes.
SELECT
    fares.total_cents
    ,flights.id
    ,flights.flight
    ,flights.origin
    ,flights.destination
    ,flights.depart_local
    ,flights.block_minutes
    ,flights.stops
    ,origins.time_zone AS origin_zone
    ,destinations.time_zone AS destination_zone
    ,event.id IS NOT NULL AND event.delay_minutes IS NULL AS flight_cancelled
    ,COALESCE(event.delay_minutes, 0) AS delay_minutes
FROM flights
JOIN fares ON fares.flight_id = flights.id
JOIN airports AS origins ON origins.code = flights.origin
JOIN airports AS destinations ON destinations.code = flights.destination
LEFT JOIN LATERAL (
    SELECT
        flight_events.id
        ,flight_events.delay_minutes
    FROM flight_events
    WHERE flight_events.flight_id = flights.id
    AND flight_events.departs_on = %(departs_on)s
    ORDER BY flight_events.id DESC
    LIMIT 1
) AS event ON TRUE
WHERE flights.origin = %(origin)s
AND flights.destination = %(destination)s
AND fares.cabin = %(cabin)s;
