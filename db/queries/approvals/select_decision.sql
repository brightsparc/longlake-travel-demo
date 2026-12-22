-- One of the traveller's booking approvals, for the approval watcher.
SELECT
    approvals.id
    ,approvals.status
    ,approvals.note
    ,approvals.trip_request_id
    ,approvals.used_by
    ,approvals.replaces
    ,approvers.name AS approver
    ,quotes.flight_id
    ,quotes.departs_on
    ,quotes.cabin
    ,EXTRACT(EPOCH FROM NOW() - UUID_EXTRACT_TIMESTAMP(approvals.id))::integer AS age_seconds
FROM approvals
JOIN users AS approvers ON approvers.id = approvals.approver_id
JOIN quotes ON quotes.id = approvals.quote_id
WHERE approvals.id = %(approval_id)s
AND approvals.user_id = %(user_id)s;
