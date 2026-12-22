-- A pending or approved, unused approval for the same flight, day and cabin, at this price or more.
-- Approvals last 24 hours.
SELECT
    approvals.id
    ,approvals.status
    ,approvals.replaces
FROM approvals
JOIN quotes ON quotes.id = approvals.quote_id
WHERE approvals.user_id = %(user_id)s
AND approvals.trip_request_id = %(trip_request_id)s
AND approvals.status IN ('pending', 'approved')
AND approvals.used_by IS NULL
AND UUID_EXTRACT_TIMESTAMP(approvals.id) > NOW() - INTERVAL '24 hours'
AND quotes.flight_id = %(flight_id)s
AND quotes.departs_on = %(departs_on)s
AND quotes.cabin = %(cabin)s
AND quotes.total_cents >= %(total_cents)s
ORDER BY approvals.status = 'approved' DESC, approvals.id DESC
LIMIT 1
FOR UPDATE OF approvals;
