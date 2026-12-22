-- migrate:up
-- One row per message and channel, so each channel is retried on its own.
CREATE TABLE outbox (
    id              uuid PRIMARY KEY DEFAULT uuidv7(),
    user_id         uuid NOT NULL REFERENCES users,
    channel         text NOT NULL CHECK (channel IN ('openbot', 'email')),
    subject         text NOT NULL,
    body            text NOT NULL,
    status          text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed')),
    attempts        integer NOT NULL DEFAULT 0,
    next_attempt_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON outbox (next_attempt_at) WHERE status = 'pending';

-- migrate:down
DROP TABLE outbox;
