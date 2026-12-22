SELECT
    bookings.id
    ,travellers.name AS traveller
    ,flights.flight
    ,flights.origin
    ,flights.destination
    ,flights.depart_local
    ,origins.time_zone
    ,quotes.flight_id
    ,quotes.departs_on
    ,quotes.cabin
    ,quotes.total_cents
    ,bookings.pnr
    ,bookings.status
    ,event.id IS NOT NULL AND event.delay_minutes IS NULL AS flight_cancelled
    ,COALESCE(event.delay_minutes, 0) AS delay_minutes
FROM bookings
JOIN quotes ON quotes.id = bookings.quote_id
JOIN users AS travellers ON travellers.id = quotes.user_id
JOIN flights ON flights.id = quotes.flight_id
JOIN airports AS origins ON origins.code = flights.origin
LEFT JOIN LATERAL (
    SELECT
        flight_events.id
        ,flight_events.delay_minutes
    FROM flight_events
    WHERE flight_events.flight_id = quotes.flight_id
    AND flight_events.departs_on = quotes.departs_on
    ORDER BY flight_events.id DESC
    LIMIT 1
) AS event ON TRUE
ORDER BY bookings.id DESC;
