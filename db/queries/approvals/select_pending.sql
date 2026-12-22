-- Booking approvals still to use: pending, or decided but not yet booked.
SELECT
    approvals.id
    ,approvals.status
    ,approvals.note
    ,quotes.flight_id
    ,approvals.trip_request_id
    ,approvals.reasons
    ,approvers.name AS approver
    ,flights.flight
    ,quotes.departs_on
    ,quotes.cabin
    ,quotes.total_cents
FROM approvals
JOIN users AS approvers ON approvers.id = approvals.approver_id
JOIN quotes ON quotes.id = approvals.quote_id
JOIN flights ON flights.id = quotes.flight_id
WHERE approvals.user_id = %(user_id)s
AND approvals.used_by IS NULL
AND approvals.status IN ('pending', 'approved', 'denied')
AND UUID_EXTRACT_TIMESTAMP(approvals.id) > NOW() - INTERVAL '24 hours'
ORDER BY approvals.id;
