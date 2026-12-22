-- Each flight and day that someone is booked on, with the day's latest change.
SELECT
    flights.id
    ,flights.flight
    ,flights.origin
    ,flights.destination
    ,quotes.departs_on
    ,flights.depart_local
    ,flights.block_minutes
    ,origins.time_zone AS origin_zone
    ,destinations.time_zone AS destination_zone
    ,COUNT(*) AS bookings
    ,event.id IS NOT NULL AND event.delay_minutes IS NULL AS flight_cancelled
    ,COALESCE(event.delay_minutes, 0) AS delay_minutes
FROM bookings
JOIN quotes ON quotes.id = bookings.quote_id
JOIN flights ON flights.id = quotes.flight_id
JOIN airports AS origins ON origins.code = flights.origin
JOIN airports AS destinations ON destinations.code = flights.destination
LEFT JOIN LATERAL (
    SELECT
        flight_events.id
        ,flight_events.delay_minutes
    FROM flight_events
    WHERE flight_events.flight_id = flights.id
    AND flight_events.departs_on = quotes.departs_on
    ORDER BY flight_events.id DESC
    LIMIT 1
) AS event ON TRUE
WHERE bookings.status = 'booked'
GROUP BY flights.id, quotes.departs_on, origins.time_zone, destinations.time_zone, event.id, event.delay_minutes
ORDER BY quotes.departs_on, flights.depart_local;
