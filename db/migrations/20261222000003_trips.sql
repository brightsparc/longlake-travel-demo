-- migrate:up
CREATE TABLE trip_requests (
    id        uuid PRIMARY KEY DEFAULT uuidv7(),
    thread_id text NOT NULL REFERENCES threads -- the conversation to resume, and its traveller
);
CREATE INDEX ON trip_requests (thread_id);

CREATE TABLE trip_request_versions (
    trip_request_id uuid NOT NULL REFERENCES trip_requests,
    version         integer NOT NULL,
    request         jsonb NOT NULL, -- legs, arrive_by and notes, as the agent sent them
    PRIMARY KEY (trip_request_id, version)
);

-- What was offered, at what price. Never updated, so a booking's flight and fare are its quote's.
CREATE TABLE quotes (
    id          uuid PRIMARY KEY DEFAULT uuidv7(),
    user_id     uuid NOT NULL REFERENCES users,
    flight_id   text NOT NULL REFERENCES flights,
    departs_on  date NOT NULL, -- in the origin's local time
    cabin       cabin NOT NULL,
    total_cents integer NOT NULL,
    expires_at  timestamptz NOT NULL
);

CREATE TABLE bookings (
    id              uuid PRIMARY KEY DEFAULT uuidv7(),
    trip_request_id uuid NOT NULL REFERENCES trip_requests,
    quote_id        uuid NOT NULL UNIQUE REFERENCES quotes, -- booking a quote twice is one booking
    pnr             text NOT NULL UNIQUE,
    status          text NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'cancelled')),
    replaces        uuid UNIQUE REFERENCES bookings,
    cancelled_by    text, -- a user's id, or 'airline'
    cancel_reason   text
);
CREATE INDEX ON bookings (trip_request_id);

-- A booking to approve or, without a quote, the level a new user claimed.
CREATE TABLE approvals (
    id              uuid PRIMARY KEY DEFAULT uuidv7(),
    user_id         uuid NOT NULL REFERENCES users,
    approver_id     uuid NOT NULL REFERENCES users,
    trip_request_id uuid REFERENCES trip_requests,
    quote_id        uuid REFERENCES quotes,
    reasons         jsonb NOT NULL DEFAULT '[]', -- the soft rules that applied
    status          text NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'approved', 'denied', 'expired')),
    note            text,
    used_by         uuid UNIQUE REFERENCES bookings, -- an approval covers one booking
    CHECK ((quote_id IS NULL) = (trip_request_id IS NULL))
);
CREATE INDEX ON approvals (approver_id, status);

-- Every answer the policy gate gives.
CREATE TABLE policy_decisions (
    id        uuid PRIMARY KEY DEFAULT uuidv7(),
    thread_id text NOT NULL REFERENCES threads,
    action    text NOT NULL,
    outcome   text NOT NULL,
    request   jsonb NOT NULL, -- the Cedar principal, resource and context
    rules     text[] NOT NULL DEFAULT '{}',
    judgement jsonb
);
CREATE INDEX ON policy_decisions (thread_id);

-- migrate:down
DROP TABLE policy_decisions, approvals, bookings, quotes, trip_request_versions, trip_requests;
