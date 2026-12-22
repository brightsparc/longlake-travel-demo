-- The trip's approvals that could still book a flight: pending, or approved but not yet used.
SELECT
    approvals.id AS approval_id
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
    ,0 AS delay_minutes
FROM approvals
JOIN quotes ON quotes.id = approvals.quote_id
JOIN flights ON flights.id = quotes.flight_id
JOIN airports AS origins ON origins.code = flights.origin
JOIN airports AS destinations ON destinations.code = flights.destination
WHERE approvals.trip_request_id = %(trip_request_id)s
AND approvals.used_by IS NULL
AND approvals.status IN ('pending', 'approved')
ORDER BY approvals.id
FOR UPDATE OF approvals;
