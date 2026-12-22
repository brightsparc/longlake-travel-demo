SELECT
    bookings.id AS booking_id
    ,bookings.trip_request_id
    ,bookings.quote_id
    ,bookings.pnr
    ,bookings.status
    ,bookings.replaces
    ,bookings.cancelled_by
    ,bookings.cancel_reason
    ,trip_requests.thread_id
    ,quotes.user_id
    ,quotes.departs_on
    ,quotes.cabin
    ,quotes.total_cents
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
FROM bookings
JOIN trip_requests ON trip_requests.id = bookings.trip_request_id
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
WHERE bookings.trip_request_id = %(trip_request_id)s
ORDER BY quotes.departs_on, flights.depart_local, bookings.id;
