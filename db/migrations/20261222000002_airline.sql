-- migrate:up
-- The schedule: every flight runs daily. The backend loads it from flights.json at startup.
CREATE TABLE flights (
    id            text PRIMARY KEY, -- 'UA1542'
    flight        text NOT NULL, -- 'UA 1542'
    origin        text NOT NULL REFERENCES airports,
    destination   text NOT NULL REFERENCES airports,
    depart_local  time NOT NULL,
    block_minutes integer NOT NULL,
    stops         integer NOT NULL
);

CREATE TABLE fares (
    flight_id   text NOT NULL REFERENCES flights,
    cabin       cabin NOT NULL,
    total_cents integer NOT NULL,
    PRIMARY KEY (flight_id, cabin)
);

-- A change to one day's flight.
CREATE TABLE flight_events (
    id            uuid PRIMARY KEY DEFAULT uuidv7(),
    flight_id     text NOT NULL REFERENCES flights,
    departs_on    date NOT NULL, -- in the origin's local time
    delay_minutes integer, -- null means cancelled
    handled       boolean NOT NULL DEFAULT false -- set by the monitor
);
CREATE INDEX ON flight_events (flight_id, departs_on);

-- migrate:down
DROP TABLE flight_events, fares, flights;
