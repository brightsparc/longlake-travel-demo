-- Booking approvals waiting for this manager, newest first. Profile approvals have no quote.
SELECT
    approvals.id
    ,travellers.name AS traveller
    ,flights.flight
    ,flights.origin
    ,flights.destination
    ,flights.depart_local
    ,origins.time_zone
    ,quotes.departs_on
    ,quotes.cabin
    ,quotes.total_cents
    ,approvals.reasons
    ,approvals.status
FROM approvals
JOIN users AS travellers ON travellers.id = approvals.user_id
JOIN users AS approvers ON approvers.id = approvals.approver_id
JOIN quotes ON quotes.id = approvals.quote_id
JOIN flights ON flights.id = quotes.flight_id
JOIN airports AS origins ON origins.code = flights.origin
WHERE approvers.email = %(approver_email)s
AND approvals.status = %(status)s
AND UUID_EXTRACT_TIMESTAMP(approvals.id) > NOW() - INTERVAL '24 hours'
ORDER BY approvals.id DESC;
