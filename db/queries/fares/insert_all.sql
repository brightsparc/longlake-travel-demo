-- Load every flight's fares from flights.json.
INSERT INTO fares (
    flight_id
    ,cabin
    ,total_cents
)
SELECT
    REPLACE(flight ->> 'flight', ' ', '')
    ,fare.key::CABIN
    ,fare.value::INTEGER
FROM JSONB_ARRAY_ELEMENTS(%(schedule)s::JSONB -> 'flights') AS flight
CROSS JOIN JSONB_EACH_TEXT(flight -> 'fares_cents') AS fare;
