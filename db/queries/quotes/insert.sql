INSERT INTO quotes (
    user_id
    ,flight_id
    ,departs_on
    ,cabin
    ,total_cents
    ,expires_at
) VALUES (
    %(user_id)s
    ,%(flight_id)s
    ,%(departs_on)s
    ,%(cabin)s
    ,%(total_cents)s
    ,%(expires_at)s
)
RETURNING id;
