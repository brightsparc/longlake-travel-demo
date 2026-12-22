INSERT INTO approvals (
    user_id
    ,approver_id
    ,trip_request_id
    ,quote_id
    ,reasons
    ,replaces
) VALUES (
    %(user_id)s
    ,%(approver_id)s
    ,%(trip_request_id)s
    ,%(quote_id)s
    ,%(reasons)s
    ,%(replaces)s
)
RETURNING id;
