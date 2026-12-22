-- A delay (minutes) or, with no minutes, a cancellation. The travellers are told at once.
INSERT INTO flight_events (
    flight_id
    ,departs_on
    ,delay_minutes
    ,handled
) VALUES (
    %(flight_id)s
    ,%(departs_on)s
    ,%(delay_minutes)s
    ,TRUE
);
