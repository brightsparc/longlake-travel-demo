INSERT INTO bookings (
    trip_request_id
    ,quote_id
    ,pnr
    ,replaces
) VALUES (
    %(trip_request_id)s
    ,%(quote_id)s
    ,%(pnr)s
    ,%(replaces)s
)
RETURNING id;
