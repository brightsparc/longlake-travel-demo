-- Load the schedule from flights.json.
INSERT INTO flights (
    id
    ,flight
    ,origin
    ,destination
    ,depart_local
    ,block_minutes
    ,stops
)
SELECT
    REPLACE(flight, ' ', '')
    ,flight
    ,"from"
    ,"to"
    ,depart
    ,block_minutes
    ,stops
FROM JSONB_TO_RECORDSET(%(schedule)s::JSONB -> 'flights') AS new (
    flight TEXT
    ,"from" TEXT
    ,"to" TEXT
    ,depart TIME
    ,block_minutes INTEGER
    ,stops INTEGER
)
ON CONFLICT (id) DO UPDATE
SET origin = excluded.origin
    ,destination = excluded.destination
    ,depart_local = excluded.depart_local
    ,block_minutes = excluded.block_minutes
    ,stops = excluded.stops;
